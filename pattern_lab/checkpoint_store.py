"""Physical storage for complete opaque snapshots. Never open SQLite here."""
import os
import stat

from .isolation import MAX_REPORT


BLOCK = 4096


def align(metadata):
    # JSON accepts trailing spaces. Keep a changing header from shifting
    # every database block on every save. Include both four-byte lengths.
    stride = 256 * 1024
    length = ((len(metadata) + 8 + stride - 1) // stride) * stride - 8
    return metadata.ljust(min(MAX_REPORT, length))


def staging_file(path, spare):
    """Reuse a retired third copy only when no other name refers to it."""
    path.unlink(missing_ok=True)
    try:
        details = spare.lstat()
    except FileNotFoundError:
        return path.open('x+b')
    if not stat.S_ISREG(details.st_mode) or details.st_nlink != 1:
        # A crash during rotation can leave the spare linked to a recovery
        # snapshot. An operator may also have kept an independent hard link.
        spare.unlink()
        return path.open('x+b')
    spare.replace(path)
    return path.open('r+b')


class SnapshotWriter:
    """Compare opaque blocks against staging, then write changed runs only.

    The input is always the full, length-checked image. No page map,
    previous snapshot or change log is needed to restore a published file.
    """

    def __init__(self, sink):
        self.sink = sink
        self.existing = os.fstat(sink.fileno()).st_size
        self.written = 0

    def write(self, data):
        size = len(data)
        start = self.sink.tell()
        if start >= self.existing or size <= BLOCK:
            self.written += size
            return self.sink.write(data)
        old = os.pread(self.sink.fileno(), size, start)
        if old != data:
            changed = None
            for i in range(0, size, BLOCK):
                if old[i:i+BLOCK] != data[i:i+BLOCK]:
                    if changed is None:
                        changed = i
                elif changed is not None:
                    self.sink.seek(start+changed)
                    self.written += self.sink.write(data[changed:i])
                    changed = None
            if changed is not None:
                self.sink.seek(start+changed)
                self.written += self.sink.write(data[changed:])
        self.sink.seek(start+size)
        return size

    def flush(self):
        self.sink.flush()

    def finish(self):
        self.sink.truncate(self.sink.tell())
        self.flush()
        os.fsync(self.sink.fileno())
