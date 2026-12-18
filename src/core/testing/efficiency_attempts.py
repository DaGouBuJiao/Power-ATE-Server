"""Per-point outcomes: transient attempts never become terminal task errors."""
from dataclasses import dataclass, field
import copy
import math


def result_errors(result):
    if not isinstance(result, dict):
        return ['采集返回无效结果: %r' % (result,)]
    errors = result.get('error')
    if errors:
        return [str(item) for item in errors] if isinstance(errors, (tuple, list)) else [str(errors)]
    if result.get('measurement_kind') == 'no_load':
        pin, proof = result.get('pin'), result.get('no_load_connection')
        adapter = result.get('no_load_mode') in ('adapter_output_open', 'protocol_output_open')
        ordinary_pd = result.get('no_load_mode') == 'km003c_cc_off'
        state = 'load_off_acknowledged' if adapter else 'cc_released_verified'
        if (isinstance(pin, bool) or not isinstance(pin, (float, int)) or not math.isfinite(pin) or pin < 0
                or result.get('measurement_status') != 'valid' or result.get('measurement_source') != 'ac_input_only'
                or not isinstance(proof, dict) or proof.get('state') != state
                or (adapter and (proof.get('source') != 'electronic_load_command_ack' or proof.get('output_off_ack') is not True
                                 or proof.get('current_zero_ack') is not True or result.get('measurement_method') != 'integration'
                                 or isinstance(result.get('target_current'), bool) or result.get('target_current') != 0
                                 or (result.get('no_load_mode') == 'protocol_output_open' and result.get('target_voltage') != 5)
                                 or (result.get('no_load_mode') == 'adapter_output_open' and result.get('target_voltage') is not None)
                                 or isinstance(result.get('integration_s'), bool)
                                 or not isinstance(result.get('integration_s'), (int, float))
                                 or not math.isfinite(result['integration_s']) or result['integration_s'] <= 0))
                or (ordinary_pd and (result.get('measurement_method') != 'integration'
                                     or isinstance(result.get('integration_s'), bool)
                                     or not isinstance(result.get('integration_s'), (int, float))
                                     or not math.isfinite(result['integration_s']) or result['integration_s'] <= 0
                                     or isinstance(result.get('target_current'), bool) or result.get('target_current') != 0))
                or any(result.get(name) is not None for name in ('vout', 'iout', 'pout', 'eff'))):
            return ['0%负载缺少有效输入功耗或CC释放核验证据']
        if adapter or ordinary_pd:
            conditioning = result.get('no_load_preconditioning')
            names = ('load_ratio', 'to_ac_v', 'to_ac_f', 'rated_current_a', 'current_a', 'voltage_v',
                     'rated_power_w', 'capacitance_uf')
            if (not isinstance(conditioning, dict) or conditioning.get('status') != 'completed'
                    or conditioning.get('policy') != 'efficiency_every_zero_5percent'
                    or any(isinstance(conditioning.get(k), bool) or not isinstance(conditioning.get(k), (int, float))
                           or not math.isfinite(conditioning[k]) or conditioning[k] <= 0 for k in names)
                    or any(isinstance(conditioning.get(k), bool) or not isinstance(conditioning.get(k), (int, float))
                           or not math.isfinite(conditioning[k]) or conditioning[k] < 0
                           for k in ('requested_duration_s', 'duration_s'))
                    or conditioning['load_ratio'] > .050001
                    or not math.isclose(conditioning['load_ratio'], conditioning['voltage_v'] * conditioning['current_a'] / conditioning['rated_power_w'], rel_tol=1e-5, abs_tol=1e-8)
                    or not math.isclose(conditioning['capacitance_uf'], conditioning['rated_power_w'], rel_tol=1e-5)
                    or conditioning['duration_s'] + 1e-5 < conditioning['requested_duration_s']):
                return ['空载5%载预处理证据无效或不完整']
        return []
    for name in ('pin', 'vout', 'iout', 'pout', 'eff'):
        value = result.get(name)
        if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value):
            return ['采集结果%s不是有限有效读数: %r' % (name, value)]
    if result['pin'] <= 0 or any(result[name] < 0 for name in ('vout', 'iout', 'pout', 'eff')):
        return ['采集结果含无效负值或输入功率不大于0']
    if result['eff'] > 100:
        return ['效率%.6g%%超过100%%，请检查同步采集和仪器读数' % result['eff']]
    return []


@dataclass
class PointOutcome:
    point: object
    attempts: list = field(default_factory=list)
    result: dict | None = None
    retryable: bool = False
    failure_phase: str = 'measurement'

    @property
    def succeeded(self):
        return self.result is not None and not result_errors(self.result)

    @property
    def attempt_errors(self):
        return [copy.deepcopy(attempt) for attempt in self.attempts if attempt['errors']]

    def record(self, result, *, retryable=True, phase='measurement'):
        errors = result_errors(result)
        if isinstance(result, dict) and result.get('measurement_kind') == 'no_load' and self.point.current != 0:
            errors.append('非零负载不能使用空载输入功耗结果')
        if isinstance(result, dict) and result.get('no_load_mode') == 'adapter_output_open' and self.point.pd_v is not None:
            errors.append('适配器空载不能用于快充协议工况')
        if isinstance(result, dict) and result.get('no_load_mode') == 'protocol_output_open' and (self.point.pd_v is None or self.point.protocol not in ('qc', 'ufcs')):
            errors.append('协议空载仅适用于QC或UFCS工况')
        if isinstance(result, dict) and result.get('no_load_mode') in ('adapter_output_open', 'protocol_output_open', 'km003c_cc_off'):
            proof = result.get('no_load_preconditioning') or {}
            if not isinstance(proof, dict) or proof.get('to_ac_v') != self.point.ac_v or proof.get('to_ac_f') != self.point.ac_f:
                errors.append('空载预处理AC工况与测点不一致')
        self.attempts.append({'attempt': len(self.attempts) + 1, 'phase': phase, 'errors': errors})
        self.result = copy.deepcopy(result) if isinstance(result, dict) else {'error': errors}
        if errors:
            self.result['error'] = errors
        self.retryable = bool(errors) and retryable
        self.failure_phase = phase

    def data(self):
        record = self.point.record_fields()
        record.update(copy.deepcopy(self.result or {}))
        record['attempts'] = len(self.attempts)
        record['attempt_errors'] = self.attempt_errors
        if len(self.attempts) > 1:
            record['retry'] = True
        if not self.succeeded:
            record.update({name: None for name in ('pin', 'vout', 'iout', 'pout', 'eff')})
            record['measurement_status'] = 'failed'
            record['error_reason'] = '；'.join(result_errors(self.result))
        else:
            record['error_reason'] = ''
        return record


class AttemptLedger:
    def __init__(self, points):
        self.outcomes = {point.n: PointOutcome(point) for point in points}

    def failed(self):
        return [outcome for outcome in self.outcomes.values()
                if outcome.attempts and not outcome.succeeded]

    def retries(self):
        return [outcome for outcome in self.failed() if outcome.retryable]

