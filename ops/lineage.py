"""Host operator tool. Save opaque checkpoints and fork into empty Compose projects."""
import argparse
from contextlib import ExitStack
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
from pattern_lab.isolation import MAX_MEMORY, MAX_REPORT, MAX_CHECKPOINT, MAX_JOURNAL, read_length
from pattern_lab.journal import assemble

VAULT = Path(os.environ.get('KEV_VAULT', ROOT / 'data' / 'childhood' / 'checkpoints')).resolve()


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
        length = read_length(f, MAX_MEMORY)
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
        def fetch(filename):
            target = work / filename
            if source:
                shutil.copyfile(source / filename, target)
            else:
                # Docker cp also works on a cleanly stopped container.
                compose('cp', 'resident:/data/'+filename, str(target), project=project)
        fetch('current.kev')
        state = inspect(work / 'current.kev')
        assemble(work, fetch)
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


def stage_teachers(stack, command, teacher):
    teachers = []
    for i, entry in enumerate(teacher):
        source_name, _, choice = entry.partition(':')
        label(source_name)
        if choice and (not choice.isdecimal() or not 0 < int(choice) < 2**63):
            raise ValueError('Use a checkpoint name and optional numeric specialist ID')
        manifest_source = verify(source_name)
        directory = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=VAULT)))
        staged = directory/'teacher.kev'
        shutil.copyfile(VAULT/source_name/'current.kev', staged)
        staged.chmod(0o444)
        command += ['-v',str(staged)+f':/teachers/{i}.kev:ro']
        teachers.append(json.dumps(dict(name=source_name, ident=int(choice) if choice else None,
                                       digest=manifest_source['sha256']['current.kev'])))
    return teachers


def fork(name, branch, variant=None, farm_world=False, teacher=(), teaching='both', skills=16,
         garden_body=None, load_seed=0, recall_mode=None):
    manifest = verify(name)
    if len(teacher)>16 or not 1<=skills<=128:
        raise ValueError('Use up to 16 teachers and 1 to 128 roots per teacher')
    project = 'kev-' + label(branch)
    compose('build','resident',project=project)
    with ExitStack() as stack:
        source = stack.enter_context((VAULT/name/'current.kev').open('rb'))
        command = ['run','--rm','-T','--no-deps']
        teachers = stage_teachers(stack, command, teacher)
        command += ['resident','fork','--parent',name,'--digest',manifest['sha256']['current.kev']]
        if variant:
            command += ['--variant',variant]
        if farm_world:
            command.append('--farm-world')
        if garden_body:
            command += ['--garden-body', garden_body, '--load-seed', str(load_seed)]
        if recall_mode:
            command += ['--recall-mode', recall_mode]
        if teachers:
            command += ['--teaching',teaching,'--skills',str(skills)]
            for record in teachers:
                command += ['--teacher',record]
        compose(*command, project=project, stdin=source)
    print('Created', project, 'without starting it.')


def offline_container():
    return ['docker','run','-i','--rm','--init','--read-only','--network','none',
                        '--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','12',
                        '--memory','12g','--memory-swap','12g','--cpus','1',
                        '--tmpfs','/data:rw,noexec,nosuid,nodev,size=16g,uid=10001,gid=10001',
                        '--tmpfs','/feed:rw,noexec,nosuid,nodev,size=32m,uid=10001,gid=10001']


def specialists(name, image=None, ident=None, after=0):
    verify(name)
    if image is None:
        image = subprocess.check_output(['docker','build','-q','-f','Dockerfile.resident','.'],
                                        cwd=ROOT, text=True).strip()
    command = offline_container() + ['--entrypoint','python',image,'-B','-m',
                                      'pattern_lab.specialist_report','--after',str(after)]
    if ident is not None:
        command.extend(['--ident',str(ident)])
    with (VAULT/name/'current.kev').open('rb') as source:
        subprocess.run(command,stdin=source,check=True)


