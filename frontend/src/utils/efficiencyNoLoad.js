const number = value => {
  if (typeof value === 'string') {
    value = value.trim()
    if (!/^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/.test(value)) return null
    value = Number(value)
  }
  return typeof value === 'number' && Number.isFinite(value) ? (value === 0 ? 0 : value) : null
}

/** This describes a CC-off measurement, not proof that CC release succeeded.
 * A generic zero-current, fixed-output or QC point is not a shared PD no-load point.
 */
export function isEfficiencyCcOffNoLoad(record) {
  if (!record || typeof record !== 'object') return false
  for (const key of ['protocol', 'fast_charge_protocol']) {
    const protocol = typeof record[key] === 'string' ? record[key].trim().toLowerCase() : ''
    if (protocol && protocol !== 'pd') return false
  }
  if (record.shared_no_load === true || record.no_load === true && record.no_load_mode === 'km003c_cc_off') return true
  return record.measurement_kind === 'no_load' && record.measurement_source === 'ac_input_only' &&
    record.no_load_connection?.state === 'cc_released_verified'
}

function explicitProtocol(record) {
  const keys = ['protocol', 'fast_charge_protocol'].filter(key => Object.prototype.hasOwnProperty.call(record || {}, key))
  if (!keys.length) return null
  const protocols = keys.map(key => typeof record[key] === 'string' ? record[key].trim().toLowerCase() : '')
  return protocols[0] && protocols.every(value => value === protocols[0]) ? protocols[0] : null
}

/** Explicit adapter AC-only provenance; never infer this from a zero setpoint. */
export function isEfficiencyAdapterNoLoad(record) {
  return record?.measurement_kind === 'no_load' && record.measurement_source === 'ac_input_only'
    && record.no_load_mode === 'adapter_output_open' && explicitProtocol(record) === 'adapter'
}
export function isEfficiencyProtocolNoLoad(record) {
  return record?.measurement_kind === 'no_load' && record.measurement_source === 'ac_input_only'
    && record.no_load_mode === 'protocol_output_open'
    && ['qc', 'ufcs'].includes(explicitProtocol(record))
}
export function isEfficiencyNoLoad(record) {
  return isEfficiencyCcOffNoLoad(record) || isEfficiencyAdapterNoLoad(record) || isEfficiencyProtocolNoLoad(record)
}

/** The newest observation wins, even if unavailable; never substitute a setpoint. */
export function efficiencyNoLoadView(record) {
  if (!isEfficiencyNoLoad(record)) return null
  if (isEfficiencyAdapterNoLoad(record) || isEfficiencyProtocolNoLoad(record)) {
    const proof = record.no_load_connection || {}
    const verified = proof.state === 'load_off_acknowledged' && proof.source === 'electronic_load_command_ack' && proof.output_off_ack === true && proof.current_zero_ack === true
    const protocol = isEfficiencyProtocolNoLoad(record) ? explicitProtocol(record).toUpperCase() : ''
    return { label: protocol + (verified ? '空载（负载关闭已确认）' : '空载（负载关闭未确认）'), verified, adapter: true, protocolOutputOpen: !!protocol, state: record.no_load_connection?.state || '', targetVoltage: protocol ? 5 : null, targetCurrent: 0, voltage: null, pin: number(record.pin) }
  }
  const proof = record.no_load_connection || {}, observations = record.km003c_observation || {}
  const during = Array.isArray(proof.during) ? proof.during : []
  const sample = observations.after ?? proof.after ?? during.at(-1) ?? observations.before ?? proof.before
  const voltage = sample?.status === 'measured' && sample.source === 'km003c_usb_adc' ? number(sample.voltage_v) : null
  const verified = proof.state === 'cc_released_verified'
  return { label: verified ? '空载（CC已释放）' : '空载（CC释放未确认）', verified,
    state: typeof proof.state === 'string' ? proof.state : '', targetVoltage: 0, targetCurrent: 0,
    voltage, pin: number(record.pin) }
}

/** Read-only display/copy projection. Never use it as mutation identity or a request. */
export function efficiencyNoLoadDisplayRecord(record) {
  const view = efficiencyNoLoadView(record)
  return view ? { ...record, pd_v: view.targetVoltage, cur: view.targetCurrent, pin: view.pin,
    vout: view.voltage, iout: null, pout: null, eff: null } : record
}

