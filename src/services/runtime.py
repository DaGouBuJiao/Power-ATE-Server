"""Explicit runtime dependency container and old-state compatibility adapter."""
from src.services.records import RecordRepository
from src.services.tasks import TaskService
from src.services.instruments import InstrumentService
from src.services.reports import ReportService
from src.services.manual_instruments import ManualInstrumentService
from src.services.scope_diagnostics import ScopeDiagnosticsService


class ApplicationServices:
    def __init__(self, state):
        self.state = state
        self.records = RecordRepository(state)
        self.tasks = TaskService(state, self.records)
        self.instruments = InstrumentService(state)
        self.reports = ReportService(self.records)
        self.manual = ManualInstrumentService(state)
        self.scope_diagnostics = ScopeDiagnosticsService(state, self.manual)

    @property
    def engine(self):
        return self.state.engine

    def task_snapshot(self):
        getter = getattr(self.engine, 'task_snapshot', None)
        if getter:
            return getter()
        return {'id': None, 'type': self.state._current_test_type,
                'state': 'running' if self.state.test_running else 'idle',
                'errors': 0, 'start_time': self.state.test_start_time}


def get_services():
    """HTTP requests use the injected runtime; non-HTTP legacy callers use default."""
    from flask import current_app, has_app_context
    if has_app_context() and 'powertest.services' in current_app.extensions:
        return current_app.extensions['powertest.services']
    from src.core import app_state
    return ApplicationServices(app_state)


class StateAdapter:
    """Temporary compatibility boundary, with request-local dependency resolution."""
    def __getattr__(self, name):
        return getattr(get_services().state, name)

    def __setattr__(self, name, value):
        setattr(get_services().state, name, value)


state = StateAdapter()
