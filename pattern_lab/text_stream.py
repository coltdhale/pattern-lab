"""Online next-byte experiment with a separate model for each output bit."""
from .hierarchy import Hierarchy

class TextStream:
    def __init__(self):
        self.models = [Hierarchy(limit=128, proposal_budget=32) for _ in range(8)]
        self.previous = {}
        self.bytes_seen = 0
    def observe(self, text, source):
        previous = self.previous.get(source)
        for value in text.encode('utf-8')[:512]:
            if previous is not None:
                symbols = [f'position:{i}={((previous >> i) & 1)}' for i in range(8)]
                for bit, model in enumerate(self.models):
                    model.learn(symbols, (value >> bit) & 1)
            previous = value
            self.bytes_seen += 1
        self.previous[source] = previous
        return {'bytes_seen': self.bytes_seen, 'patterns': sum(len(m.definitions) for m in self.models)}
