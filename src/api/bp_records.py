# -*- coding: utf-8 -*-
"""
记录管理 Blueprint
包含: 手动记录/删除/编辑/复制, 分页/搜索, 清空, 统计摘要, 快照/恢复, 自动备份。
所有共享状态通过 app_state 模块引用, 可重绑定全局必须用 st.<name> 访问。
"""
import os, json, math
import copy
import hashlib
import re
from contextlib import contextmanager, ExitStack, nullcontext
from functools import wraps
from flask import Blueprint, request, jsonify

from src.services.runtime import get_services, state as st
from src.domain.test_types import TEST_TYPES, BY_ID, normalize_test_type
from src.utils.backup_time import backup_for_display
from src.utils.record_time import record_time_fields
from src.utils.logger import log as _log

bp = Blueprint('records', __name__)


class _MutationRejected(Exception):
    def __init__(self, message, status=400, code='invalid_record_operation'):
        super().__init__(message)
        self.status = status
        self.code = code


def _guarded_mutation(function):
    @wraps(function)
    def wrapped(*args, **kwargs):
        try:
            return function(*args, **kwargs)
        except _MutationRejected as error:
            return jsonify({'ok': False, 'error': str(error), 'code': error.code}), error.status
    return wrapped


def _operation_data():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise _MutationRejected('记录操作参数必须是对象')
    return data


def _record_index(value):
    # Preserve old integer-string callers, without truncating fractions or bools.
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and re.fullmatch(r'[+-]?\d+', value.strip()):
        try:
            return int(value)
        except ValueError:
            pass
    raise _MutationRejected('无效的索引：必须为整数')


def _revision(records):
    """Hash the complete raw snapshot, including nested metadata and row order.

    Existing legacy values are not rewritten. JSON's legacy NaN representation
    remains hashable; new numeric edits are strictly finite.
    """
    canonical = json.dumps(records, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def _snapshot_locked():
    records = copy.deepcopy(st.test_records)
    return {'records': records, 'revision': _revision(records)}


class _RecordMutation:
    def __init__(self, records):
        self.records = records
        self.response = None

    def commit(self, records, **extra):
        self.response = _commit_records(records, **extra)
        return self.response


def _record_log(message):
    # A diagnostic sink cannot turn an already committed non-idempotent write
    # into an HTTP failure that encourages the client to submit it again.
    try:
        _log(message)
    except Exception:
        pass


def _record_access(action, detail=''):
    try:
        st._log_access(action, detail)
    except Exception as error:
        _record_log('records: 记录已提交，访问日志失败: %s' % type(error).__name__)


def _save_mutation_backup(response):
    """Report persistence separately: an already committed write cannot retry."""
    saved = False
    reason = '当前服务未配置自动备份保存能力'
    try:
        backup = getattr(st, '_auto_backup_records', None)
        if callable(backup):
            # The real helper uses this reentrant lock. Keep its result/reason
            # pair together even if another independent backup caller runs.
            lock = getattr(st, '_records_backup_lock', None)
            with lock if lock is not None else nullcontext():
                saved = backup(allow_empty=True) is True
                detail = getattr(st, '_records_backup_error', None)
                reason = detail if isinstance(detail, str) and detail else '自动备份写入失败'
    except Exception as error:
        reason = '自动备份执行异常（%s）' % type(error).__name__
    response['backup_saved'] = saved
    if not saved:
        response['warning'] = ('记录已修改，但%s；本次修改尚未写入备份，'
                               '服务重启后可能丢失。请勿重复提交本次操作。') % reason
        _record_log('records: %s' % response['warning'])


@contextmanager
def _record_admission():
    """Own task admission through the entire mutation, including persistence."""
    engine = get_services().engine
    ensure = getattr(engine, '_ensure_lifecycle', None)
    if callable(ensure):
        ensure()
    lock = getattr(engine, '_task_lock', None)
    snapshot = getattr(engine, 'task_snapshot', None)
    if lock is None or not callable(snapshot):
        raise _MutationRejected('无法确认测试状态，禁止修改记录', 409, 'task_state_unavailable')
    with lock:
        task = snapshot()
        if not isinstance(task, dict) or task.get('state') not in ('idle', 'completed', 'failed', 'cancelled'):
            raise _MutationRejected('测试运行或收尾中，禁止修改记录', 409, 'test_running')
        if getattr(engine, '_task_active', False):
            raise _MutationRejected('测试运行或收尾中，禁止修改记录', 409, 'test_running')
        yield


def _check_revision_locked(data):
    if 'expected_revision' in data:
        expected = data['expected_revision']
        if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected):
            raise _MutationRejected('expected_revision 必须为快照版本 SHA256')
        if expected != _revision(st.test_records):
            raise _MutationRejected('记录已变化，请刷新后重试', 409, 'stale_revision')


