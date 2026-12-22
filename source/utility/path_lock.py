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


@contextmanager
def package_lock(queue: Path, name: str):
    """Hold ownership across pending/processing renames and release on process exit."""
    import hashlib

    # A bounded number of lock files avoids a growing directory of old claims.
    locks = queue / ".claims"
    locks.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(name.encode()).hexdigest()[:3]
    with (locks / key).open("a+b") as lock:
        if os.name == "posix":
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX)
        else:
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        yield
