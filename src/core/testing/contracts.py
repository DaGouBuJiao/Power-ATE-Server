"""Task contracts without HTTP, global application state, or instrument I/O."""
from dataclasses import dataclass, field
from enum import Enum
import time
import uuid


class TaskState(str, Enum):
    IDLE = 'idle'
    RUNNING = 'running'
    STOPPING = 'stopping'
    COMPLETED = 'completed'
    FAILED = 'failed'
    CANCELLED = 'cancelled'


@dataclass
class RunSession:
    test_type: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    state: TaskState = TaskState.RUNNING
    start_time: float = field(default_factory=time.time)
    errors: int = 0
    cleanup_errors: int = 0
    reported_errors: int = 0
    cleanup_requested: bool = False
    use_pd: bool = False
    reset_ocp: bool = False
    phase: str = 'setup'
    status_message: str = ''
    preparation: dict = field(default_factory=dict)
    error_details: list = field(default_factory=list)
    cleanup_detail_count: int = 0
    manual_checkpoint: dict | None = None
    checkpoint_event: object = None
    checkpoint_deadline: float = 0.0
    output_detached: bool = False
    detached_ac_off_confirmed: bool = False

    def record_error_detail(self, title, message='', phase=None):
        phase = str(phase or self.phase)[:32]
        self.error_details.append({'phase': phase, 'title': str(title or '')[:200],
                                   'message': str(message or '')[:2000]})
        del self.error_details[:-50]
        if phase == 'cleanup':
            self.cleanup_detail_count += 1

    def snapshot(self):
        details = [dict(detail) for detail in self.error_details]
        unknown_reported = max(0, self.reported_errors - self.errors)
        unknown_cleanup = max(0, self.cleanup_errors - self.cleanup_detail_count)
        for phase, unknown in (('running', unknown_reported), ('cleanup', unknown_cleanup)):
            if unknown:
                details.append({'phase': phase, 'title': '流程报告异常但未提供详情',
                                'message': '%d 个异常未提供具体原因。未提供异常详情，请查看本次运行日志' % unknown})
        snapshot = {'id': self.id, 'type': self.test_type, 'state': self.state.value,
                'errors': max(self.errors, self.reported_errors) + self.cleanup_errors,
                'error_details': details[-50:], 'start_time': self.start_time,
                'status_message': self.status_message}
        if self.preparation:
            snapshot['preparation'] = {key: list(value) if isinstance(value, list) else value
                                       for key, value in self.preparation.items()}
        return snapshot


@dataclass(frozen=True)
class StartResult:
    accepted: bool
    task: dict
    reason: str = ''
    message: str = ''

    def __bool__(self):
        return self.accepted

    def to_dict(self):
        value = {'accepted': self.accepted, 'task': self.task, 'reason': self.reason}
        if self.message:
            value['message'] = self.message
        return value


@dataclass(frozen=True)
class StopResult:
    accepted: bool
    task: dict

    def __bool__(self):
        return self.accepted

    def to_dict(self):
        return {'accepted': self.accepted, 'task': self.task}
