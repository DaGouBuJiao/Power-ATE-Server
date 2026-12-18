"""One-use, run-owned manual detachment checkpoint; no instrument operations."""
import copy
from datetime import datetime, timezone, timedelta
import threading
import time
import uuid

from src.utils.logger import get_run_id
from .commands import _TestStopped
from .contracts import TaskState


class CheckpointRejected(ValueError):
    def __init__(self, message, code='checkpoint_not_pending'):
        super().__init__(message)
        self.code = code


def _now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def snapshot(engine):
    engine._ensure_lifecycle()
    with engine._task_lock:
        task = engine.task_snapshot()
        session = engine._task
        checkpoint = getattr(session, 'manual_checkpoint', None)
        pending = (copy.deepcopy(checkpoint) if engine._task_active and session
                   and session.test_type == 'energy_efficiency' and session.state == TaskState.RUNNING
                   and checkpoint and checkpoint.get('state') == 'waiting'
                   and not engine._cancel_event.is_set() else None)
        return {'task': task, 'pending': pending}


def confirm(engine, run_id, checkpoint_id):
    engine._ensure_lifecycle()
    with engine._task_lock:
        session = engine._task
        if (not engine._task_active or session is None or session.id != run_id
                or session.test_type != 'energy_efficiency'):
            raise CheckpointRejected('运行已改变或结束，请刷新当前测试', 'stale_run')
        if session.state != TaskState.RUNNING or engine._cancel_event.is_set() or not engine.running:
            raise CheckpointRejected('测试正在停止或已结束，不能确认断线', 'test_stopping')
        checkpoint = session.manual_checkpoint
        if not checkpoint or checkpoint.get('checkpoint_id') != checkpoint_id:
            raise CheckpointRejected('确认检查点已改变，请刷新后重新确认', 'stale_checkpoint')
        if checkpoint.get('state') != 'waiting':
            raise CheckpointRejected('这个断线确认已处理，请勿重复提交', 'checkpoint_already_used')
        if time.monotonic() >= session.checkpoint_deadline:
            checkpoint['state'] = 'expired'
            session.checkpoint_event.set()
            raise CheckpointRejected('断线确认已超时，测试将停止并关闭AC输出', 'checkpoint_expired')
        checkpoint.update(state='confirmed', confirmed_at=_now())
        session.output_detached = True
        session.checkpoint_event.set()
        return copy.deepcopy(checkpoint)


def wait_for_detachment(engine, ac_groups, timeout=1800, km003c_before_disconnect=None):
    engine._ensure_lifecycle()
    with engine._task_lock:
        session = engine._task
        if (not engine._task_active or session is None or session.id != get_run_id()
                or session.test_type != 'energy_efficiency' or session.state != TaskState.RUNNING
                or engine._cancel_event.is_set() or not engine.running):
            raise _TestStopped('空载阶段没有当前运行的所有权')
        if session.manual_checkpoint is not None:
            raise RuntimeError('本次运行已建立过断线确认，不能重复建立')
        session.checkpoint_event = threading.Event()
        session.checkpoint_deadline = time.monotonic() + timeout
        checkpoint = session.manual_checkpoint = {
            'run_id': session.id, 'task_id': session.id, 'test_type': 'energy_efficiency',
            'checkpoint_id': uuid.uuid4().hex, 'kind': 'disconnect_output', 'state': 'waiting',
            'created_at': _now(), 'confirmed_at': None,
            'expires_at': (datetime.now(timezone.utc) + timedelta(seconds=timeout)).isoformat(timespec='seconds'),
            'message': '带载测试已结束、电子负载已关闭并归零。请断开被测电源输出端的所有连接，包括POWER-Z/PD诱骗器、电子负载、输出电压测量线、万用表和示波器探头；只保留AC输入与输入功率计接线，然后确认开始空载测量。',
            'ac_groups': copy.deepcopy(ac_groups),
            'km003c_before_disconnect': copy.deepcopy(km003c_before_disconnect),
        }
        session.phase = 'waiting_output_disconnect'
    engine._emit('energy_efficiency_checkpoint', copy.deepcopy(checkpoint))
    engine._emit('status', checkpoint['message'])
    try:
        while True:
            session.checkpoint_event.wait(.1)
            with engine._task_lock:
                if (engine._task is not session or not engine._task_active
                        or session.state != TaskState.RUNNING or engine._cancel_event.is_set()
                        or not engine.running):
                    raise _TestStopped('等待输出断线确认时测试已停止')
                if checkpoint['state'] == 'confirmed':
                    session.phase = 'no_load_sampling'
                    return {'state': 'operator_confirmed_detached', 'source': 'operator_checkpoint',
                            'checkpoint_kind': 'energy_no_load_detach', 'run_id': session.id,
                            'checkpoint_id': checkpoint['checkpoint_id'],
                            'confirmed_at': checkpoint['confirmed_at']}
                if checkpoint['state'] == 'expired' or time.monotonic() >= session.checkpoint_deadline:
                    checkpoint['state'] = 'expired'
                    raise TimeoutError('等待输出端断线确认超时，停止测试并关闭AC输出')
    finally:
        with engine._task_lock:
            if checkpoint['state'] == 'waiting':
                checkpoint['state'] = 'cancelled'
            final = copy.deepcopy(checkpoint)
        engine._emit('energy_efficiency_checkpoint', final)
