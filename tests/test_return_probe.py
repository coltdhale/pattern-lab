from copy import deepcopy
import unittest

from pattern_lab.playground import Playground, REQUEST_MOVES, WIDTH, HEIGHT, create
from pattern_lab.return_probe import ReturnProbes, shortest, sightings, witness


def history(state):
    for i, (name, tile) in enumerate(state['items'].items(), 1):
        yield dict(topic='Playground', id=i, timing=dict(active=i),
                   observation=dict(symbols=['here/'+name], sensors=[
                       tile % WIDTH / (WIDTH-1), tile // WIDTH / (HEIGHT-1)]))


class MatchedReturns(unittest.TestCase):
    def setUp(self):
        self.state = dict(create(), epoch=0.)
        self.world = Playground(self.state)

    def test_schedule_is_paired_verified_and_isolated(self):
        original = deepcopy(self.state)
        a = ReturnProbes(self.state, 100, history(self.state), 50, 0)
        b = ReturnProbes(self.state, 100, history(self.state), 50, 0)
        self.assertEqual(a.digest, b.digest)
        self.assertEqual(self.state, original)
        self.assertEqual([sum(c['kind'] == kind for c in a.cases) for kind in ('far','near','unseen')],
                         [50,10,10])
        self.assertTrue(all(c['feasible_steps'] <= REQUEST_MOVES for c in a.cases))
        start = a.begin(self.world, 100)
        view = self.world.observation()
        self.assertEqual(set(view), {'goal','actions','stream','sensors','image','symbols'})
        self.assertEqual(a.current['name'], self.world.company())
        self.assertEqual(witness(self.state, start), a.current['feasible_steps'])
        self.assertEqual(self.state['steps'], 0)
        self.assertEqual(self.state['request']['due'], 48)
        self.state['items'].clear()
        self.assertEqual(a.cases, b.cases)
        with self.assertRaises(ValueError):
            a.summary()

    def test_distance_correctly_prices_closed_doors(self):
        self.assertEqual(shortest(self.state, 11, 12), ['open east', 'east'])
        self.state['doors'][0]['open'] = True
        self.assertEqual(shortest(self.state, 11, 12), ['east'])

    def test_record_distinguishes_failed_proposal_and_wrong_sighting(self):
        probes = ReturnProbes(self.state, 10, history(self.state), 1, 7)
        probes.cases = [next(c for c in probes.cases if c['kind']=='far')]
        probes.begin(self.world, 10)
        view = self.world.observation()
        target = probes.current['target']
        self.assertNotEqual(probes.current['start'], target)
        wrong = dict(stream='playground', symbols=['here/'+probes.current['item']],
                     sensors=view['sensors'])
        dest = [target%WIDTH/(WIDTH-1), target//WIDTH/(HEIGHT-1)]
        event = dict(action='wait', recall=[wrong], success=False,
                     route=dict(first='east', destination=dest, followed=False))
        probes.record(self.state, event, view)
        result = probes.summary()['cases'][0]
        self.assertTrue(result['stale'])
        self.assertFalse(result['first_recall'])
        self.assertTrue(result['route_to_item'])
        self.assertFalse(result['followed_to_item'])
        self.assertFalse(result['success'])

    def test_history_requires_an_actual_sighting(self):
        self.assertFalse(sightings([dict(topic='Playground', observation=dict(
            symbols=['requested/chime','carried/chime'], sensors=[0,0]))]))
        with self.assertRaises(ValueError):
            ReturnProbes(self.state, 10, [], 3, 0)
        self.state['request'] = dict(name='Ada')
        with self.assertRaises(ValueError):
            ReturnProbes(self.state, 10, history(self.state), 3, 0)
