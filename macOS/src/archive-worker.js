import {inflateSync} from 'fflate'
import {drawingFileType} from './library.js'

const MAX_ARCHIVE = 256 * 1024 * 1024, MAX_MEMBER = 128 * 1024 * 1024
const CP437 = 'ÇüéâäàåçêëèïîìÄÅÉæÆôöòûùÿÖÜ¢£¥₧ƒáíóúñÑªº¿⌐¬½¼¡«»░▒▓│┤╡╢╖╕╣║╗╝╜╛┐└┴┬├─┼╞╟╚╔╩╦╠═╬╧╨╤╥╙╘╒╓╫╪┘┌█▄▌▐▀αßΓπΣσµτΦΘΩδ∞φε∩≡±≥≤⌠⌡÷≈°∙·√ⁿ²■ '
const CRC_TABLE = Uint32Array.from({length: 256}, (_, n) => {
  let crc = n
  for (let i = 0; i < 8; i++) crc = crc & 1 ? 0xedb88320 ^ (crc >>> 1) : crc >>> 1
  return crc >>> 0
})
export function zipCrc32(bytes) {
  let crc = 0xffffffff
  for (const value of bytes) crc = CRC_TABLE[(crc ^ value) & 255] ^ (crc >>> 8)
  return (crc ^ 0xffffffff) >>> 0
}
const u16 = (bytes, offset) => bytes[offset] | bytes[offset + 1] << 8
const u32 = (bytes, offset) => (u16(bytes, offset) | u16(bytes, offset + 2) << 16) >>> 0
const ensure = (condition, error) => { if (!condition) throw new Error(error) }
const bytesAt = async (blob, start, end) => new Uint8Array(await blob.slice(start, end).arrayBuffer())

export function normalizeArchivePath(raw) {
  ensure(typeof raw === 'string' && raw.length <= 4096, 'ZIP 路径无效')
  const value = raw.replace(/\\/g, '/')
  ensure(!value.startsWith('/') && !value.includes(':') && Array.from(value).every(character => {
    const code = character.charCodeAt(0)
    return code > 31 && (code < 127 || code > 159)
  }), 'ZIP 路径无效')
  const parts = value.split('/').filter(Boolean)
  ensure(parts.every(part => part !== '.' && part !== '..'), 'ZIP 含无效相对路径')
  return parts.join('/')
}

function decodeName(raw, extra, flags) {
  if (flags & 2048) return new TextDecoder('utf-8', {fatal: true}).decode(raw)
  for (let i = 0; i + 4 <= extra.length;) {
    const tag = u16(extra, i), length = u16(extra, i + 2)
    i += 4
    ensure(i + length <= extra.length, 'ZIP 扩展信息损坏')
    if (tag === 0x7075 && length >= 5 && extra[i] === 1 && zipCrc32(raw) === u32(extra, i + 1)) {
      return new TextDecoder('utf-8', {fatal: true}).decode(extra.subarray(i + 5, i + length))
    }
    i += length
  }
  try { return new TextDecoder('gb18030', {fatal: true}).decode(raw) }
  catch (_) { return Array.from(raw, value => value < 128 ? String.fromCharCode(value) : CP437[value - 128]).join('') }
}

/** Read the central directory only. Unselected file payloads stay compressed. */
export async function readZipDirectory(blob) {
  ensure(blob instanceof Blob && blob.size >= 22 && blob.size <= MAX_ARCHIVE, 'ZIP 不完整或超过 256 MB')
  const tail = await bytesAt(blob, Math.max(0, blob.size - 65557), blob.size)
  let end = -1
  for (let i = tail.length - 22; i >= 0; i--) if (u32(tail, i) === 0x06054b50 && i + 22 + u16(tail, i + 20) === tail.length) { end = i; break }
  ensure(end >= 0, 'ZIP 目录不完整')
  const count = u16(tail, end + 10), length = u32(tail, end + 12), start = u32(tail, end + 16)
  ensure(!u16(tail, end + 4) && !u16(tail, end + 6) && u16(tail, end + 8) === count, '暂不支持分卷 ZIP')
  ensure(count !== 65535 && length !== 0xffffffff && start !== 0xffffffff, '暂不支持 ZIP64，请另存为普通 ZIP')
  ensure(count <= 10000 && length <= 16 * 1024 * 1024 && start + length <= blob.size - tail.length + end, 'ZIP 目录过大或损坏')
  const directory = await bytesAt(blob, start, start + length), members = new Map()
  let offset = 0
  for (let i = 0; i < count; i++) {
    ensure(offset + 46 <= directory.length && u32(directory, offset) === 0x02014b50, 'ZIP 目录损坏')
    const nameLength = u16(directory, offset + 28), extraLength = u16(directory, offset + 30), commentLength = u16(directory, offset + 32)
    const next = offset + 46 + nameLength + extraLength + commentLength
    ensure(nameLength > 0 && nameLength <= 4096 && next <= directory.length, 'ZIP 文件名或目录损坏')
    const flags = u16(directory, offset + 8), method = u16(directory, offset + 10)
    const size = u32(directory, offset + 24), compressedSize = u32(directory, offset + 20), localOffset = u32(directory, offset + 42)
    ensure(size !== 0xffffffff && compressedSize !== 0xffffffff && localOffset !== 0xffffffff, '暂不支持 ZIP64 文件成员')
    ensure(!u16(directory, offset + 34) && localOffset < start && compressedSize <= start - localOffset, 'ZIP 文件位置损坏')
    const rawName = directory.slice(offset + 46, offset + 46 + nameLength)
    const name = decodeName(rawName, directory.subarray(offset + 46 + nameLength, next - commentLength), flags)
    const path = normalizeArchivePath(name)
    ensure(path && !members.has(path), 'ZIP 含重复或无效文件路径')
    const directoryEntry = /[\\/]$/.test(name), unixMode = u32(directory, offset + 38) >>> 16
    const type = drawingFileType(path)
    const reason = flags & 65 ? '加密 ZIP 文件暂不支持' : (unixMode & 0xf000) === 0xa000 ? '不打开压缩包中的链接' :
      method !== 0 && method !== 8 ? '此 ZIP 压缩方式暂不支持' : size > MAX_MEMBER ? '成员超过 128 MB，请单独导入' : !type && !directoryEntry ? '暂不支持此文件格式' : ''
    members.set(path, {path, name: path.split('/').pop(), directory: directoryEntry, size, compressedSize,
      localOffset, crc: u32(directory, offset + 16), flags, method, rawName, kind: type?.kind || '', reason, supported: !reason})
    offset = next
  }
  ensure(offset === directory.length, 'ZIP 目录长度不符')
  for (const path of members.keys()) {
    const parts = path.split('/')
    parts.pop()
    while (parts.length) {
      const parent = members.get(parts.join('/'))
      ensure(!parent || parent.directory, 'ZIP 的同一路径同时是文件和文件夹')
      parts.pop()
    }
  }
  return {members, directoryOffset: start}
}

