"""Checkpoint-bound journal rollover. Only the supervisor can write these files."""
from hashlib import sha256
import json
import os
import re
import shutil

from .isolation import MAX_JOURNAL, encoded


MAX_SEGMENTS = 16
ROLLOVER = MAX_JOURNAL * 7 // 8
ACTIVE = 'actions.jsonl'


def _sync(directory):
    fd = os.open(directory, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _seal(directory, source, staging):
    # A crash before the new header is durable must leave an independently
    # appendable log. A hard link to the active file would corrupt the archive.
    digest = sha256()
    with source.open('rb') as log, staging.open('wb') as out:
        for block in iter(lambda: log.read(1024**2), b''):
            digest.update(block)
            out.write(block)
        out.flush()
        os.fsync(out.fileno())
    name = digest.hexdigest()
    sealed = directory / f'actions-{name}.jsonl'
    staging.replace(sealed)
    _sync(directory)
    return name


def rollover(directory, state, limit):
    """Run only after a durable checkpoint, before the next decision."""
    source = directory / ACTIVE
    if not limit or not source.exists() or source.stat().st_size < ROLLOVER:
        return
    size = source.stat().st_size
    if (size > MAX_JOURNAL or len(list(directory.glob('actions-*.jsonl'))) >= limit
            or shutil.disk_usage(directory).free < 2*1024**3 + size):
        return  # The original hard stop still applies. Never delete history.
    staging = directory / 'journal-staging'
    try:
        digest = _seal(directory, source, staging)
        header = dict(topic='Segment', previous=digest, bytes=size,
                      events=state['events'], at=state['saved'])
        with staging.open('wb') as out:
            out.write(encoded(header) + b'\n')
            out.flush()
            os.fsync(out.fileno())
        staging.replace(source)
        _sync(directory)
    finally:
        staging.unlink(missing_ok=True)


def assemble(directory, fetch):
    """Restore a flat journal in a private capture directory, newest link first."""
    active = directory / ACTIVE
    fetch(ACTIVE)
    pieces = [active]
    while True:
        with pieces[-1].open('rb') as source:
            first = source.readline(1024)
        # A legacy first event can be larger than a segment header.
        if not first.endswith(b'\n'):
            break
        row = json.loads(first)
        if row.get('topic') != 'Segment':
            break
        digest, length = row.get('previous'), row.get('bytes')
        if (not isinstance(digest, str) or not re.fullmatch('[a-f0-9]{64}', digest)
                or type(length) is not int or not 0 < length <= MAX_JOURNAL
                or len(pieces) > MAX_SEGMENTS):
            raise ValueError('Invalid journal segment header')
        part = directory / f'actions-{digest}.jsonl'
        if part in pieces:
            raise ValueError('Repeated journal segment')
        fetch(part.name)
        check = sha256()
        with part.open('rb') as source:
            if part.stat().st_size != length:
                raise ValueError('Journal segment length mismatch')
            for block in iter(lambda: source.read(1024**2), b''):
                check.update(block)
        if check.hexdigest() != digest:
            raise ValueError('Journal segment checksum mismatch')
        pieces.append(part)
    if len(pieces) == 1:
        return
    joined = directory / 'joined'
    with joined.open('wb') as out:
        for part in reversed(pieces):
            with part.open('rb') as source:
                if part != pieces[-1]:
                    source.readline()  # Exclude the verified link itself.
                shutil.copyfileobj(source, out, 1024**2)
            part.unlink()
    joined.replace(active)
