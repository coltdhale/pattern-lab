"""Supervisor-only local reading desk. The learner sees one plain-text page at a time."""
from hashlib import sha256
import json
from pathlib import Path
import re
import textwrap


def passages(text, start):
    lines = []
    for line in text.splitlines()[start-1:]:
        if re.match(r'^(?:\*\*\* END OF |End of (?:the )?Project Gutenberg)', line, re.I):
            break
        if not line.lstrip().startswith('[Illustration'):
            lines.append(line)
    else:
        raise ValueError('Missing end marker')
    # Preserve source word order. Bound the size before handing a page to
    # the normal byte detectors. No extracted assertions or answer keys.
    plain = ' '.join(' '.join(lines).split())
    if not plain or any(not c.isprintable() for c in plain):
        raise ValueError('Invalid reading text')
    return textwrap.wrap(plain, width=170, break_on_hyphens=False)


class Library:
    def __init__(self, root=Path('library')):
        self.books = {}
        self.meta = {}
        catalog = root/'catalog.json'
        if not catalog.exists():
            return
        for key, book in json.loads(catalog.read_text()).items():
            path = root/'books'/book['file']
            if not path.is_file():
                continue
            data = path.read_bytes()
            if sha256(data).hexdigest() != book['sha256']:
                raise ValueError('Book checksum mismatch')
            pages = passages(data.decode('utf-8-sig'),book['start'])
            self.books[key] = pages
            self.meta[key] = dict(title=book['title'], id=book['id'], pages=len(pages))

    def attach(self, world):
        desk = world.setdefault('library',dict(marks={},reads=0,current=None))
        desk['catalog'] = self.meta
        desk.setdefault('seen', {})
        if desk['current'] not in self.meta:
            desk['current'] = None

    def read(self, world, action):
        desk = world['library']
        book = action.removeprefix('open book ') if action.startswith('open book ') else desk['current']
        pages = self.books[book]
        mark = desk['marks'].get(book, 0)
        if action == 'next page':
            mark += 1
        elif action == 'previous page':
            mark -= 1
        elif action.startswith('look up '):
            query = re.compile(r'\b'+re.escape(action.removeprefix('look up '))+r'\b',re.I)
            mark = next((i for i,page in enumerate(pages) if query.search(page)), None)
            if mark is None:
                desk['lookup'] = 'No match'
                return None
        if not 0 <= mark < len(pages):
            raise ValueError('Page unavailable')
        desk['marks'][book] = mark
        seen = desk['seen'].setdefault(book, [])
        if mark not in seen:
            seen.append(mark)
        desk.update(current=book, reads=desk['reads']+1, lookup=None, page=mark+1,
                    excerpt=pages[mark])
        return pages[mark]


def reading_actions(world):
    desk = world.get('library')
    if not desk or not desk['catalog']:
        return []
    options = ['open book '+key for key in desk['catalog'] if key != desk['current']]
    key = desk['current']
    if key:
        options.append('reread')
        if desk['page'] > 1:
            options.append('previous page')
        if desk['page'] < desk['catalog'][key]['pages']:
            options.append('next page')
        if world['hand']:
            options.append('look up '+world['hand'])
    return options
