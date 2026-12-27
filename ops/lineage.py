"""Host operator tool. Save opaque checkpoints and fork into empty Compose projects."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pattern_lab.isolation import MAX_MEMORY, MAX_REPORT, MAX_CHECKPOINT, MAX_JOURNAL

VAULT = ROOT / 'data' / 'childhood' / 'checkpoints'


def label(name):
    if not re.fullmatch('[a-z0-9][a-z0-9-]{0,39}', name):
        raise ValueError('Use a short lowercase checkpoint or branch name')
    return name


def compose(*args, project=None, **kwargs):
    flags = ['-p', project] if project else []
    subprocess.run(['docker', 'compose', *flags, *args], check=True, cwd=ROOT, **kwargs)


def digest(path):
    h = sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def inspect(path):
    # Never open the learner's SQLite database outside its confined worker.
    with path.open('rb') as f:
        size, = struct.unpack('!I', f.read(4))
        if not 0 < size <= MAX_REPORT:
            raise ValueError('Invalid metadata size')
        state = json.loads(f.read(size))
        length, = struct.unpack('!I', f.read(4))
        if (state['version'] != 1 or not 0 < length <= MAX_MEMORY
                or f.tell()+length != path.stat().st_size or f.read(16) != b'SQLite format 3\0'):
            raise ValueError('Invalid checkpoint')
    return state


def capture(name, project=None, source=None):
    dest = VAULT / label(name)
    VAULT.mkdir(parents=True, exist_ok=True, mode=0o700)
    if dest.exists():
        raise FileExistsError(dest)
    work = Path(tempfile.mkdtemp(dir=VAULT))
    try:
        for filename in ('current.kev', 'actions.jsonl'):
            target = work / filename
            if source:
                shutil.copyfile(source / filename, target)
            else:
                # Docker cp also works on a cleanly stopped container.
                compose('cp', 'resident:/data/'+filename, str(target), project=project)
        state = inspect(work / 'current.kev')
        # A rollback can reuse decision numbers. Keep journal history up to
        # the latest occurrence matching both the checkpoint and its time.
        seen = 0
        end = 0 if state['events'] == 0 else None
        with (work / 'actions.jsonl').open('r+b') as f:
            while line := f.readline():
                if not line.endswith(b'\n'):
                    break  # Docker may have copied a concurrent append.
                row = json.loads(line)
                if row.get('topic') == 'Fork':
                    seen = row['events']
                elif row.get('at', row.get('updated', 0)) > (state['saved'] or 0):
                    break
                elif 'number' in row:
                    seen = row['number']
                if seen == state['events']:
                    end = f.tell()
            if end is None:
                raise ValueError('Journal does not cover checkpoint')
            f.truncate(end)
        manifest = dict(version=1, name=name, source=project or 'resident', saved=state['saved'],
                        variant=state.get('variant','reference'),
                        lineage=state.get('lineage', []), decisions=state['events'],
                        steps=state.get('playground',{}).get('steps',0),
                        sha256={k:digest(work/k) for k in ('current.kev','actions.jsonl')})
        (work/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
        for path in work.iterdir():
            path.chmod(0o400)
        work.rename(dest)
        return manifest
    finally:
        if work.exists():
            shutil.rmtree(work)


def verify(name):
    path = VAULT / label(name)
    manifest = json.loads((path/'manifest.json').read_text())
    for filename in ('current.kev','actions.jsonl'):
        if manifest['sha256'][filename] != digest(path / filename):
            raise ValueError('Archive checksum mismatch')
    state = inspect(path / 'current.kev')
    if manifest['name'] != name or state['events'] != manifest['decisions']:
        raise ValueError('Archive metadata mismatch')
    return manifest


def fork(name, branch, variant=None):
    manifest = verify(name)
    project = 'kev-' + label(branch)
    compose('build','resident',project=project)
    with (VAULT/name/'current.kev').open('rb') as f:
        compose('run','--rm','-T','--no-deps','resident','fork','--parent',name,
                '--digest',manifest['sha256']['current.kev'],*(['--variant',variant] if variant else []),
                project=project,stdin=f)
    print('Created', project, 'without starting it.')


def trial(name, steps, variant, save_as=None, image=None, farm=False):
    if save_as and (VAULT/label(save_as)).exists():
        raise FileExistsError(save_as)
    if not 1 <= steps <= 10000:
        raise ValueError('Expected 1–10000 choices')
    manifest = verify(name)
    if not image:
        image = subprocess.check_output(['docker','build','-q','-f','Dockerfile.resident','.'],
                                        cwd=ROOT, text=True).strip()
    with (VAULT/name/'current.kev').open('rb') as source:
        command = ['docker','run','-i','--rm','--init','--read-only','--network','none',
                        '--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','12',
                        '--memory','3g','--memory-swap','3g','--cpus','1',
                        '--tmpfs','/data:rw,noexec,nosuid,nodev,size=3g,uid=10001,gid=10001',
                        '--tmpfs','/feed:rw,noexec,nosuid,nodev,size=32m,uid=10001,gid=10001',
                        '-v',str(ROOT/'ops'/'trial.py')+':/app/trial.py:ro',
                        '--entrypoint','python',image,'-B','-m','trial',
                        name,manifest['sha256']['current.kev'],str(steps),variant]
        if farm:
            command.append('--farm')
        if not save_as:
            subprocess.run(command,check=True,stdin=source)
            return
        # The container never mounts the host archive. Import only two
        # size-limited opaque files, with fixed names, after a clean trial.
        with tempfile.TemporaryDirectory(dir=VAULT) as folder, tempfile.TemporaryFile(dir=VAULT) as output:
            subprocess.run(command+['--export'], check=True, stdin=source, stdout=output)
            output.seek(0)
            for filename, cap in [('current.kev', MAX_CHECKPOINT),
                                  ('actions.jsonl', MAX_JOURNAL + 1024**2)]:
                size, = struct.unpack('!I',output.read(4))
                if not 0 < size <= cap:
                    raise ValueError('Bad trial export size')
                with (Path(folder)/filename).open('wb') as dest:
                    while size:
                        part = output.read(min(size,1024**2))
                        if not part:
                            raise ValueError('Incomplete trial export')
                        dest.write(part)
                        size -= len(part)
            report = json.loads(output.read(1024**2))
            if report['choices'] != steps or report['variant'] != variant:
                raise ValueError('Trial metadata mismatch')
            capture(save_as,'trial',Path(folder))
            verify(save_as)
            print(json.dumps(dict(report, snapshot=save_as),indent=2))


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='op',required=True)
    save = commands.add_parser('capture')
    save.add_argument('name',type=label)
    save.add_argument('--project',type=label)
    commands.add_parser('verify').add_argument('name',type=label)
    branch = commands.add_parser('fork')
    branch.add_argument('name',type=label)
    branch.add_argument('branch',type=label)
    branch.add_argument('--variant',choices=['context','adaptive','delayed'])
    run = commands.add_parser('trial')
    run.add_argument('name',type=label)
    run.add_argument('--steps',type=int,default=300)
    run.add_argument('--variant',choices=['reference','context','adaptive','delayed'],default='reference')
    run.add_argument('--farm',action='store_true',help='Start a matched copy at the garden beds')
    run.add_argument('--save-as',type=label)
    run.add_argument('--image',help='Existing resident image for a reproducible comparison')
    args = parser.parse_args()
    if args.op == 'trial':
        trial(args.name, args.steps, args.variant, args.save_as, args.image, args.farm)
    elif args.op == 'fork':
        fork(args.name, args.branch, args.variant)
    else:
        print(json.dumps(capture(args.name,args.project) if args.op=='capture'
                         else verify(args.name),indent=2))


if __name__ == '__main__':
    main()
