"""Thread-safe record operations with detached snapshots and explicit retries."""
import copy
from contextlib import ExitStack

from src.domain.test_types import TEST_TYPES, BY_ID, normalize_test_type


class RecordRepository:
    def __init__(self, bindings):
        # A binding supplies lists/locks; the legacy state module is one adapter.
        # Tests and future runtimes can supply an independent in-memory adapter.
        self.bindings = bindings

    def _slot(self, kind):
        spec = BY_ID[normalize_test_type(kind)]
        return spec, getattr(self.bindings, spec.records), getattr(self.bindings, spec.lock)

    def snapshot(self, kind):
        _, records, lock = self._slot(kind)
        with lock:
            return copy.deepcopy(records)

    def snapshot_all(self, include_analysis=False):
        return {spec.id: self.snapshot(spec.id) for spec in TEST_TYPES
                if include_analysis or spec.id != 'waveform'}

    def append(self, kind, record, max_records=None):
        spec, records, lock = self._slot(kind)
        point = copy.deepcopy(record)
        with lock:
            if point.get('retry') is True and point.get('n') is not None:
                for index, old in enumerate(records):
                    if old.get('n') == point['n']:
                        records[index] = point
                        break
                else:
                    records.append(point)
            else:
                records.append(point)
            cap = max_records if max_records is not None else spec.max_records
            if len(records) > cap:
                del records[:-cap]

    def clear(self, kind):
        _, records, lock = self._slot(kind)
        with lock:
            previous = copy.deepcopy(records)
            records.clear()
        return previous

    def replace(self, kind, records):
        _, target, lock = self._slot(kind)
        replacement = copy.deepcopy(records)
        with lock:
            target[:] = replacement

    def _ordered_slots(self, kinds):
        selected = {normalize_test_type(kind) for kind in kinds}
        return [(spec.id, *self._slot(spec.id)[1:]) for spec in TEST_TYPES if spec.id in selected]

    def clear_many(self, kinds):
        """Clear selected case slots atomically, after detaching every old row."""
        slots = self._ordered_slots(kinds)
        with ExitStack() as stack:
            for _, _, lock in slots:
                stack.enter_context(lock)
            previous = {kind: copy.deepcopy(records) for kind, records, _ in slots}
            for _, records, _ in slots:
                records.clear()
        return previous

    def replace_many(self, replacements):
        replacement = {normalize_test_type(kind): copy.deepcopy(records)
                       for kind, records in replacements.items()}
        slots = self._ordered_slots(replacement)
        with ExitStack() as stack:
            for _, _, lock in slots:
                stack.enter_context(lock)
            for kind, records, _ in slots:
                records[:] = replacement[kind]

    def counts(self):
        return {kind: len(records) for kind, records in self.snapshot_all().items()}
