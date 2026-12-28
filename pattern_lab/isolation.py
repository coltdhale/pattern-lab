"""One framed binary channel. Worker restrictions are mandatory on Linux."""
import ctypes
import json
import struct


# Per resident. Large SQLite images travel in pages, separate from metadata.
MAX_MEMORY = 5 * 1024**3
MAX_REPORT = 2 * 1024**2
MAX_GRAPH = 8 * 1024**2
MAX_CHECKPOINT = MAX_REPORT + MAX_MEMORY + 16
MAX_JOURNAL = 512 * 1024**2


def send_length(file, length):
    # Preserve old checkpoints byte-for-byte below the reserved marker.
    if length < 0xffffffff:
        file.write(struct.pack('!I', length))
    else:
        file.write(struct.pack('!IQ', 0xffffffff, length))


def read_length(file, limit):
    prefix = file.read(4)
    if len(prefix) != 4:
        raise EOFError('Worker connection closed')
    length, = struct.unpack('!I', prefix)
    if length == 0xffffffff:
        prefix = file.read(8)
        if len(prefix) != 8:
            raise EOFError('Missing extended frame size')
        length, = struct.unpack('!Q', prefix)
        if length < 0xffffffff:
            raise ValueError('Noncanonical frame size')
    if length > limit:
        raise ValueError('Oversize message')
    return length


def receive(file, limit):
    length = read_length(file, limit)
    body = file.read(length)
    if len(body) != length:
        raise EOFError('Truncated message')
    return body


def send(file, body):
    send_length(file, len(body))
    file.write(body)
    file.flush()


def encoded(message):
    return json.dumps(message, separators=(',', ':'), allow_nan=False).encode()


def confine():
    """Install an additional, default-kill syscall filter after Python starts.

    The only external descriptors inherited are the two supervisor pipes
    and /dev/null. The event loop has already built its internal wakeup pair.
    No new files, sockets, executables, processes or signals to peers.
    """
    lib = ctypes.CDLL('libseccomp.so.2')
    ptr, uint, integer = ctypes.c_void_p, ctypes.c_uint, ctypes.c_int
    lib.seccomp_init.argtypes = [uint]
    lib.seccomp_init.restype = ptr
    lib.seccomp_rule_add.argtypes = [ptr, uint, integer, uint]
    lib.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    lib.seccomp_load.argtypes = [ptr]
    lib.seccomp_release.argtypes = [ptr]
    policy = lib.seccomp_init(0x80000000)  # SCMP_ACT_KILL_PROCESS
    if not policy:
        raise RuntimeError('Could not create syscall filter')
    try:
        for name in b'''read write close fstat brk mmap mremap munmap madvise
                clock_gettime gettimeofday getrandom getpid gettid futex
                epoll_wait epoll_pwait epoll_ctl rt_sigaction rt_sigreturn
                rt_sigprocmask sigaltstack exit exit_group'''.split():
            number = lib.seccomp_syscall_resolve_name(name)
            if number < 0 or lib.seccomp_rule_add(policy, 0x7fff0000, number, 0):
                raise RuntimeError('Could not restrict worker')
        if lib.seccomp_load(policy):
            raise RuntimeError('Could not load syscall filter')
    finally:
        lib.seccomp_release(policy)
