"""Learn repeated successive text observations as candidate continuations.

This is retrieval of observed text, not a generative language model.
"""
import re

class DialogueMemory:
    def __init__(self, db, minimum=2):
        self.db=db; self.minimum=minimum
        db.execute('CREATE TABLE IF NOT EXISTS dialogue_pairs (prompt TEXT NOT NULL, response TEXT NOT NULL, count INTEGER NOT NULL, PRIMARY KEY(prompt,response))')
        db.commit()
    @staticmethod
    def normalize(text):
        return ' '.join(re.findall(r'[^\W_]+', text.lower(), re.UNICODE))
    def observe_pair(self, previous, current):
        prompt=self.normalize(previous)
        if not prompt or not current.strip(): return
        with self.db:
            self.db.execute('INSERT INTO dialogue_pairs VALUES (?,?,1) ON CONFLICT(prompt,response) DO UPDATE SET count=count+1',(prompt,current.strip()))
    def candidates(self, text):
        prompt=self.normalize(text)
        if not prompt: return []
        rows=self.db.execute('SELECT response,count FROM dialogue_pairs WHERE prompt=? AND count>=? ORDER BY count DESC,response LIMIT 10',(prompt,self.minimum)).fetchall()
        total=self.db.execute('SELECT COALESCE(SUM(count),0) FROM dialogue_pairs WHERE prompt=?',(prompt,)).fetchone()[0]
        return [{'text':response,'score':count/total,'evidence':[{'kind':'observed_successor','count':count,'total':total}]} for response,count in rows]
