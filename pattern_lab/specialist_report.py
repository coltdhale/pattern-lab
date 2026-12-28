"""Read the catalogue of a private snapshot inside a disposable container."""
import argparse
import json
import sys

from .resident import Worker, read_checkpoint


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--ident', type=int)
    parser.add_argument('--after', type=int, default=0)
    args = parser.parse_args()
    state, image = read_checkpoint(sys.stdin.buffer)
    worker = Worker(image, state.get('variant', 'reference'),
                    discover='discovery' in state, mixture='shadow')
    del image
    try:
        if args.ident is not None:
            report = worker.call('explain', ident=args.ident)
        else:
            report = worker.call('specialists', after=args.after)
        print(json.dumps(report, indent=2, allow_nan=False))
    finally:
        worker.close()


if __name__ == '__main__':
    main()
