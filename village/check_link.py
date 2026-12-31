"""Exercise the SSH stdin/stdout contract on a temporary Unix socket only."""
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import time

from server.kev_adapter import FIELDS, IDLE


def check():
    with tempfile.TemporaryDirectory() as tmp, socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as sock:
        root = Path(tmp)
        for script in ('link.py', 'kev_adapter.py'):
            shutil.copyfile(Path(__file__).parent/'server'/script, root/script)
        (root/'run').mkdir()
        sock.bind(str(root/'run/resident.sock'))
        sock.settimeout(2)
        sock.listen()
        with subprocess.Popen([sys.executable, '-B', 'link.py', 'worker'], cwd=root, text=True,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE) as worker:
            def send(tick, applied):
                state = dict.fromkeys(FIELDS, 0)
                state.update(protocol=2, tick=tick, applied=applied, goal='secret', bearing=45)
                worker.stdin.write(json.dumps(state)+'\n')
                worker.stdin.flush()

            try:
                send(1, 0)
                with sock.accept()[0] as peer:
                    peer.settimeout(2)
                    _, clean = json.loads(peer.recv(8192))
                    assert set(clean) == set(FIELDS)
                    assert json.loads(worker.stdout.readline()) == [1, IDLE]
                    # A slow decision can complete while the body is still frozen.
                    time.sleep(.05)
                    command = dict(IDLE, seq=101, turn=-1)
                    peer.send(json.dumps([1, command]).encode())
                    send(2, 0)
                    assert json.loads(worker.stdout.readline()) == [2, command]
                    send(3, 101)
                    assert json.loads(peer.recv(8192))[1]['applied'] == 101
                    assert json.loads(worker.stdout.readline()) == [3, IDLE]
                    # Stale replies cannot move a different body revision.
                    peer.send(json.dumps([3, command]).encode())
                    send(4, 102)
                    assert json.loads(worker.stdout.readline()) == [4, IDLE]
            finally:
                worker.stdin.close()
                assert worker.wait(timeout=3) == 0
    print('SSH worker framing, field filtering, idle and late replies passed')


if __name__ == '__main__':
    check()
