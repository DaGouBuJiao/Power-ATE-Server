"""Per-device connection ownership, separate from health-check scheduling."""
import threading
from dataclasses import dataclass, field


@dataclass
class DeviceSession:
    operation_lock: object = field(default_factory=threading.RLock)
    generation: int = 0

    def invalidate(self):
        self.generation += 1

    def current(self, generation):
        return self.generation == generation
