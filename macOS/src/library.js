/** Local browser document storage. Original files never leave this origin. */
import definitions from '../app/eda-types.json' with {type:'json'}
const TYPES = Object.freeze({
  ...Object.fromEntries(definitions.flatMap(group=>group.extensions.map(ext=>[ext,group.kind]))),
  pcbdoc: 'pcb', schdoc: 'sch', dwg: 'dwg', dxf: 'dxf', zip: 'archive', pdf: 'pdf',
  xlsx: 'sheet', xlsm: 'sheet', xls: 'sheet', csv: 'sheet', tsv: 'sheet',
  stl: 'model3d', stp: 'model3d', step: 'model3d', igs: 'model3d', iges: 'model3d',
  ptwave: 'waveform', json: 'waveform',
})
export const DRAWING_FILE_ACCEPT = Object.keys(TYPES).map(extension => '.' + extension).join(',')
export const DRAWING_DATABASE = 'powertest.browser.drawings.v1'
const MAX_FILE_BYTES = 256 * 1024 * 1024

export function drawingFileType(name) {
  const extension = (String(name || '').match(/\.([^.]+)$/) || ['', ''])[1].toLowerCase()
  const kind = Object.hasOwn(TYPES,extension)?TYPES[extension]:null
  if (!kind) return null
  const format = /^(stp|step)$/.test(extension) ? 'step' : /^(igs|iges)$/.test(extension) ? 'iges' : extension
  return {kind, format}
}

function descriptor(row) {
  const {blob: _blob, companions: _companions, archiveKey: _archiveKey, ...metadata} = row
  void _blob; void _archiveKey; void _companions
  return metadata
}

function id() {
  const bytes = new Uint8Array(12)
  globalThis.crypto.getRandomValues(bytes)
  return 'd-' + Array.from(bytes, value => value.toString(16).padStart(2, '0')).join('')
}