@contextmanager
def _record_transaction(data):
    """Follow start_test's admission -> record lock order for atomic commits."""
    with _record_admission():
        with st._records_lock:
            _check_revision_locked(data)
            mutation = _RecordMutation(st.test_records)
            yield mutation
        # The backup helper reacquires each record lock. Keep admission owned
        # until saving completes so a newly started test cannot clear this list.
        if mutation.response is not None:
            _save_mutation_backup(mutation.response)


@contextmanager
def _all_record_locks():
    # Canonical domain order is deterministic. Validate every slot before
    # acquiring or changing anything; an incomplete runtime fails closed.
    try:
        locks = [(spec, getattr(st, spec.lock)) for spec in TEST_TYPES]
        for spec, _ in locks:
            getattr(st, spec.records)
    except AttributeError:
        raise _MutationRejected('无法确认全部记录状态，禁止恢复备份', 409, 'record_state_unavailable') from None
    with ExitStack() as stack:
        for _, lock in locks:
            stack.enter_context(lock)
        yield


def _commit_records(records, **extra):
    # Prepare the detached response/hash before replacing the binding; even a
    # serialization failure must not leave a partially edited or numbered list.
    snapshot = copy.deepcopy(records)
    response = {'ok': True, 'records': snapshot, 'revision': _revision(snapshot), **extra}
    st.test_records = records
    return response


def _mutation_response(response):
    # Observers retrieve their own full snapshot; no 10,000-row SSE message and
    # no task metadata is appended to persisted measurement records.
    try:
        st._broadcast({'event': 'records_sync', 'data': {
            'test_type': 'efficiency', 'revision': response['revision'],
        }})
    except Exception as error:
        _record_log('records: 记录已提交，同步通知失败: %s' % type(error).__name__)
    return jsonify(response)


def _read_backups():
    """读取备份文件列表 (含旧格式兼容)"""
    if not os.path.exists(st._records_backup_path):
        return []
    try:
        with open(st._records_backup_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, list):
                return data
            if isinstance(data, dict):
                return [{
                    'test_type': 'efficiency',
                    'timestamp': data.get('timestamp', ''),
                    'data': {'efficiency': data.get('records', [])},
                }]
    except Exception:
        pass
    return []


