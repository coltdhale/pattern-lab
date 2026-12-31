"""Explicit entry points only. No background worker or automatic activation."""
from argparse import ArgumentParser
from pathlib import Path


def main():
    parser=ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='action',required=True)
    for target in ('search','freeze','replay'):
        cmd=commands.add_parser(target)
        cmd.add_argument('name')
        if target=='search':
            cmd.add_argument('--variant',choices=('guided','random','pooled','fixed-generator','no-reuse'))
            cmd.add_argument('--rounds',type=int,default=1)
            cmd.add_argument('--workers',type=int,default=1)
            cmd.add_argument('--snapshot',type=Path)
        if target=='replay':
            cmd.add_argument('winner')
            cmd.add_argument('--id',action='append',required=True)
            cmd.add_argument('--seed',type=int,action='append')
    commands.add_parser('qualify')
    args=parser.parse_args()
    if args.action=='qualify':
        from .qualification import assess
        assess(Path('/submission.json'),Path('/assessment'))
    else:
        from . import search
        if args.action=='search':
            search.run(args.name,args.rounds,args.workers,args.snapshot,args.variant)
        elif args.action=='freeze':
            search.freeze(args.name)
        elif args.action=='replay':
            search.replay(args.name,args.winner,args.id,args.seed or search.PRIMARY)


if __name__=='__main__':
    main()
