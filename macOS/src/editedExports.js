const MAX_BYTES = 64 * 1024 * 1024
const CFB_SIGNATURE = [0xd0, 0xcf, 0x11, 0xe0, 0xa1, 0xb1, 0x1a, 0xe1]

function cleanName(value, kind) {
  const name = typeof value === 'string' ? value : ''
  const extension = kind === 'sch' ? /\.SchDoc$/i : /\.PcbDoc$/i
  if (!name || name.length > 240 || name.trim() !== name || !extension.test(name)
      || /[\\/<>:"|?*]/.test(name) || [...name].some(char => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127)) {
    throw new Error('编辑副本文件名无效')
  }
  return name
}

/** Save generated Altium bytes as a new local file, independently of a source ZIP. */
export function createEditedDocumentExports({ library, download, onSaved, onDeliveryError, decode = atob }) {
  const transfers = new Map()
  let sequence = 0, disposed = false
  function deliveryError(error) {
    // A presentation callback cannot undo a committed local file.
    try { onDeliveryError?.(error) } catch { /* Keep the durable save acknowledgement. */ }
  }

  async function request(action, payload = {}) {
    if (disposed) throw new Error('图纸已关闭')
    if (action === 'cad.exportEdited.begin') {
      const source = await library.get(payload.document_id)
      if (disposed) throw new Error('图纸已关闭')
      if (!/^(sch|pcb)$/.test(source.kind)) throw new Error('仅 SCH、PCB 可保存编辑副本')
      if (!Number.isInteger(payload.bytes) || payload.bytes < 8 || payload.bytes > MAX_BYTES) {
        throw new Error('编辑副本超出 64 MiB 限制')
      }
      if (!Number.isSafeInteger(payload.revision) || payload.revision < 0) throw new Error('编辑版本无效')
      const transferId = 'edited-' + (++sequence)
      transfers.set(transferId, { name: cleanName(payload.filename, source.kind), size: payload.bytes,
        document: String(source.id), revision: payload.revision, chunks: [], received: 0, finishing: false })
      return { transfer_id: transferId, document_id: String(source.id), revision: payload.revision }
    }
    const transfer = transfers.get(payload.transfer_id)
    if (!transfer) throw new Error('编辑副本保存任务不存在')
    if (transfer.finishing) throw new Error('编辑副本正在保存')
    if (action === 'cad.exportEdited.abort') { transfers.delete(payload.transfer_id); return {} }
    if (action === 'cad.exportEdited.chunk') {
      if (typeof payload.base64 !== 'string' || payload.base64.length > 256 * 1024) throw new Error('编辑副本数据块无效')
      const raw = decode(payload.base64)
      if (!raw.length || transfer.received + raw.length > transfer.size) throw new Error('编辑副本长度不一致')
      transfer.chunks.push(Uint8Array.from(raw, char => char.charCodeAt(0)))
      transfer.received += raw.length
      return { received_bytes: transfer.received }
    }
    if (action !== 'cad.exportEdited.finish') throw new Error('编辑副本操作无效')
    if (transfer.received !== transfer.size) throw new Error('编辑副本尚未完整生成')
    transfer.finishing = true
    try {
      const blob = new Blob(transfer.chunks, { type: 'application/octet-stream' })
      const header = new Uint8Array(await blob.slice(0, 8).arrayBuffer())
      if (disposed || transfers.get(payload.transfer_id) !== transfer) throw new Error('编辑副本保存已取消')
      if (!CFB_SIGNATURE.every((value, index) => header[index] === value)) throw new Error('编辑副本不是有效的 Altium 二进制文件')
      // add resolves only when the IndexedDB transaction commits. The source stays immutable.
      const copy = await library.add(blob, { name: transfer.name })
      transfers.delete(payload.transfer_id)
      if (!disposed) {
        try { await onSaved?.(copy) } catch (error) { deliveryError(error) }
        // Local persistence is the save acknowledgement; browser download is an additional copy.
        try { await download?.(blob, transfer.name) } catch (error) { deliveryError(error) }
      }
      return { saved: true, document_id: transfer.document, revision: transfer.revision,
        copy_id: copy.id, filename: transfer.name }
    } catch (error) {
      transfer.finishing = false
      throw error
    }
  }
  return { request, dispose() { disposed = true; transfers.clear() } }
}
