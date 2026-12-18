"""Bounded event fanout independent of Flask and any particular transport."""
import queue
import threading


class EventBus:
    CRITICAL = frozenset(('done', 'error', 'test_done', 'test_error'))

    def __init__(self, clients=None, clients_lock=None, overflow_counts=None,
                 overflow_lock=None, stale_threshold=20, secondary=None):
        self.clients = clients if clients is not None else set()
        self.clients_lock = clients_lock or threading.Lock()
        self.overflow_counts = overflow_counts if overflow_counts is not None else {}
        self.overflow_lock = overflow_lock or threading.Lock()
        self.stale_threshold = stale_threshold
        self.secondary = secondary

    def subscribe(self, capacity=200):
        if isinstance(capacity, bool) or not isinstance(capacity, int) or capacity < 1:
            raise ValueError('Event channel capacity must be a positive integer')
        channel = queue.Queue(maxsize=capacity)
        with self.clients_lock:
            self.clients.add(channel)
        return channel

    def unsubscribe(self, channel):
        with self.clients_lock:
            self.clients.discard(channel)
        with self.overflow_lock:
            self.overflow_counts.pop(channel, None)

    def publish(self, event):
        critical = event.get('event') in self.CRITICAL
        with self.clients_lock:
            clients = tuple(self.clients)
        for channel in clients:
            try:
                # Slow observers must never hold up task cleanup or admission.
                channel.put_nowait(event)
                continue
            except queue.Full:
                pass
            if critical:
                while True:
                    try:
                        channel.get_nowait()
                    except queue.Empty:
                        break
            else:
                try:
                    channel.get_nowait()
                except queue.Empty:
                    pass
            try:
                channel.put_nowait(event)
            except queue.Full:
                pass
            if not critical:
                with self.overflow_lock:
                    count = self.overflow_counts.get(channel, 0) + 1
                    self.overflow_counts[channel] = count
                if count == self.stale_threshold:
                    # Guarantee that the resync signal gets a slot as well.
                    try:
                        channel.get_nowait()
                    except queue.Empty:
                        pass
                    try:
                        channel.put_nowait({'event': 'stale', 'data': {'reason': 'queue_overflow'}})
                    except queue.Full:
                        pass
        if self.secondary:
            self.secondary(event)
