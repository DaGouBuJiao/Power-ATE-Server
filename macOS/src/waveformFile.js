import { unzipSync, strFromU8 } from 'fflate'

const MAX_BYTES = 256 * 1024 * 1024
/** Portable .ptwave contains waveform.json and exact int16-le sidecars. */
export function parseWaveformFile(buffer, name) {
  if (!buffer?.byteLength || buffer.byteLength > MAX_BYTES) throw new Error('波形文件为空或超过 256 MB')
  let record, files = {}
  const bytes = new Uint8Array(buffer)
  if (/\.ptwave$/i.test(name)) {
    let total = 0, count = 0
    files = unzipSync(bytes, {filter(entry) {
      if (++count > 6 || !/^(waveform\.json|C[1-4]\.bin)$/.test(entry.name)) throw new Error('波形包包含无效文件')
      total += entry.originalSize
      if (!Number.isSafeInteger(total) || total > MAX_BYTES) throw new Error('解压后的波形超过 256 MB')
      return true
    }})
    if (!files['waveform.json']) throw new Error('波形包缺少 waveform.json')
    record = JSON.parse(strFromU8(files['waveform.json']))
  } else record = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(bytes))
  if (!record || typeof record !== 'object' || !record.channels || Array.isArray(record.channels)) throw new Error('不是 PowerTest 波形文件')
  const keys = Object.keys(record.channels)
  if (!keys.length || keys.length > 4 || keys.some(k => !/^[1-4]$/.test(k))) throw new Error('波形通道无效')
  for (const k of keys) {
    const ch = record.channels[k]
    if (!ch || !(Number.isFinite(ch.dx) && ch.dx > 0) || !Number.isFinite(ch.x0)) throw new Error('C' + k + ' 的时间轴无效')
    if (ch.bin) {
      if (ch.bin !== 'C' + k + '.bin' || !files[ch.bin]) throw new Error('缺少 C' + k + ' 原始数据，请从图纸中的示波器采集页保存完整波形文件')
      if (!Number.isSafeInteger(ch.points) || ch.points < 1 || files[ch.bin].byteLength !== ch.points * 2) throw new Error('C' + k + ' 原始数据长度不符')
      ch.deep = true
    } else if (ch.raw64?.v) {
      if (typeof ch.raw64.v !== 'string' || !Number.isSafeInteger(ch.points) || ch.points < 1 || ch.raw64.v.length > MAX_BYTES * 4 / 3) throw new Error('C' + k + ' 采样数据无效')
      const raw = atob(ch.raw64.v)
      if (raw.length !== ch.points * 4) throw new Error('C' + k + ' 采样数据长度不符')
      const v = new Float32Array(ch.points), view = new DataView(Uint8Array.from(raw, c => c.charCodeAt(0)).buffer)
      for (let i = 0; i < v.length; i++) { v[i] = view.getFloat32(i * 4, true); if (!Number.isFinite(v[i])) throw new Error('波形含无效数值') }
      ch.voltage = ch.vmin = ch.vmax = v; delete ch.raw64
    } else {
      if (!Array.isArray(ch.voltage) || !ch.voltage.length || ch.voltage.length > MAX_BYTES / 4) throw new Error('C' + k + ' 没有可读取的波形')
      const original = ch.voltage
      for (const field of ['voltage', 'vmin', 'vmax']) {
        const values = ch[field] || original
        if (!Array.isArray(values) || values.length !== original.length || values.some(v => typeof v !== 'number' || !Number.isFinite(Math.fround(v)))) throw new Error('C' + k + ' 采样数据无效')
        ch[field] = Float32Array.from(values)
      }
    }
  }
  return {record, name, readRaw(ch, from, count) {
    const raw = files[record.channels[ch]?.bin]
    if (!raw) throw new Error('波形二进制数据缺失')
    return Promise.resolve(raw.slice(from * 2, (from + count) * 2).buffer)
  }}
}