export function createDrawingLibrary({indexedDB = globalThis.indexedDB, databaseName = DRAWING_DATABASE} = {}) {
  let opening = null, database = null, closed = false

  function connect() {
    if (closed) return Promise.reject(new Error('图纸库已关闭'))
    if (!indexedDB) return Promise.reject(new Error('此浏览器无法保存本地图纸，请使用支持 IndexedDB 的浏览器'))
    if (opening) return opening
    opening = new Promise((resolve, reject) => {
      const request = indexedDB.open(databaseName, 1)
      request.onupgradeneeded = () => {
        const store = request.result.createObjectStore('documents', {keyPath: 'id'})
        store.createIndex('archiveKey', 'archiveKey', {unique: true})
      }
      request.onerror = () => { opening = null; reject(request.error || new Error('本地图纸库无法打开')) }
      request.onblocked = () => { reject(new Error('图纸库正在更新，请关闭其它图纸页面后重试')) }
      request.onsuccess = () => {
        database = request.result
        database.onversionchange = () => { database.close(); database = null; opening = null }
        if (closed) { database.close(); database = null; reject(new Error('图纸库已关闭')); return }
        resolve(database)
      }
    })
    return opening
  }

  async function transaction(mode, work) {
    const db = await connect()
    return new Promise((resolve, reject) => {
      const tx = db.transaction('documents', mode)
      let value
      tx.oncomplete = () => resolve(value)
      tx.onerror = () => reject(tx.error || new Error('图纸保存失败，请检查浏览器存储空间'))
      tx.onabort = () => reject(tx.error || new Error('图纸操作已取消'))
      try { work(tx.objectStore('documents'), result => { value = result }) }
      catch (error) { tx.abort(); reject(error) }
    })
  }

  async function list() {
    const rows = await transaction('readonly', (store, done) => {
      const request = store.getAll()
      request.onsuccess = () => done(request.result)
    })
    return rows.map(descriptor).sort((a, b) => b.created_at - a.created_at || a.id.localeCompare(b.id))
  }

  async function row(id) {
    const found = await transaction('readonly', (store, done) => {
      const request = store.get(String(id))
      request.onsuccess = () => done(request.result)
    })
    if (!found) throw new Error('文件不存在，请重新导入')
    return found
  }

  async function add(blob, options = {}) {
    if (!(blob instanceof Blob)) throw new Error('请选择本机文件')
    const name = String(options.name || blob.name || '').replace(/\\/g, '/').split('/').pop().trim()
    const type = drawingFileType(name)
    if (!type) throw new Error('暂不支持此文件格式')
    if (!blob.size) throw new Error('文件内容为空')
    if (blob.size > MAX_FILE_BYTES) throw new Error('文件超过 256 MB，请使用较小的文件')
    const docId = id()
    const next = {id: docId, name, ...type, size: blob.size, created_at: Date.now(), url: '/cad/' + docId, blob}
    if (blob.companions?.length && type.kind==='archive') next.companions=blob.companions
    if (options.preview) next.preview=true
    if (options.archive_parent) {
      next.archive_parent = String(options.archive_parent)
      next.archive_path = String(options.archive_path || '')
      if (!next.archive_path) throw new Error('压缩包成员路径为空')
      next.archiveKey = JSON.stringify([next.archive_parent, next.archive_path])
    }
    return transaction('readwrite', (store, done) => {
      const save = () => { store.add(next); done(descriptor(next)) }
      if (!next.archiveKey) { save(); return }
      const parent = store.get(next.archive_parent)
      parent.onsuccess = () => {
        if (!parent.result || parent.result.kind !== 'archive') {
          // Abort in the callback: no orphan is inserted after its archive was removed.
          parent.transaction.abort()
          return
        }
        const existing = store.index('archiveKey').get(next.archiveKey)
        existing.onsuccess = () => { if (existing.result) done(descriptor(existing.result)); else save() }
      }
    })
  }

  // Opening from Finder should reuse an unchanged local copy. Compare in
  // bounded slices, including project siblings, so that same-name revisions
  // never overwrite each other and no source paths have to be retained.
  async function sameBytes(a,b) {
    if(!a||!b||a.size!==b.size)return false
    for(let i=0;i<a.size;i+=1024*1024){
      const [aa,bb]=await Promise.all([a,b].map(x=>x.slice(i,i+1024*1024).arrayBuffer()))
      const x=new Uint8Array(aa),y=new Uint8Array(bb)
      for(let k=0;k<x.length;k++)if(x[k]!==y[k])return false
    }
    return true
  }
  async function previous(file,metadata) {
    const refs=file.companions||[]
    for(const entry of metadata){
      if(entry.archive_parent||entry.name!==file.name||entry.size!==file.size)continue
      const old=await row(entry.id).catch(()=>null)
      if(!old||refs.length!==(old.companions?.length||0)||!await sameBytes(file,old.blob))continue
      let match=true
      for(const [i,ref] of refs.entries()){
        const existing=old.companions[i]
        if(ref.name!==existing.name||!await sameBytes(ref.blob,existing.blob)){match=false;break}
      }
      if(match)return entry
    }
    return null
  }

  async function importFiles(files) {
    const documents = [], errors = []
    const metadata=await list()
    for (const file of Array.from(files || [])) {
      try {
        let doc=await previous(file,metadata)
        if(!doc){doc=await add(file);metadata.unshift(doc)}
        if(!documents.some(item=>item.id===doc.id))documents.push(doc)
      }
      catch (error) { errors.push({name: String(file.name || '未命名文件'), error: error.message || String(error)}) }
    }
    return {documents, errors}
  }

  async function remove(id) {
    return transaction('readwrite', (store, done) => {
      const request = store.getAll()
      request.onsuccess = () => {
        const rows = request.result, removed = new Set()
        if (rows.some(item => item.id === String(id))) removed.add(String(id))
        let changed = true
        while (changed) {
          changed = false
          for (const item of rows) if (removed.has(item.archive_parent) && !removed.has(item.id)) {
            removed.add(item.id); changed = true
          }
        }
        for (const key of removed) store.delete(key)
        done(Array.from(removed))
      }
    })
  }

  function close() { closed = true; database?.close(); database = null; opening = null }
  return {list, add, importFiles, get: async id => descriptor(await row(id)),
    getCompanions: async id=>(await row(id)).companions, getBlob: async id => (await row(id)).blob, getBytes: async id => (await row(id)).blob.arrayBuffer(), remove, close}
}
