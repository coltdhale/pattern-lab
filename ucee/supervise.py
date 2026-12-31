"""Keep the development loop alive with a hard wall limit per generation."""
import fcntl
import signal
import subprocess
import sys
import time
from engine import ROOT

def main():
    ROOT.mkdir(exist_ok=True,parents=True)
    with (ROOT/'engine.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            # Only a completed generation replaces the checkpoint. Failing closed
            # makes a broken invariant visible as a stale feed until repaired.
            try:
                subprocess.run([sys.executable,'-B','engine.py'],check=True,timeout=90)
            except (subprocess.SubprocessError,OSError) as exc:
                print('Search stopped',exc,flush=True)
                signal.pause()
                return
            time.sleep(12)

if __name__=='__main__':
    main()