@bp.route('/api/records/page', methods=['GET'])
def api_records_page():
    """分页获取记录(用于大数据集的高效加载)"""
    try:
        page = int(request.args.get('page', 1))
        size = int(request.args.get('size', 50))
    except (ValueError, TypeError):
        return jsonify({'ok': False, 'error': '无效的分页参数'}), 400
    if page < 1:
        page = 1
    if size < 1:
        size = 50
    if size > 500:
        size = 500
    with st._records_lock:
        total = len(st.test_records)
        start = (page - 1) * size
        end = min(start + size, total)
        if start >= total:
            return jsonify({'ok': True, 'records': [], 'total': total, 'page': page,
                            'pages': (total + size - 1) // size if total > 0 else 0})
        page_records = list(st.test_records[start:end])
    return jsonify({
        'ok': True,
        'records': page_records,
        'total': total,
        'page': page,
        'pages': (total + size - 1) // size if total > 0 else 0,
    })


@bp.route('/api/record', methods=['POST'])
def api_record():
    """手动记录: 从共享数据读取当前测量值"""
    meas = st.engine.get_latest_meas()
    if meas is None:
        return jsonify({'ok': False, 'error': '无测量数据(仪器未连接或后台测量未运行)'}), 400
    # M4: 在同一锁内完成 rec_num 计算与 append, 避免两次持锁之间其他线程插入导致编号重复/跳号
    with st._records_lock:
        rec_num = len(st.test_records) + 1
        record = {
            'n': rec_num,
            **meas,
            **record_time_fields(),
        }
        st.test_records.append(record)
    st._broadcast({'event': 'record', 'data': record})
    return jsonify({'ok': True, 'record': record})


@bp.route('/api/record/delete', methods=['POST'])
@_guarded_mutation
def api_record_delete():
    """按索引删除指定记录(支持单条和批量删除)"""
    data = _operation_data()
    batch = 'indices' in data
    if batch:
        indices = data['indices']
        if not isinstance(indices, list):
            raise _MutationRejected('indices 必须是数组')
        indices = [_record_index(value) for value in indices]
        if not indices or len(indices) != len(set(indices)):
            raise _MutationRejected('索引列表不得为空或重复')
    else:
        if data.get('index') is None:
            raise _MutationRejected('缺少索引参数')
        indices = [_record_index(data['index'])]
    with _record_transaction(data) as mutation:
        records = mutation.records
        if any(index < 0 or index >= len(records) for index in indices):
            raise _MutationRejected('索引越界')
        updated = copy.deepcopy(records)
        for index in sorted(indices, reverse=True):
            updated.pop(index)
        for i, rec in enumerate(updated):
            rec['n'] = i + 1
        response = mutation.commit(updated, deleted=len(indices))
    return _mutation_response(response)


@bp.route('/api/clear', methods=['POST'])
@_guarded_mutation
def api_clear():
    # 直接替换列表引用, 让 app_state.test_records 指向新空表,
    # 保证 main.py 中通过 st.test_records 访问的代码看到清空结果
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        raise _MutationRejected('记录操作参数必须是对象')
    with _record_transaction(data) as mutation:
        response = mutation.commit([], deleted=len(mutation.records))
    _record_access('CLEAR_RECORDS')
    return _mutation_response(response)


@bp.route('/api/test/summary', methods=['GET'])
def api_test_summary():
    """返回当前测试数据的统计摘要"""
    with st._records_lock:
        records_snapshot = list(st.test_records)
    from src.domain.efficiency_results import efficiency_summary
    return jsonify(efficiency_summary(records_snapshot))


@bp.route('/api/snapshot', methods=['GET'])
def api_snapshot():
    """导出当前所有记录的JSON快照(用于备份/迁移)"""
    with st._records_lock:
        snapshot = _snapshot_locked()
    return jsonify({
        'ok': True,
        'count': len(snapshot['records']),
        **snapshot,
        **record_time_fields(full=True),
    })


# 允许恢复的记录字段白名单
_ALLOWED_RECORD_FIELDS = {
    'eff', 'vin', 'vout', 'iout', 'pin', 'pout', 'pf', 'thd',
    'timestamp', 'test_type', 'vf', 'current', 'load',
    'ac_v', 'ac_i', 'ac_p', 'ac_pf', 'ac_freq', 'ac_f',
    'dc_v', 'dc_i', 'dc_p',
    'temp', 'frequency', 'duty',
    'status', 'note', 'label', 'id', 'n',
    'raw', 'meas', 'config', 'points',
    'pd_v', 'cur',
    'measurement_method', 'measurement_status', 'measurement_duration_s',
    'samples', 'integration_s', 'integration_windows', 'pin_integration_windows',
    'converged', 'quality_reason', 'quality', 'eff_std_pct', 'pin_std_w', 'pout_std_w',
    'attempts', 'attempt_errors', 'retry', 'error', 'error_reason',
    'optional_measurement_errors', '_copy',
}


def _prepare_imported_efficiency_records(records):
    if not isinstance(records, list):
        raise _MutationRejected('无效的记录数据')
    valid = []
    for rec in records:
        if not isinstance(rec, dict) or 'eff' not in rec:
            continue
        cleaned = copy.deepcopy({k: v for k, v in rec.items() if k in _ALLOWED_RECORD_FIELDS})
        cleaned['n'] = len(valid) + 1
        for field in ('ac_v', 'ac_f', 'cur', 'pin', 'vout', 'iout', 'pout', 'eff', 'thd', 'pf', 'pd_v'):
            value = cleaned.get(field)
            if value is None:
                continue
            if isinstance(value, bool):
                raise _MutationRejected('恢复字段 %s 不能为布尔值' % field)
            try:
                number = float(value)
                if not math.isfinite(number):
                    raise ValueError
            except (ValueError, TypeError, OverflowError):
                raise _MutationRejected('恢复字段 %s 必须是有限数值' % field) from None
            else:
                cleaned[field] = number
        try:
            json.dumps(cleaned, allow_nan=False)
        except (ValueError, TypeError, OverflowError):
            raise _MutationRejected('恢复记录包含无效的数值或元数据') from None
        valid.append(cleaned)
    if records and not valid:
        raise _MutationRejected('未找到有效记录')
    return valid


@bp.route('/api/restore', methods=['POST'])
@_guarded_mutation
def api_restore():
    """从JSON快照恢复记录"""
    data = _operation_data()
    records = data.get('records', [])
    if not isinstance(records, list):
        return jsonify({'ok': False, 'error': '无效的记录数据'}), 400
    if len(records) > 100000:
        return jsonify({'ok': False, 'error': '记录数量超过上限 (100000)'}), 400
    valid = _prepare_imported_efficiency_records(records)
    with _record_transaction(data) as mutation:
        response = mutation.commit(valid, count=len(valid))
    return _mutation_response(response)


@bp.route('/api/record/edit', methods=['POST'])
@_guarded_mutation
def api_record_edit():
    """编辑指定记录的某个字段"""
    data = _operation_data()
    idx = data.get('index')
    field = data.get('field', '')
    value = data.get('value')
    if idx is None:
        return jsonify({'ok': False, 'error': '缺少索引参数'}), 400
    if not field:
        return jsonify({'ok': False, 'error': '缺少字段名'}), 400
    editable = ['ac_v', 'ac_f', 'cur', 'pin', 'vout', 'iout', 'pout', 'eff', 'thd', 'pf']
    if field not in editable:
        return jsonify({'ok': False, 'error': '不允许编辑的字段: %s' % field}), 400
    idx = _record_index(idx)
    if isinstance(value, bool):
        raise _MutationRejected('编辑值必须是有限数值，不能为布尔值')
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        return jsonify({'ok': False, 'error': '无效的参数类型'}), 400
    if not math.isfinite(value):
        raise _MutationRejected('编辑值必须是有限数值')
    # ac_v/ac_f 上限与 src/utils/validator.py 对齐(validate_ac_voltage 0~300 /
    # validate_ac_frequency 45~65), 修改需两处同步——记录编辑是手改数据入口, 口径必须与参数校验一致
    range_limits = {
        'ac_v': (0, 300), 'ac_f': (45, 65), 'cur': (0, 100),
        'pin': (0, 10000), 'vout': (0, 1000), 'iout': (0, 100),
        'pout': (0, 10000), 'eff': (0, 100), 'thd': (0, 100),
        'pf': (0, 1.5),
    }
    if field in range_limits:
        lo, hi = range_limits[field]
        if value < lo or value > hi:
            return jsonify({'ok': False, 'error': '%s 值 %.3f 超出合理范围 (%.1f ~ %.1f)' % (field, value, lo, hi)}), 400
    # 修复166续47 (#106): 跨字段联动重算 — 口径与 test_engine.py:990-994 同款
    # (pout=vout*iout; eff=pout/pin*100, pin<=0 或 eff>100 记 0)。手改一个字段
    # 留下矛盾快照(如改 vout 后 eff 仍是旧 pout 算的)会污染能效判定/报告。
    # recalc:false 可关闭联动(仅回填本字段)。
    try:
        recalc = data.get('recalc', True) is not False and data.get('recalc') != 'false'
    except Exception:
        recalc = True
    with _record_transaction(data) as mutation:
        records = mutation.records
        if idx < 0 or idx >= len(records):
            return jsonify({'ok': False, 'error': '索引越界'}), 400
        updated = copy.deepcopy(records)
        rec = updated[idx]
        old_eff = rec.get('eff')
        rec[field] = value
        applied = {}
        if recalc and field in ('vout', 'iout', 'pin', 'pout'):
            def finite_record_value(key):
                number = rec.get(key)
                if number is None:
                    return None
                if isinstance(number, bool) or not isinstance(number, (int, float)) or not math.isfinite(number):
                    raise _MutationRejected('存量 %s 不是有限数值，无法联动重算' % key)
                return number

            pout = None
            if field in ('vout', 'iout'):
                vout, iout = finite_record_value('vout'), finite_record_value('iout')
                if vout is not None and iout is not None:
                    pout = vout * iout
                    if not math.isfinite(pout):
                        raise _MutationRejected('联动输出功率不是有限数值')
                    rec['pout'] = pout
                    applied['pout'] = pout
            elif field == 'pout':
                pout = value            # 用户手改 pout: 保留该意图, 不反推 vout*iout
                applied['pout'] = pout  # 报告功率链最终值(=编辑值), 方便调用方刷新
            else:                       # pin: 功率链未变, 用存量 pout 仅更新 eff
                pout = finite_record_value('pout')
            pin = finite_record_value('pin')
            if pout is not None and pin is not None and pin > 0:
                eff = pout / pin * 100
                if not math.isfinite(eff):
                    raise _MutationRejected('联动效率不是有限数值')
                if eff > 100:
                    eff = 0             # 引擎同款异常上限保护
                rec['eff'] = eff
                applied['eff'] = eff
        response = mutation.commit(updated, recalc=applied)
    if applied.get('eff') is not None and isinstance(old_eff, (int, float)) and old_eff > 0:
        dev = abs(applied['eff'] - old_eff) / old_eff * 100
        if dev > 2:
            _record_log("records: 联动重算后 eff 偏差 %.1f%% (idx=%d %.2f→%.2f, 编辑字段=%s) — 存量快照与功率链不一致"
                 % (dev, idx, old_eff, applied['eff'], field))
    _record_access('EDIT_RECORD', 'idx=%d field=%s recalc=%s' % (idx, field, applied or 'none'))
    return _mutation_response(response)


@bp.route('/api/record/duplicate', methods=['POST'])
@_guarded_mutation
def api_record_duplicate():
    """复制指定记录并插入到其后"""
    data = _operation_data()
    idx = data.get('index')
    if idx is None:
        return jsonify({'ok': False, 'error': '缺少索引参数'}), 400
    idx = _record_index(idx)
    with _record_transaction(data) as mutation:
        records = mutation.records
        if idx < 0 or idx >= len(records):
            return jsonify({'ok': False, 'error': '索引越界'}), 400
        if len(records) >= 10000:
            raise _MutationRejected('记录数量超过上限 (10000)')
        updated = copy.deepcopy(records)
        original = copy.deepcopy(records[idx])
        original['_copy'] = True
        original.update(record_time_fields())
        updated.insert(idx + 1, original)
        for i, rec in enumerate(updated):
            rec['n'] = i + 1
        response = mutation.commit(updated, new_index=idx + 1)
    _record_access('DUPLICATE_RECORD', 'idx=%d' % idx)
    return _mutation_response(response)


@bp.route('/api/backup/status', methods=['GET'])
def api_backup_status():
    """返回最近10次备份列表 (类型+时间), 含向后兼容字段 (修复166续46 #100)"""
    backups = _read_backups()
    entries = [{
        'index': i,
        'test_type': b.get('test_type', ''),
        'timestamp': b.get('timestamp', ''),
    } for i, b in enumerate(backups)]
    resp = {'ok': True, 'backups': entries, 'total': len(entries)}
    # 向后兼容: 旧前端读取 exists / size / last_modified
    if entries:
        resp['exists'] = True
        resp['last_modified'] = entries[0]['timestamp']
        try:
            resp['size'] = os.path.getsize(st._records_backup_path)
        except Exception:
            resp['size'] = 0
    else:
        resp['exists'] = False
        resp['size'] = 0
        resp['last_modified'] = ''
    return jsonify(resp)


@bp.route('/api/backup/restore', methods=['POST'])
@_guarded_mutation
def api_backup_restore():
    """从自动备份恢复记录 (按索引恢复指定备份, 含所有测试类型)"""
    data = _operation_data()
    index = data.get('index')
    if index is None:
        return jsonify({'ok': False, 'error': '缺少索引参数'}), 400
    index = _record_index(index)
    with _record_admission():
        backup_lock = getattr(st, '_records_backup_lock', None)
        if backup_lock is None:
            raise _MutationRejected('无法确认备份保存状态，禁止恢复备份', 409, 'record_state_unavailable')
        with backup_lock:
            if not os.path.exists(st._records_backup_path):
                return jsonify({'ok': False, 'error': '备份文件不存在'}), 404
            backups = _read_backups()
            if not backups:
                raise _MutationRejected('备份文件格式无效')
            if index < 0 or index >= len(backups):
                raise _MutationRejected('索引越界')
            entry = backups[index]
            if not isinstance(entry, dict) or not isinstance(entry.get('data'), dict):
                raise _MutationRejected('备份记录格式无效')
            backup_data = entry['data']
            prepared = {}
            for spec in TEST_TYPES:
                records = backup_data.get(spec.id, [])
                if not isinstance(records, list):
                    raise _MutationRejected('备份 %s 记录必须是数组' % spec.id)
                # This is a trusted server snapshot, not a user import. Preserve
                # legacy values, numbering, metadata and order exactly.
                prepared[spec.id] = copy.deepcopy(records)
            counts = {kind: len(records) for kind, records in prepared.items()}
            with _all_record_locks():
                _check_revision_locked(data)
                # Build the response before touching any binding. Every type is
                # replaced while all 13 locks remain owned, including waveform.
                records = copy.deepcopy(prepared['efficiency'])
                response = {'ok': True, 'counts': counts, 'records': records,
                            'revision': _revision(records)}
                for spec in TEST_TYPES:
                    setattr(st, spec.records, prepared[spec.id])
        # Restoring an existing durable snapshot must not append a new backup or
        # change the existing index/file bytes used by production recovery.
    _record_access('RESTORE_BACKUP', 'index=%d counts=%s' % (index, counts))
    return _mutation_response(response)


# ============================================================
# 按类型备份列表/查看 (修复158: 每类型独立备份近200次, 可回放)
# 前端各测试页可用: GET /api/backups/list?type=xxx (xxx 为归档名,
# efficiency/ripple/dynamic/ocp/cpscan/short/vds_primary/vds_secondary/
# zvs/cs/aging/freecombo); GET /api/backups/view?type=xxx&file=yyy.json
# ============================================================
_BACKUP_TYPE_ALIAS = {
    'efficiency': 'efficiency', 'ripple': 'ripple', 'dynamic': 'dynamic',
    'energy_efficiency': 'energy_efficiency',
    'ocp': 'ocp', 'cpscan': 'cpscan', 'short': 'short',
    'short_power': 'short_power', 'brown': 'brown', 'harmonics': 'harmonics',
    'vds_primary': 'vds_primary', 'vds_secondary': 'vds_secondary',
    'zvs': 'zvs', 'cs': 'cs', 'aging': 'aging', 'freecombo': 'freecombo',
}


@bp.route('/api/backups/list', methods=['GET'])
def api_backups_list():
    """列出某类型的历史备份 (旧->新, 最多200条)"""
    t = request.args.get('type', '')
    if t not in _BACKUP_TYPE_ALIAS:
        return jsonify({'ok': False, 'error': '无效的备份类型: %s' % t}), 400
    entries = [backup_for_display(entry) for entry in st._archive_list(_BACKUP_TYPE_ALIAS[t])]
    # 倒序: 最新在前
    entries.reverse()
    return jsonify({'ok': True, 'type': t, 'backups': entries, 'total': len(entries)})


@bp.route('/api/backups/view', methods=['GET'])
def api_backups_view():
    """读取某类型单份历史备份 (记录+参数); 测试运行中禁止查看"""
    t = request.args.get('type', '')
    fname = request.args.get('file', '')
    if t not in _BACKUP_TYPE_ALIAS:
        return jsonify({'ok': False, 'error': '无效的备份类型: %s' % t}), 400
    with st._test_lock:
        if st.test_running:
            return jsonify({'ok': False, 'error': '测试进行中, 禁止查看历史备份'}), 409
    data = st._archive_read(_BACKUP_TYPE_ALIAS[t], fname)
    if data is None:
        return jsonify({'ok': False, 'error': '备份不存在'}), 404
    if t == 'energy_efficiency':
        from src.services.energy_efficiency import assess_saved_records

        rows = data.get('records') if isinstance(data, dict) else None
        if (not isinstance(rows, list) or len(rows) > BY_ID[t].max_records
                or any(not isinstance(row, dict) for row in rows)
                or data.get('test_type') not in (None, t)):
            return jsonify({'ok': False, 'error': '历史备份记录格式或测试类型无效'}), 400
        return jsonify({'ok': True, 'data': {**backup_for_display(data),
                                             'assessment': assess_saved_records(rows)}})
    return jsonify({'ok': True, 'data': backup_for_display(data)})


@bp.route('/api/backups/restore', methods=['POST'])
@_guarded_mutation
def api_backups_restore():
    """Restore one trusted archive slot verbatim, preserving all other records."""
    data = _operation_data()
    if set(data) - {'type', 'file', 'expected_revision', 'client_id'}:
        raise _MutationRejected('仅接受 type、file、expected_revision 和 client_id，不接受客户端记录或路径')
    kind, filename = data.get('type'), data.get('file')
    if not isinstance(kind, str) or kind not in _BACKUP_TYPE_ALIAS:
        raise _MutationRejected('无效的备份类型')
    if not isinstance(filename, str) or not re.fullmatch(r'[A-Za-z0-9_-]+\.json', filename):
        raise _MutationRejected('file 必须为备份列表中的 JSON 文件名，不得包含路径')
    if kind != 'efficiency' and 'expected_revision' in data:
        raise _MutationRejected('expected_revision 仅适用于效率记录快照')
    spec = BY_ID[_BACKUP_TYPE_ALIAS[kind]]
    with _record_admission():
        archive = st._archive_read(_BACKUP_TYPE_ALIAS[kind], filename)
        if archive is None:
            raise _MutationRejected('备份不存在或无法读取', 404, 'archive_not_found')
        if not isinstance(archive, dict) or not isinstance(archive.get('records'), list):
            raise _MutationRejected('历史备份 records 必须为数组')
        if archive.get('test_type') is not None:
            try:
                archive_kind = normalize_test_type(archive['test_type'])
            except ValueError:
                raise _MutationRejected('历史备份测试类型无效') from None
            if archive_kind != spec.id:
                raise _MutationRejected('历史备份测试类型与所选类型不一致')
        source = archive['records']
        if len(source) > spec.max_records or any(not isinstance(row, dict) for row in source):
            raise _MutationRejected('历史备份记录格式或数量无效')
        try:
            json.dumps(source, allow_nan=False)
        except (ValueError, TypeError, OverflowError):
            raise _MutationRejected('历史备份记录包含无效数值或元数据') from None
        restored = copy.deepcopy(source)
        try:
            lock, target = getattr(st, spec.lock), getattr(st, spec.records)
        except AttributeError:
            raise _MutationRejected('无法确认所选记录状态，禁止恢复备份', 409, 'record_state_unavailable') from None
        with lock:
            if not isinstance(target, list):
                raise _MutationRejected('当前记录容器无效，禁止恢复备份', 409, 'record_state_unavailable')
            if spec.id == 'efficiency':
                _check_revision_locked(data)
            response = {'ok': True, 'type': spec.id, 'count': len(restored),
                        'records': copy.deepcopy(restored), 'revision': _revision(restored)}
            # Preserve the container used by RecordRepository/readers, not only
            # the archive's numbering, order and unknown nested metadata.
            target[:] = restored
        _save_mutation_backup(response)
    _record_access('RESTORE_TYPE_ARCHIVE', 'type=%s file=%s count=%d' % (spec.id, filename, len(restored)))
    try:
        st._broadcast({'event': 'records_sync', 'data': {
            'test_type': spec.id, 'revision': response['revision'],
        }})
    except Exception as error:
        _record_log('records: 历史记录已恢复，同步通知失败: %s' % type(error).__name__)
    return jsonify(response)


@bp.route('/api/records/search', methods=['GET'])
def api_records_search():
    """服务端搜索/筛选记录(支持多字段条件)"""
    q = request.args.get('q', '').strip().lower()
    eff_min = request.args.get('eff_min', type=float)
    eff_max = request.args.get('eff_max', type=float)
    ac_v = request.args.get('ac_v', type=float)
    sort_by = request.args.get('sort', '')
    sort_dir = request.args.get('dir', 'asc')
    with st._records_lock:
        results = []
        for i, rec in enumerate(st.test_records):
            if q:
                text = '%s %s %s %s %s' % (
                    rec.get('timestamp', ''), rec.get('ac_v', ''),
                    rec.get('cur', ''), rec.get('eff', ''), rec.get('n', ''))
                if q not in text.lower():
                    continue
            eff = rec.get('eff')
            if eff_min is not None and (eff is None or eff < eff_min):
                continue
            if eff_max is not None and (eff is None or eff > eff_max):
                continue
            if ac_v is not None and abs(rec.get('ac_v', 0) - ac_v) > 0.5:
                continue
            result = dict(rec)
            result['_idx'] = i
            results.append(result)
    if sort_by and sort_by in ('n', 'eff', 'pin', 'pout', 'vout', 'iout', 'cur', 'ac_v', 'ac_f'):
        reverse = sort_dir == 'desc'

        def _key(r):
            v = r.get(sort_by)
            if v is None or (isinstance(v, float) and math.isnan(v)):
                return 0
            return v
        results.sort(key=_key, reverse=reverse)
    total_count = len(results)
    limit = min(total_count, 5000)
    return jsonify({'ok': True, 'results': results[:limit], 'count': limit, 'total': total_count})
