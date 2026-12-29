"""Bounded SQLite image transfer inside the resident's fileless sandbox.

Small saves retain the original SQLite format. The same bytes are streamed
in pages for large images so a multi-gigabyte image never has to fit in one
SQLite allocation. No database path or SQL is taken from a transfer.
"""
from contextlib import closing
import sqlite3

from .isolation import MAX_MEMORY, read_length, send, send_length

SMALL_IMAGE = 512 * 1024**2
MAGIC = b'SQLite format 3\0'


def exact(source, n):
    data = source.read(n)
    if len(data) != n:
        raise EOFError('Truncated SQLite image')
    return data


def send_database(db, sink):
    size = db.execute('PRAGMA page_size').fetchone()[0]
    count = db.execute('PRAGMA page_count').fetchone()[0]
    length = count * size
    if not 0 < length <= MAX_MEMORY:
        raise ValueError('Invalid SQLite image size')
    if length <= SMALL_IMAGE:
        send(sink, db.serialize())
        return
    send_length(sink, length)
    sent = 0
    chunk = bytearray()
    for number, page in db.execute('SELECT pgno,data FROM sqlite_dbpage ORDER BY pgno'):
        if number != sent+1 or len(page) != size:
            raise ValueError('Non-contiguous SQLite backup')
        sent += 1
        chunk.extend(page)
        if len(chunk) >= 1024**2:
            sink.write(chunk)
            chunk.clear()
    if sent != count:
        raise ValueError('Incomplete SQLite backup')
    sink.write(chunk)
    sink.flush()


def _load_pages(scratch, source, header, size, count):
    # SQLite 3.46 supports UPDATE of existing pages. Allocate an expendable,
    # isolated image first. Never overwrite pages of a live learner.
    scratch.executescript(f"""PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY;
        PRAGMA page_size={size}; PRAGMA journal_mode=OFF; CREATE TABLE pad(x);""")
    # Each overflow page stores page_size minus its four-byte next link.
    # Leave a small margin for B-tree splits. Use a separate empty leaf for
    # the final allocation so it cannot split or create free-list pages.
    scratch.execute('CREATE TABLE tail(x)')
    reserved = 1 + 0x40000000 // size
    while (pages := scratch.execute('PRAGMA page_count').fetchone()[0]) < count:
        remaining = count - pages
        if remaining <= 32:
            if pages < reserved <= count:
                remaining -= 1
            scratch.execute('INSERT INTO tail VALUES(zeroblob(?))', (remaining*(size-4),))
            break
        n = min(8*1024**2//size, remaining-16)
        scratch.execute('INSERT INTO pad VALUES(zeroblob(?))', (n*(size-4),))
    if scratch.execute('PRAGMA page_count').fetchone()[0] != count:
        raise ValueError('Could not allocate exact restore page count')
    scratch.commit()
    first = header + exact(source, size-len(header))

    def pages_in_order():
        # The SQLite lock-byte page is reserved in every file format.
        for pgno in range(2, count+1):
            page = exact(source, size)
            if pgno != reserved:
                yield pgno, page
        yield 1, first

    with scratch:
        scratch.executemany('UPDATE sqlite_dbpage SET data=?2 WHERE pgno=?1', pages_in_order())


def load_database(db, source):
    length = read_length(source, MAX_MEMORY)
    if length < 100:
        raise ValueError('Missing SQLite image')
    header = exact(source, 100)
    size = int.from_bytes(header[16:18], 'big')
    if size == 1:
        size = 65536
    if (not header.startswith(MAGIC) or size < 512 or size & (size-1)
            or length % size or length // size != int.from_bytes(header[28:32], 'big')):
        raise ValueError('Invalid SQLite header')
    db.executescript(f'PRAGMA page_size={size}; PRAGMA trusted_schema=OFF; PRAGMA temp_store=MEMORY;')
    with closing(sqlite3.connect(':memory:')) as scratch:
        if length <= SMALL_IMAGE:
            scratch.deserialize(header + exact(source, length-100))
        else:
            _load_pages(scratch, source, header, size, length//size)
        # Use SQLite's ordinary paged in-memory database for ongoing growth.
        # A resizable deserialize buffer has a separate single-allocation limit.
        # Page one now describes the source schema. Querying the scratch
        # connection with its old schema cache can report false corruption.
        # Inspect the fresh destination only after the physical copy.
        scratch.backup(db)
    if db.execute('PRAGMA page_count').fetchone()[0] != length//size:
        raise ValueError('Incorrect page count after restore')
    if length > SMALL_IMAGE and db.execute('PRAGMA quick_check').fetchone() != ('ok',):
        raise ValueError('SQLite integrity check failed')