export function listZipFolder(index, rawPath = '') {
  const path = normalizeArchivePath(rawPath), prefix = path ? path + '/' : '', entries = new Map()
  if (path) ensure(Array.from(index.members.values()).some(member => member.path === path && member.directory || member.path.startsWith(prefix)), 'ZIP 文件夹不存在')
  for (const member of index.members.values()) {
    if (!member.path.startsWith(prefix) || member.path === path) continue
    const relative = member.path.slice(prefix.length), slash = relative.indexOf('/')
    if (slash >= 0) {
      const name = relative.slice(0, slash), folderPath = prefix + name
      if (!entries.has(name)) entries.set(name, {path: folderPath, name, directory: true, supported: true, kind: '', size: 0, reason: ''})
    } else if (!entries.has(relative) || !entries.get(relative).directory) {
      entries.set(relative, {path: member.path, name: member.name, directory: member.directory,
        supported: member.supported, kind: member.kind, size: member.size, reason: member.reason, label:member.label})
    }
  }
  const order = new Intl.Collator('zh-CN', {numeric:true})
  const weight = m => !index.eda ? m.directory ? -1 : 0 :
    m.directory ? -1 : !m.supported ? 3 : ['sch','pcb','dwg','dxf','model3d'].includes(m.kind) ? 0 : m.kind==='archive' ? 1 : 2
  return {path, entries: Array.from(entries.values()).sort((a, b) => weight(a)-weight(b) || order.compare(a.name,b.name))}
}

export async function extractZipMember(blob, index, rawPath) {
  const path = normalizeArchivePath(rawPath), member = index.members.get(path)
  ensure(member && !member.directory, 'ZIP 文件不存在')
  ensure(member.supported, member.reason)
  const local = await bytesAt(blob, member.localOffset, member.localOffset + 30)
  ensure(local.length === 30 && u32(local, 0) === 0x04034b50 && u16(local, 6) === member.flags && u16(local, 8) === member.method, 'ZIP 文件头损坏')
  const nameLength = u16(local, 26), extraLength = u16(local, 28)
  const rawName = await bytesAt(blob, member.localOffset + 30, member.localOffset + 30 + nameLength)
  ensure(rawName.length === member.rawName.length && rawName.every((value, i) => value === member.rawName[i]), 'ZIP 文件名不一致')
  const start = member.localOffset + 30 + nameLength + extraLength
  ensure(start + member.compressedSize <= index.directoryOffset, 'ZIP 文件数据损坏')
  const compressed = await bytesAt(blob, start, start + member.compressedSize)
  // One extra byte detects an oversized expansion even though fflate bounds its
  // output to the provided buffer. A declared size alone must not hide truncation.
  const output = member.method === 8 ? inflateSync(compressed, {out: new Uint8Array(member.size + 1)}) : compressed
  ensure(output.length === member.size && zipCrc32(output) === member.crc, 'ZIP 文件 CRC 校验失败或数据不完整')
  return {name: member.name, path, kind: member.kind, bytes: output.buffer.slice(output.byteOffset, output.byteOffset + output.byteLength)}
}

// The same pure reader is used by Node contracts and by a dedicated browser worker.
if (typeof self !== 'undefined' && typeof document === 'undefined') {
  let eda
  let currentId = null, currentBlob = null, currentIndex = null
  self.onmessage = async event => {
    const {requestId, action, id, blob, path, format, companions} = event.data || {}
    try {
      if (id !== currentId) {
        currentId = null; currentIndex=null; currentBlob=null
        if (format && format !== 'zip') {
          const url=new URL('./container.js',import.meta.url)
          eda ||= await import(url.href)
          currentIndex = await eda.indexEDA(blob,format,companions)
        } else currentIndex = await readZipDirectory(blob)
        currentBlob = blob; currentId = id
      }
      let value
      if (action === 'list') value = listZipFolder(currentIndex, path)
      else if (action === 'open') value = currentIndex.eda?await eda.extractEDA(currentIndex,path):await extractZipMember(currentBlob, currentIndex, path)
      else throw new Error('未知压缩包操作')
      self.postMessage({requestId, ok: true, value}, value.bytes ? [value.bytes] : [])
    } catch (error) { self.postMessage({requestId, ok: false, error: error.message || String(error)}) }
  }
}
