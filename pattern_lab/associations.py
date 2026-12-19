"""A bounded, inspectable cross-modal co-occurrence experiment."""
import math
import re
from collections import Counter
from .models import ModelChain

TOKEN = re.compile(r"[^\W_]+", re.UNICODE)

class Associations:
    def __init__(self, db):
        self.db = db
        self.chain = ModelChain()
        db.executescript('''
        CREATE TABLE IF NOT EXISTS paired_examples (id INTEGER PRIMARY KEY, image TEXT NOT NULL, text TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS association_counts (model_id TEXT NOT NULL, word TEXT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(model_id, word));
        CREATE TABLE IF NOT EXISTS feature_counts (model_id TEXT PRIMARY KEY, count INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS word_counts (word TEXT PRIMARY KEY, count INTEGER NOT NULL);
        ''')
        db.commit()

    def events(self, image=None, text=None):
        events = []
        if image is not None:
            result = self.chain.run(image)
            events.extend({'model_id': a['model_id'], 'modality': 'image', 'value': a['label'], 'context': {'region': [0, 0, result['width'], result['height']]}} for a in result['activations'] if a['fired'])
        if text is not None:
            if len(text) > 2000: raise ValueError('text must be at most 2000 characters')
            for match in TOKEN.finditer(text.lower()):
                events.append({'model_id': 'text.word', 'modality': 'text', 'value': match.group(), 'context': {'start': match.start(), 'end': match.end()}})
        return events

    def train(self, image, text):
        import json
        events = self.events(image, text)
        features = {e['model_id'] for e in events if e['modality'] == 'image'}
        words = {e['value'] for e in events if e['modality'] == 'text'}
        if not features or not words: raise ValueError('training requires at least one visual activation and one word')
        if len(words) > 100: raise ValueError('training supports at most 100 distinct words')
        with self.db:
            self.db.execute('INSERT INTO paired_examples(image,text) VALUES (?,?)', (json.dumps(image), text))
            for feature in features:
                self.db.execute('INSERT INTO feature_counts VALUES (?,1) ON CONFLICT(model_id) DO UPDATE SET count=count+1', (feature,))
                for word in words:
                    self.db.execute('INSERT INTO association_counts VALUES (?,?,1) ON CONFLICT(model_id,word) DO UPDATE SET count=count+1', (feature,word))
            for word in words:
                self.db.execute('INSERT INTO word_counts VALUES (?,1) ON CONFLICT(word) DO UPDATE SET count=count+1', (word,))
        return {'events':events, 'features':sorted(features), 'words':sorted(words)}

    def predict(self, image):
        events = self.events(image=image)
        features = sorted({e['model_id'] for e in events})
        total = self.db.execute('SELECT COUNT(*) FROM paired_examples').fetchone()[0]
        scores = Counter(); evidence = {}
        for feature in features:
            rows = self.db.execute('''SELECT a.word,a.count,f.count,w.count FROM association_counts a JOIN feature_counts f ON f.model_id=a.model_id JOIN word_counts w ON w.word=a.word WHERE a.model_id=?''', (feature,))
            for word, joint, feature_count, word_count in rows:
                if joint < 2: continue
                # Positive log lift discounts features or words common across examples.
                lift = math.log((joint * total) / (feature_count * word_count)) if total else 0
                contribution = max(0.0, lift) * joint / feature_count
                if contribution:
                    scores[word] += contribution
                    evidence.setdefault(word, []).append({'model_id':feature,'cooccurrences':joint,'feature_examples':feature_count,'word_examples':word_count,'contribution':round(contribution,6)})
        ranked = [{'word':word,'score':round(score,6),'evidence':evidence[word]} for word,score in scores.most_common()]
        return {'events':events,'predictions':ranked,'training_examples':total}
