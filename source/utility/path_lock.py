"""Cross-process coordination for short file publication transactions."""

import os
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def publication_lock(path: Path):
    # The lock must survive unlink and replace of the destination. On POSIX a
    # directory descriptor also avoids leaving any lock artifacts beside media.
    if os.name == "posix":
        import fcntl

        fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)
    else:
        import hashlib
        import msvcrt
        import tempfile

        key = os.path.normcase(str(path.resolve()))
        name = "ytripper-" + hashlib.sha256(key.encode()).hexdigest() + ".lock"
        with (Path(tempfile.gettempdir()) / name).open("a+b") as lock:
            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
            yield
