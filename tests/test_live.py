import asyncio
import sqlite3
import unittest
from pattern_lab.associations import Associations
from pattern_lab.live import LiveEngine

class LiveExperiment(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.db=sqlite3.connect(':memory:')
        self.events=[]
        async def publish(event): self.events.append(event)
        self.engine=LiveEngine(self.db,Associations(self.db),publish,cooldown=0)
        await self.engine.start()
    async def asyncTearDown(self):
        await self.engine.stop()
        self.db.close()
    async def submit(self,image=None,text=None):
        await self.engine.submit(image,text)
        await self.engine.queue.join()
    async def test_learns_from_stream_and_emits_independently(self):
        dot='#..\n...\n...'; line='###\n...\n...'
        for _ in range(3):
            await self.submit(dot,'dot'); await self.submit(line,'line')
        self.events.clear()
        await self.submit('...\n.#.\n...')
        outputs=[e for e in self.events if e['type']=='output']
        self.assertEqual(outputs[0]['word'],'dot')
        self.assertTrue(outputs[0]['evidence'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM paired_examples').fetchone()[0],6)
    async def test_same_live_observation_can_emit_and_add_a_learning_pair(self):
        dot, line = '#..\n...\n...', '###\n...\n...'
        for _ in range(3):
            await self.submit(dot, 'dot')
            await self.submit(line, 'line')
        self.events.clear()
        await self.submit(dot, 'second-name')
        output = next(event for event in self.events if event['type'] == 'output')
        processed = next(event for event in self.events if event['type'] == 'processed')
        self.assertEqual(output['word'], 'dot')
        self.assertEqual(output['observation_id'], processed['observation_id'])
        self.assertTrue(processed['learned_pair'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM paired_examples').fetchone()[0], 7)
        routing = next(e['routing'] for e in self.events if e['type'] == 'pathway_prediction')
        self.assertEqual(routing['paired_outcomes'], [('visual_association', 0)])
        self.assertEqual(routing['sources']['visual_association']['weight'], 1.)
        query = "SELECT hits,misses FROM pathway_strategies WHERE source='visual_association'"
        before = self.db.execute(query).fetchall()
        self.assertEqual(len(before), 1)
        self.assertEqual(before[0][1], 1)
        await self.submit(text='unrelated')
        self.assertEqual(self.db.execute(query).fetchall(), before)

    async def test_prediction_uses_only_prior_observations(self):
        await self.submit('#','dot')
        self.assertFalse([e for e in self.events if e['type']=='output'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM paired_examples').fetchone()[0],1)
    async def test_text_only_and_empty_observation(self):
        await self.submit(text='hello')
        with self.assertRaises(ValueError): await self.engine.submit()
        self.assertEqual(self.db.execute('SELECT count(*) FROM paired_examples').fetchone()[0],0)
    async def test_text_continuation_is_learned_from_prior_observations(self):
        for _ in range(3):
            await self.submit(text='good morning')
            await self.submit(text='hello there')
        self.events.clear()
        await self.submit(text='good morning')
        output=[e for e in self.events if e['type']=='output']
        self.assertEqual(output[0]['text'],'hello there')
        self.assertEqual(output[0]['source'],'observed_text_transition')
    async def test_first_text_does_not_generate_invented_response(self):
        await self.submit(text='something unseen')
        self.assertFalse([e for e in self.events if e['type']=='output'])
        self.assertEqual([e for e in self.events if e['type']=='processed'][-1]['decision'],'no_candidate')
    async def test_live_symbols_predict_before_learning(self):
        for _ in range(100):
            await self.engine.submit(symbols=['alpha','beta'],outcome=1)
            await self.engine.queue.join()
            await self.engine.submit(symbols=['gamma','delta'],outcome=0)
            await self.engine.queue.join()
        self.events.clear()
        await self.engine.submit(symbols=['alpha','beta'],outcome=0)
        await self.engine.queue.join()
        prediction=next(e for e in self.events if e['type']=='pattern_prediction')
        self.assertGreater(prediction['probability'],.9)
        self.assertEqual(prediction['outcome'],0)
        self.assertTrue(prediction['model_id'])
    async def test_live_symbols_reject_invalid_input(self):
        for symbols,outcome in [(['x'],None),([],1),(['C0001'],1),(['a'*101],0)]:
            with self.assertRaises(ValueError):
                await self.engine.submit(symbols=symbols,outcome=outcome)

    async def test_live_development_sensor_input(self):
        await self.engine.submit(sensors=[0.2, 0.8])
        await self.engine.queue.join()
        result = next(e for e in self.events if e['type'] == 'sensory_learning')
        self.assertEqual(result['observations'], 1)
        self.assertEqual(len(result['occurrences']), 2)
        with self.assertRaises(ValueError):
            await self.engine.submit(sensors=[float('nan')])

    async def test_temporal_stream_survives_reload(self):
        from pattern_lab.sensory_lab import SensoryLab
        for stream in ('room-a', 'room-b', 'room-a'):
            await self.engine.submit(sensors=[.2], stream=stream)
            await self.engine.queue.join()
        restored = SensoryLab(self.db)
        self.assertEqual(restored.temporal.opportunities[1], 1)
        self.assertEqual(set(restored.temporal.history), {'room-a', 'room-b'})

    async def test_sensor_checkpoint_and_journal_rollback_together(self):
        await self.engine.submit(sensors=[.2])
        await self.engine.queue.join()
        self.db.execute("""
            CREATE TRIGGER fail_sensory_event BEFORE INSERT ON live_events
            WHEN NEW.kind = 'sensory_learning'
            BEGIN SELECT RAISE(ABORT, 'test journal failure'); END
        """)
        self.db.commit()
        self.events.clear()
        await self.engine.submit(sensors=[.8])
        await self.engine.queue.join()
        self.assertEqual(self.engine.sensory.lab.steps, 1)
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM live_events WHERE kind='sensory_learning'"
        ).fetchone()[0], 1)
        self.assertTrue(any(event['type'] == 'processing_error' for event in self.events))
        self.db.execute('DROP TRIGGER fail_sensory_event')
        self.db.commit()
        await self.engine.submit(sensors=[.8])
        await self.engine.queue.join()
        self.assertEqual(self.engine.sensory.lab.steps, 2)
