"""Process-owned instance leases; importing this module performs no file I/O.

The persistent lock file must never be unlinked while contenders may use it.
The PID file is display metadata, not the authority for instrument ownership.
"""
import errno
import os
import threading


class InstanceAlreadyRunning(RuntimeError):
    pass


_leases = {}
_registry_lock = threading.RLock()


def _key(path):
    return os.path.normcase(os.path.abspath(os.fspath(path)))


def _lock(descriptor):
    if os.name == 'nt':
        import msvcrt
        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _unlock(descriptor):
    if os.name == 'nt':
        import msvcrt
        os.lseek(descriptor, 0, os.SEEK_SET)
        msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
    else:
        import fcntl
        fcntl.flock(descriptor, fcntl.LOCK_UN)


class InstanceLease:
    def __init__(self, path, descriptor):
        self.path = path
        self.owner_pid = os.getpid()
        self._descriptor = descriptor

    def release(self):
        """Release only this process's lease, never an inherited parent's lock."""
        with _registry_lock:
            if self.owner_pid != os.getpid() or self._descriptor is None:
                return False
            descriptor, self._descriptor = self._descriptor, None
            try:
                _unlock(descriptor)
            finally:
                os.close(descriptor)
                if _leases.get(self.path) is self:
                    del _leases[self.path]
            return True


def acquire_instance(path):
    """Acquire a nonblocking OS lock and keep its descriptor alive until release."""
    path = _key(path)
    with _registry_lock:
        if path in _leases:
            raise InstanceAlreadyRunning('PowerTest instance lease is already held')
        descriptor = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, 'O_CLOEXEC', 0), 0o600)
        try:
            os.set_inheritable(descriptor, False)
            if os.name == 'nt' and os.fstat(descriptor).st_size == 0:
                # Windows locks a byte range. Keep a permanent first byte.
                os.write(descriptor, b'\0')
            try:
                _lock(descriptor)
            except OSError as exc:
                if exc.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise InstanceAlreadyRunning('Another PowerTest process holds the instance lease') from exc
                raise
            lease = InstanceLease(path, descriptor)
            _leases[path] = lease
            return lease
        except BaseException:
            os.close(descriptor)
            raise


def release_instance(path):
    """Explicit stop releases the lease after application workers have stopped."""
    with _registry_lock:
        lease = _leases.get(_key(path))
        return lease.release() if lease is not None else False


def _after_fork_child():
    # Closing an inherited descriptor without LOCK_UN preserves the parent's
    # flock. The child must neither retain nor explicitly unlock that lease.
    global _leases, _registry_lock
    for lease in _leases.values():
        if lease._descriptor is not None:
            os.close(lease._descriptor)
            lease._descriptor = None
    _leases = {}
    _registry_lock = threading.RLock()


if hasattr(os, 'register_at_fork'):
    os.register_at_fork(after_in_child=_after_fork_child)
