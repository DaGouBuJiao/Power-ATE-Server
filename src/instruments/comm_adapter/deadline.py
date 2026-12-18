"""One monotonic budget shared by all fragments of a transport operation."""
import time
import math


class Deadline:
    def __init__(self, timeout, clock=None):
        if not math.isfinite(float(timeout)):
            raise ValueError('Timeout must be finite')
        self._clock = clock or time.monotonic
        self._end = self._clock() + max(0.0, float(timeout))

    @property
    def remaining(self):
        return max(0.0, self._end - self._clock())

    @property
    def expired(self):
        return self.remaining <= 0

    def milliseconds(self):
        """Native USB timeouts use milliseconds; zero means infinite, not expired."""
        remaining = self.remaining
        if remaining <= 0:
            raise TimeoutError('Operation deadline expired')
        return max(1, int(remaining * 1000))