def trial(name, steps, variant, save_as=None, image=None, farm=False, body=None, history=False,
          seconds=None, probes=None, seed=0, omit_history_symbol=None, load_seed=None,
          recovery_from=None, observed_farm=False, hold_material=None, sampled=False,
          mixture=None, teacher=(), teaching='both', skills=16, unplug=(), plug=(), senses=None, research=None):
    if (teacher or unplug or plug) and mixture not in ('active', 'shadow'):
        raise ValueError('Select active or shadow routing to change specialists')
    if len(teacher) > 16 or not 1 <= skills <= 128:
        raise ValueError('Use up to 16 teachers and 1 to 128 roots per teacher')
    held, omit = hold_material, omit_history_symbol
    if save_as and (VAULT/label(save_as)).exists():
        raise FileExistsError(save_as)
    if held and not body:
        raise ValueError('A starting material requires a body trial')
    if observed_farm:
        farm = True
    if probes is not None:
        if not 1 <= probes <= 140 or not 0 <= seed <= 2147483647 or farm or body or seconds is not None:
            raise ValueError('Use 1–140 distant probes in the ordinary world with a nonnegative seed')
        steps = 48 * (probes + 2*((probes+4)//5))
        history = variant != 'reference'
    if not 1 <= steps <= 10000:
        raise ValueError('Expected 1–10000 choices')
    if seconds is not None and not 0 < seconds <= 604800:
        raise ValueError('Expected simulated duration within seven days')
    manifest = verify(name)
    if load_seed is not None and (not body or not 0 <= load_seed <= 2147483647):
        raise ValueError('Use a nonnegative load seed in a body trial')
    recovery = None
    if recovery_from:
        if body != 'independent' or seconds is None:
            raise ValueError('A recorded recovery requires --body independent and --seconds')
        verify(recovery_from)
        prior = inspect(VAULT/recovery_from/'current.kev')
        physical = prior['playground'].get('body') or {}
        if (not prior.get('lineage') or prior['lineage'][-1]['digest'] != manifest['sha256']['current.kev']
                or physical.get('mode') != 'restricted' or 'intakes' not in physical
                or load_seed != physical.get('load_seed') or held != physical.get('initial_hand')
                or prior.get('variant','reference') != variant
                or abs(physical['at'] - physical['start'] - seconds) > 1e-5):
            raise ValueError('Recovery copy must share a parent, load seed and time horizon')
        recovery = physical['intakes']
    if not image:
        image = subprocess.check_output(['docker','build','-q','-f','Dockerfile.resident','.'],
                                        cwd=ROOT, text=True).strip()
    # Resolve a mutable tag once and launch exactly the revision in the report.
    image = subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',image], text=True).strip()
    with ExitStack() as stack:
        source = stack.enter_context((VAULT/name/'current.kev').open('rb'))
        command = offline_container() + ['-v',str(ROOT/'ops'/'trial.py')+':/app/trial.py:ro']
        # Only immutable copies of the selected snapshots enter a disposable
        # container. Each source is opened by a separate confined worker.
        teachers = stage_teachers(stack, command, teacher)
        if mixture:
            command += ['-e', 'KEV_MIXTURE=' + mixture]
        if research:
            command += ['-e', 'KEV_RESEARCH=' + research]
        if senses:
            command += ['-e', 'KEV_SENSES=' + senses]
        if omit:
            if not history or not re.fullmatch('[a-zA-Z0-9_-]{1,32}/[a-zA-Z0-9_-]{1,32}', omit):
                raise ValueError('Mask one historical role/value on a history-enabled copy')
        if history or probes:
            if history and variant not in ('delayed-relational','recall','prospective','intent','masked','relational','withheld'):
                raise ValueError('History import requires the recall variant')
            directory = Path(stack.enter_context(tempfile.TemporaryDirectory(dir=VAULT)))
            journal_copy = directory/'actions.jsonl'
            shutil.copyfile(VAULT/name/'actions.jsonl', journal_copy)
            journal_copy.chmod(0o444)
            command += ['-v',str(journal_copy)+':/history/actions.jsonl:ro']
        command += ['--entrypoint','python',image,'-B','-m','trial',
                        name,manifest['sha256']['current.kev'],str(steps),variant,'--image-id',image]
        if teachers:
            command += ['--teaching',teaching,'--skills',str(skills)]
            for record in teachers:
                command += ['--teacher',record]
        for ident in unplug:
            command += ['--unplug',str(ident)]
        for ident in plug:
            command += ['--plug',str(ident)]
        if sampled or held:
            command.append('--sampled')
        if probes:
            command.extend(['--probes', str(probes), '--seed', str(seed)])
        if farm:
            command.append('--farm')
            if observed_farm or body:
                command.append('--observed-farm')
        if body:
            command.extend(['--physics', body])
            if held:
                command.extend(['--hold-material',held])
            if load_seed is not None:
                command.extend(['--load-seed', str(load_seed)])
            if recovery is not None:
                command.extend(['--recovery', json.dumps(recovery)])
        if history:
            command.append('--history')
            if omit:
                command.extend(['--omit-history-symbol', omit])
        if seconds is not None:
            command.extend(['--seconds', str(seconds)])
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
                size = read_length(output, cap)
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
            if (report['choices'] > steps or (seconds is None and not probes and report['choices'] != steps)
                    or (probes and report['probes']['totals']['far']['assigned'] != probes)
                    or report['variant'] != variant):
                raise ValueError('Trial metadata mismatch')
            capture(save_as,'trial',Path(folder))
            verify(save_as)
            print(json.dumps(dict(report, snapshot=save_as),indent=2))


def shared_trial(first, second, steps, image=None, save_as=None, resume=None, feed=False, pace=0, messages='intact'):
    if not 1 <= steps <= 10000:
        raise ValueError('Expected 1–10000 shared choices')
    for name in (first, second):
        verify(name)
    if save_as and (VAULT/label(save_as)).exists():
        raise FileExistsError(save_as)
    if not 0 <= pace <= 60:
        raise ValueError('Pace must be between zero and 60 seconds')
    if not image:
        image = subprocess.check_output(['docker','build','-q','-f','Dockerfile.resident','.'],
                                        cwd=ROOT, text=True).strip()
    with tempfile.TemporaryDirectory(dir=VAULT) as folder:
        mounts = []
        for index, name in enumerate((first, second)):
            target = Path(folder)/f'{index}.kev'
            shutil.copyfile(VAULT/name/'current.kev', target)
            target.chmod(0o444)
            mounts += ['-v', str(target)+f':/seed/{index}.kev:ro']
        command = ['docker','run','--rm','--init','--read-only','--network','none',
                   '--cap-drop','ALL','--security-opt','no-new-privileges','--pids-limit','12',
                   '--memory','12g','--memory-swap','12g','--cpus','1',
                   '-v',str(ROOT/'ops'/'shared_trial.py')+':/app/shared_trial.py:ro', *mounts]
        if resume:
            source = VAULT/label(resume)
            meta = json.loads((source/'world.json').read_text())
            manifest_path = source/'manifest.json'
            if manifest_path.exists():
                manifest = json.loads(manifest_path.read_text())
                if manifest['parents'] != [first, second]:
                    raise ValueError('Shared checkpoint parent names do not match')
                for filename, expected in manifest['sha256'].items():
                    if digest(source/filename) != expected:
                        raise ValueError('Shared checkpoint checksum mismatch')
            staged = Path(folder)/'resume'
            staged.mkdir(mode=0o755)
            staged.chmod(0o755)
            for filename in ('a.sqlite3','b.sqlite3','world.json'):
                shutil.copyfile(source/filename, staged/filename)
                (staged/filename).chmod(0o444)
            for actor in ('a','b'):
                if digest(staged/(actor+'.sqlite3')) != meta['sha256'][actor]:
                    raise ValueError('Shared checkpoint checksum mismatch')
            command += ['-v',str(staged)+':/resume:ro']
        if save_as:
            output = Path(folder)/'output'
            output.mkdir(mode=0o777)
            output.chmod(0o777)  # writable only through this private bind mount
            command += ['-v',str(output)+':/output:rw']
        if feed:
            subprocess.run(['docker','volume','create','kev-shared_telemetry'], check=True,
                           stdout=subprocess.DEVNULL)
            command += ['-v','kev-shared_telemetry:/feed:rw']
        command += ['--entrypoint','python',image,'-B','-m','shared_trial',
                    '/seed/0.kev','/seed/1.kev',str(steps)]
        if resume:
            command += ['--resume','/resume']
        if save_as:
            command += ['--output','/output']
        if feed:
            command += ['--feed','/feed']
        if pace:
            command += ['--pace',str(pace)]
        command += ['--messages',messages]
        if save_as:
            log_path = Path(folder)/'actions.jsonl'
            with log_path.open('wb') as log, subprocess.Popen(command, stdout=subprocess.PIPE) as process:
                try:
                    for line in process.stdout:
                        log.write(line)
                        if log.tell() > MAX_JOURNAL:
                            raise ValueError('Shared journal exceeds limit')
                        sys.stdout.buffer.write(line)
                        sys.stdout.buffer.flush()
                except BaseException:
                    process.kill()
                    raise
                if process.wait():
                    raise subprocess.CalledProcessError(process.returncode, command)
                log.flush()
                os.fsync(log.fileno())
        else:
            subprocess.run(command, check=True)
        if save_as:
            meta = json.loads((output/'world.json').read_text())
            for actor in ('a','b'):
                if digest(output/(actor+'.sqlite3')) != meta['sha256'][actor]:
                    raise ValueError('Shared checkpoint checksum mismatch')
            shutil.move(log_path, output/'actions.jsonl')
            manifest = dict(version=1, name=save_as, parents=[first,second], resume=resume,
                            tick=meta['world']['tick'], sha256={filename:digest(output/filename)
                            for filename in ('a.sqlite3','b.sqlite3','world.json','actions.jsonl')})
            (output/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
            output.chmod(0o700)
            for child in output.iterdir():
                child.chmod(0o400)
            output.rename(VAULT/save_as)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='op',required=True)
    save = commands.add_parser('capture')
    save.add_argument('name',type=label)
    save.add_argument('--project',type=label)
    commands.add_parser('verify').add_argument('name',type=label)
    comparison = commands.add_parser('compare')
    comparison.add_argument('reference',type=label)
    comparison.add_argument('candidate',type=label)
    catalogue = commands.add_parser('specialists')
    catalogue.add_argument('name',type=label)
    catalogue.add_argument('--id', type=int, dest='ident')
    catalogue.add_argument('--after', type=int, default=0)
    catalogue.add_argument('--image')
    branch = commands.add_parser('fork')
    branch.add_argument('name',type=label)
    branch.add_argument('branch',type=label)
    branch.add_argument('--variant',choices=['context','elapsed','adaptive','delayed','delayed-relational','recall','prospective','intent','masked','relational','withheld'])
    branch.add_argument('--garden-body', choices=['control','restricted'])
    branch.add_argument('--load-seed', type=int, default=0)
    branch.add_argument('--recall-mode', choices=['off','shadow','active'])
    branch.add_argument('--farm-world', action='store_true', help='Add observed farm physics to a main learner')
    branch.add_argument('--teacher', action='append', default=[], metavar='CHECKPOINT[:ID]')
    branch.add_argument('--teaching', choices=['skill','lesson','both'], default='both')
    branch.add_argument('--skills', type=int, default=16)
    run = commands.add_parser('trial')
    run.add_argument('name',type=label)
    run.add_argument('--mixture', choices=['off','shadow','active'])
    run.add_argument('--teacher', action='append', default=[], metavar='CHECKPOINT[:ID]',
                     help='Import transferable specialists from a saved KEV. Repeat for several teachers.')
    run.add_argument('--teaching', choices=['skill','lesson','both'], default='both')
    run.add_argument('--skills', type=int, default=16, help='Maximum root specialists per teacher')
    run.add_argument('--unplug', action='append', type=int, default=[])
    run.add_argument('--plug', action='append', type=int, default=[])
    horizon = run.add_mutually_exclusive_group()
    horizon.add_argument('--steps',type=int,default=300)
    horizon.add_argument('--probes',type=int,help='Assigned distant requests plus nearby and unseen controls')
    run.add_argument('--seed',type=int,default=0,help='Paired probe schedule seed')
    run.add_argument('--variant',choices=['reference','context','elapsed','adaptive','delayed','delayed-relational','recall','prospective','intent','masked','relational','withheld'],default='reference')
    run.add_argument('--farm',action='store_true',help='Start a matched copy at the garden beds')
    run.add_argument('--observed-farm',action='store_true',help='Present physical harvest effects without signed credit or site IDs')
    run.add_argument('--research', choices=['off','shadow','active'])
    run.add_argument('--senses', choices=['off','shadow','active'],
                     help='Use original readings, extended readings with shadow plans, or active plans')
    run.add_argument('--body', choices=['restricted', 'control', 'independent', 'reversal'], help='Enable the experimental body')
    run.add_argument('--hold-material',choices=['ration','pellet'],help='Give all matched copies an initial consumption opportunity')
    run.add_argument('--load-seed',type=int,help='Use shuffled loads and timed physical effort in body trials')
    run.add_argument('--recovery-from',type=label,help='Replay the intake schedule of a matched restricted checkpoint')
    run.add_argument('--sampled',action='store_true',help='Sample graph and save every 120 choices, as in probe and held-material trials')
    run.add_argument('--history', action='store_true', help='Import the parent journal observations into recall')
    run.add_argument('--omit-history-symbol',help='Exclude one exact role/value from imported observations only')
    run.add_argument('--seconds', type=float, help='Stop at this simulated-time horizon, subject to the choice limit')
    run.add_argument('--save-as',type=label)
    run.add_argument('--image',help='Existing resident image for a reproducible comparison')
    shared = commands.add_parser('shared-trial')
    shared.add_argument('first', type=label)
    shared.add_argument('second', type=label)
    shared.add_argument('--steps', type=int, default=30)
    shared.add_argument('--image', help='Existing resident image')
    shared.add_argument('--save-as', type=label, help='Save a private shared checkpoint')
    shared.add_argument('--resume', type=label, help='Resume a private shared checkpoint')
    shared.add_argument('--feed', action='store_true', help='Publish read-only shared telemetry')
    shared.add_argument('--pace', type=float, default=0, help='Seconds between shared world steps')
    shared.add_argument('--messages', choices=['intact','silent'], default='intact')
    args = parser.parse_args()
    if args.op == 'compare':
        from pattern_lab.development_metrics import compare
        rows = []
        for name in (args.reference,args.candidate):
            verify(name)
            row = inspect(VAULT/name/'current.kev').get('learning')
            if not row:
                raise ValueError('No prospective metrics for '+name)
            rows.append(row)
        print(json.dumps(compare(*rows),indent=2))
    elif args.op == 'specialists':
        specialists(args.name, args.image, args.ident, args.after)
    elif args.op == 'shared-trial':
        shared_trial(args.first, args.second, args.steps, args.image, args.save_as, args.resume, args.feed, args.pace, args.messages)
    elif args.op == 'trial':
        trial(**{key:value for key, value in vars(args).items() if key != 'op'})
    elif args.op == 'fork':
        fork(args.name, args.branch, args.variant, args.farm_world, args.teacher, args.teaching, args.skills,
                 args.garden_body, args.load_seed, args.recall_mode)
    else:
        print(json.dumps(capture(args.name,args.project) if args.op=='capture'
                         else verify(args.name),indent=2))


if __name__ == '__main__':
    main()
