"""Windows OpenSSH starts this process. stdout is reserved for protocol frames."""
import json
import sys
from kev_adapter import Pilot


def worker():
    with Pilot() as pilot:
        while True:
            line = sys.stdin.buffer.readline(8193)
            if not line:
                return
            if len(line) > 8192 or not line.endswith(b'\n'):
                raise ValueError('Oversize observation')
            state = json.loads(line)
            if state.get('protocol') not in (2, 3):
                raise ValueError('Install the sensory Unity project (protocol 2 or 3)')
            action = pilot.act(state)
            print(json.dumps([state['tick'], action], allow_nan=False), flush=True)


if __name__ == '__main__':
    if sys.argv[1:] != ['worker']:
        raise SystemExit('Use python3 -u link.py worker')
    worker()
