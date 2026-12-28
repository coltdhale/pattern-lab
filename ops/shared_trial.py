"""Run two confined workers in one disposable shared world."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import signal
import sys
import threading
import time

from pattern_lab import resident
from pattern_lab.shared_residence import SharedResidence
from pattern_lab.shared_world import SharedWorld


def main():
    stopping = threading.Event()
    def stop(*_):
        stopping.set()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('first')
    parser.add_argument('second')
    parser.add_argument('steps', type=int)
    parser.add_argument('--output', help='Empty directory for a shared checkpoint')
    parser.add_argument('--resume', help='Resume a previously verified shared checkpoint')
    parser.add_argument('--feed', help='Directory for read-only live telemetry')
    parser.add_argument('--pace', type=float, default=0, help='Real seconds between world steps')
    parser.add_argument('--messages', choices=['intact', 'silent'], default='intact')
    args = parser.parse_args()
    steps = args.steps
    if not 1 <= steps <= 10000:
        raise ValueError('Steps must be between 1 and 10000')
    if not 0 <= args.pace <= 60:
        raise ValueError('Pace must be between zero and 60 seconds')
    saved = []
    if args.resume:
        source = Path(args.resume)
        metadata = json.loads((source/'world.json').read_text())
        for name in ('a', 'b'):
            image = (source/(name+'.sqlite3')).read_bytes()
            if sha256(image).hexdigest() != metadata['sha256'][name]:
                raise ValueError('Shared checkpoint checksum mismatch')
            saved.append((dict(active=metadata['active'], born=metadata['origin'],
                               variant=metadata['variants'][name]), image))
        world = SharedWorld(metadata['world'])
    else:
        for path in (args.first, args.second):
            with open(path, 'rb') as source:
                saved.append(resident.read_checkpoint(source))
        world = SharedWorld.create()
        world.state['objects']['stone'] = [0, 0]
    workers = {}
    try:
        for name, (state, image) in zip(('a', 'b'), saved):
            flags = dict(discover=True) if 'discovery' in state else {}
            workers[name] = resident.Worker(image, state.get('variant', 'reference'), **flags)
        # Shared time starts after both parent lifetimes so neither worker's
        # monotonic clock moves backwards.
        start = max(state['active'] for state, _ in saved)
        origin = max(state['born'] for state, _ in saved)
        session = SharedResidence(world, workers, messages=args.messages)
        completed = 0
        for tick in range(steps):
            if stopping.is_set():
                break
            world_tick = world.state['tick']
            events = session.step(start + 2*tick, origin + start + 2*tick)
            completed += 1
            print(json.dumps(dict(tick=world_tick, actors=events), separators=(',', ':'), allow_nan=False), flush=True)
            if args.feed:
                feed = Path(args.feed)
                payload = dict(status='running', updated=time.time(), world=world.snapshot(), actors=events)
                temp = feed/'shared.tmp'
                temp.write_text(json.dumps(payload, separators=(',', ':'), allow_nan=False))
                temp.replace(feed/'live.json')
            if args.pace:
                stopping.wait(args.pace)
        checksums = {}
        if args.output:
            output = Path(args.output)
            if any(output.iterdir()):
                raise ValueError('Shared checkpoint directory must be empty')
        for name, worker in workers.items():
            image = worker.call('save')
            checksums[name] = sha256(image).hexdigest()
            if args.output:
                (output/(name+'.sqlite3')).write_bytes(image)
            print(json.dumps(dict(actor=name, snapshot_bytes=len(image))), flush=True)
        if args.output:
            metadata = dict(version=1, active=start + 2*completed, origin=origin, messages=args.messages,
                            variants={name:state.get('variant','reference')
                                      for name,(state,_) in zip(('a','b'),saved)},
                            world=world.snapshot(), sha256=checksums)
            (output/'world.json').write_text(json.dumps(metadata, separators=(',', ':'))+'\n')
        if args.feed and completed:
            payload['status'] = 'stopped'
            payload['updated'] = time.time()
            temp = Path(args.feed)/'shared.tmp'
            temp.write_text(json.dumps(payload, separators=(',', ':'), allow_nan=False))
            temp.replace(Path(args.feed)/'live.json')
    finally:
        for worker in workers.values():
            worker.close()


if __name__ == '__main__':
    main()
