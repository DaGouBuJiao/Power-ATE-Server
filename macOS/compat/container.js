// Project and library indexing happens in the disposable archive worker.
import MDBReader from 'mdb-reader'
import {Buffer} from 'buffer'
import {ensure,decode,marker} from './common.js'
import {drawingFileType} from '../src/library.js'
import {libraryEntries} from './libraries.js'
const max=256*1024*1024
function clean(name){
  return String(name??'').replace(/[\x00-\x1f\x7f-\x9f<>:"/\\|?*]/g,'_').replace(/^[. ]+|[. ]+$/g,'').slice(0,220)||'未命名'
}
function directory(){
  const members=new Map()
  const add=(folder,display,size,load,reason='',label='')=>{
    ensure(members.size<25000,'工程包含的文件过多')
    let name=clean(display)
    const ext=name.match(/\.[^.]+$/)?.[0]||'',stem=ext?name.slice(0,-ext.length):name
    const prefix=folder.length?folder.map(clean).join('/')+'/':''
    let path=prefix+name,n=2
    while(members.has(path)){name=stem+' ('+(n++)+')'+ext;path=prefix+name}
    const type=drawingFileType(name)
    if(!type&&!reason)reason='此文件不能作为图纸打开'
    if(size>max)reason='文件超过 256 MB'
    members.set(path,{name,path,size,kind:type?.kind||'',directory:false,supported:!reason,reason,load,label})
  }
  return {members,add}
}
const hidden=/^(?:workgroup|recyclebin|members?|sessions?|permissions?)$/i
function indexDDB(bytes,add){
  ensure(marker(bytes).slice(4).startsWith('Standard Jet DB')||marker(bytes).slice(4).startsWith('Standard ACE DB'),
    '这不是内嵌图纸的 Protel 数据库。如果是文件系统工程，请打开同目录下的 SCH、PRJ 或 PCB。')
  let db,items
  try{
    db=new MDBReader(Buffer.from(bytes.buffer,bytes.byteOffset,bytes.byteLength))
    items=db.getTable('Items')
  }catch{throw Error('无法读取 Protel 设计数据库，请确认文件完整且未加密。')}
  ensure(items.rowCount<=50000,'数据库项目过多')
  const byName=new Map(items.getColumnNames().map(k=>[k.toLowerCase(),k]))
  ensure(['id','name','data','parentid'].every(k=>byName.has(k)),'数据库缺少 Protel Items 文档列')
  const col=k=>byName.get(k.toLowerCase())
  const rows=items.getData({columns:['id','parentid','name','editorname','size'].map(col).filter(Boolean),rowLimit:50000})
  const byID=new Map(rows.map(r=>[r[col('id')],r]))
  const nameOf=r=>String(r?.[col('name')]||''),editor=r=>String(r?.[col('editorname')]||'')
  let included=0
  for(const [i,row] of rows.entries()){
    const name=nameOf(row),ed=editor(row)
    if(!name||hidden.test(ed)||/^(?:folder|root|rootparent)$/i.test(ed))continue
    let type=drawingFileType(name),filename=name
    if(!type&&/^(?:SCH|PCB|SCHLIB|PCBLIB)$/i.test(ed)&&!name.includes('.')){
      filename+='.'+ed;type=drawingFileType(filename)
    }
    if(!type)continue
    if(Number(row[col('size')])===0&&!/^(?:sch|pcb|archive)$/.test(type.kind))continue
    const path=[],seen=new Set()
    let parent=byID.get(row[col('parentid')]),skip=false
    while(parent&&!seen.has(parent)){
      seen.add(parent)
      ensure(seen.size<=80,'DDB 文件夹层级过深')
      if(hidden.test(editor(parent))){skip=true;break}
      if(/^folder$/i.test(editor(parent))&&!/^(?:documents|root|rootparent)$/i.test(nameOf(parent)))path.unshift(nameOf(parent))
      parent=byID.get(parent[col('parentid')])
    }
    if(skip)continue
    const length=Number(row[col('size')])||0
    add(path,filename,length,()=>{
      // Read only the requested non-deleted row. Cross-check its identity and the declared size.
      const [full]=items.getData({columns:[col('id'),col('data')],rowOffset:i,rowLimit:1})
      ensure(full&&full[col('id')]===row[col('id')],'DDB 行号与文档不一致')
      const data=full[col('data')]
      ensure(data&&data.length,'DDB 中只有引用，没有嵌入此文件。请从原工程目录打开图纸。')
      ensure(!length||data.length===length,'DDB 内部文件长度不符，未打开不完整的图纸')
      return data
    })
    included++
  }
  ensure(included,'DDB 中没有找到可读的图纸或元件库。文件系统工程请直接打开同目录的 SCH、PRJ 或 PCB。')
}
export async function indexEDA(blob,format,companions){
  const bytes=new Uint8Array(await blob.arrayBuffer())
  const {members,add}=directory()
  if(format==='ddb')indexDDB(bytes,add)
  else if(['prjpcb','prjsch','libpkg'].includes(format)){
    const docs=new Map((companions||[]).map(c=>[c.name.replace(/\\/g,'/').toLowerCase(),c]))
    const seen=new Set()
    for(const [,text] of decode(bytes).matchAll(/^\s*DocumentPath\s*=\s*([^\r\n]+)$/gim)){
      const path=text.trim().replace(/^"|"$/g,'').replace(/\\/g,'/').replace(/^(?:\.\/)+/,'')
      const key=path.toLowerCase(),name=path.split('/').at(-1)
      if(!drawingFileType(name)||seen.has(key))continue
      seen.add(key)
      const file=docs.get(key)
      const folders=path.split('/').slice(0,-1).filter(v=>v!=='.'&&v!=='..')
      add(folders,name,file?.blob?.size||0,async()=>new Uint8Array(await file.blob.arrayBuffer()),file?.blob?'':'请在访达中打开包含配套图纸的原工程，或单独打开此文件')
    }
    ensure(members.size,'这个工程没有列出可显示的图纸，请打开单独的 SchDoc 或 PcbDoc。')
  }else await libraryEntries(bytes,format,add)
  ensure(members.size,'文件中没有可预览的图纸')
  return {members,eda:true}
}
export async function extractEDA(index,path){
  const row=index.members.get(path)
  ensure(row?.supported,row?.reason||'文件不存在')
  const data=await row.load()
  ensure(data instanceof Uint8Array&&data.length>0&&data.length<=max,'文件为空或超出限制')
  const buffer=data.buffer.slice(data.byteOffset,data.byteOffset+data.byteLength)
  return {name:row.name,path,kind:row.kind,preview:['符号','封装'].includes(row.label),bytes:buffer}
}
