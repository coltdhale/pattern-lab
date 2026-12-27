"""Stage a relational planner on an archived resident, then install on the exact stopped parent."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from lineage import VAULT, capture, compose, inspect, label, offline_container, verify


def history(name):
    current = verify(label(name))
    state = inspect(VAULT/name/'current.kev')
    archives = []
    for entry in state.get('lineage', []):
        parent = verify(label(entry['parent']))
        if (parent['sha256']['current.kev'] != entry['digest']
                or parent['decisions'] != entry['events']):
            raise ValueError('Parent does not match fork history')
        archives.append(parent['name'])
    return current, archives + [name]


def stage(name, destination, image):
    manifest, names = history(name)
    if (VAULT/label(destination)).exists():
        raise FileExistsError(destination)
    parent = manifest['sha256']['current.kev']
    with tempfile.TemporaryDirectory(dir=VAULT) as path, tempfile.TemporaryFile(dir=VAULT) as inputs:
        folder = Path(path)
        with (VAULT/name/'current.kev').open('rb') as f:
            shutil.copyfileobj(f, inputs)
        for archive in names:
            with (VAULT/archive/'actions.jsonl').open('rb') as f:
                shutil.copyfileobj(f, inputs)
        inputs.seek(0)
        command = offline_container() + ['--entrypoint','python',image,'-B','-m','pattern_lab.promotion',parent]
        with (folder/'current.kev').open('wb') as out:
            subprocess.run(command, stdin=inputs, stdout=out, check=True)
        shutil.copyfile(VAULT/name/'actions.jsonl', folder/'actions.jsonl')
        capture(destination, project=manifest['source'], source=folder)
    verify(destination)
    return inspect(VAULT/destination/'current.kev')['promotion']


def install(name, project):
    m = verify(label(name))
    if m['source'] != project:
        raise ValueError('Wrong resident project')
    checkpoint = VAULT/name/'current.kev'
    summary = inspect(checkpoint)['promotion']
    with checkpoint.open('rb') as f:
        compose('run','--rm','-T','--no-deps','--pull','never','--entrypoint','python',
                'resident','-B','-m','pattern_lab.promotion',summary['parent'],
                '--install',m['sha256']['current.kev'],project=project,stdin=f)
    return summary


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest='command', required=True)
    build = commands.add_parser('stage')
    build.add_argument('name', type=label)
    build.add_argument('destination', type=label)
    build.add_argument('--image', required=True)
    apply = commands.add_parser('install')
    apply.add_argument('name', type=label)
    apply.add_argument('--project', type=label, required=True)
    args = p.parse_args()
    result = (stage(args.name, args.destination, args.image) if args.command == 'stage'
              else install(args.name, args.project))
    print(json.dumps(result, indent=2))
