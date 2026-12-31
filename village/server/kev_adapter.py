"""A short-lived SSH session. No database, policy fallback, Docker or network access."""
import json
from pathlib import Path
import select
import socket
from time import monotonic

PATH = Path(__file__).resolve().parent / 'run' / 'resident.sock'
IDLE = dict(seq=0, move=0, turn=0, use=False, jump=False)
FIELDS = ('protocol', 'tick', 'applied', 'retina', 'ears', 'sight', 'grounded',
          'front', 'left', 'right', 'energy', 'flow', 'stage', 'deliveries', 'item',
          'daylight', 'rain', 'contact')


def revision(state):
    return (state['protocol'], state.get('body'), state.get('revision'), state['applied'])


class Pilot:
    def __init__(self):
        self.sock = None
        self.last = -1
        self.request = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if self.sock is not None:
            self.sock.close()
        self.sock = self.request = None

    def act(self, state):
        now = monotonic()
        if type(state['tick']) is not int or state.get('protocol') not in (2, 3):
            raise ValueError('Invalid frame')
        if state['tick'] <= self.last:
            self.close()
        self.last = state['tick']
        try:
            if self.sock is None:
                self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
                self.sock.setblocking(False)
                self.sock.connect(str(PATH))
            if self.request is None:
                fields = FIELDS + (('body','revision','organs') if state['protocol']==3 else ())
                clean = {key: state[key] for key in fields}
                body = json.dumps([now, clean], allow_nan=False, separators=(',', ':')).encode()
                if len(body) > 8192:
                    raise ValueError('Oversize frame')
                self.sock.sendall(body)
                self.request = (self.last, now, revision(state))
            tick, sent, basis = self.request
            # One in flight. The resident may be busy checkpointing. Never replay motion.
            wait = .145
            if select.select([self.sock], [], [], wait)[0]:
                raw = self.sock.recv(1024)
                if not raw:
                    self.close()
                    return IDLE
                actual, action = json.loads(raw)
                self.request = None
                # Unity freezes simulation time between motor bursts. A delayed
                # result is safe only for that same unchanged body revision.
                if actual == tick and basis == revision(state) and monotonic()-sent < 6:
                    if state['protocol']==3 and action.get('seq') and (
                            action.get('body') != state['body'] or action.get('basis') != state['revision']):
                        return IDLE
                    return action
            elif monotonic()-sent > 6:
                self.close()
        except OSError:
            self.close()
        return IDLE
