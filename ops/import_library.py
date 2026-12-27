"""Run on the operator host. Download only fixed, verified plain-text editions."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1] / 'library'
BASE = 'https://mirrors.xmission.com/gutenberg/'
MAX_BOOK = 2 * 1024**2


def import_book(book, folder, source=None, offline=False):
    number = str(int(book['id']))
    name = book['file']
    if not re.fullmatch(number + r'(-0)?\.txt', name):
        raise ValueError('Invalid edition filename')
    path = folder/name
    url = BASE + '/'.join([*number[:-1],number,name])
    if path.is_file():
        raw = path.read_bytes()
    elif source:
        raw = (source/name).read_bytes()
    elif offline:
        raise FileNotFoundError(path)
    else:
        with urlopen(url, timeout=25) as response:
            if response.url != url:
                raise ValueError('Unexpected mirror redirect')
            raw = response.read(MAX_BOOK + 1)
    if len(raw) > MAX_BOOK or sha256(raw).hexdigest() != book['sha256']:
        raise ValueError(f'Unexpected edition of {name}. Review its source before changing the catalog.')
    raw.decode('utf-8-sig')
    if not path.exists():
        folder.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as f:
            f.write(raw)
        os.chmod(f.name, 0o644)
        os.replace(f.name, path)
    return url


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline',action='store_true')
    parser.add_argument('--source',type=Path)
    args = parser.parse_args()
    for book in json.loads((ROOT/'catalog.json').read_text()).values():
        print(book['title'], import_book(book, ROOT/'books', args.source, args.offline))
