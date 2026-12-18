import {alignLegacySectors,projectDXPPads} from './dxp.js'
import * as CFB from 'cfb'
import {Binary,ensure,encode,props,decode,marker,restricted} from './common.js'
export function join(arr){
  const size=arr.reduce((s,p)=>s+p.length,0)
  ensure(size<=256*1024*1024,'OLE 数据区过大')
  const out=new Uint8Array(size)
  let i=0
  for(const b of arr){out.set(b,i);i+=b.length}
  return out
}
export function u32(n){const b=new Uint8Array(4);new DataView(b.buffer).setUint32(0,n,true);return b}
export function property(txt){const data=encode(txt+'\0');return join([u32(data.length),data])}
export function streams(bytes){
  ensure(bytes.length>=512&&bytes[0]===0xd0&&bytes[1]===0xcf,'不是有效的 Altium OLE 文件')
  const db=CFB.read(bytes,{type:'array'}),out=new Map()
  ensure(db.FileIndex.length<=65536,'OLE 目录项过多')
  const root=db.FullPaths[0]
  let total=0
  for(const [i,r] of db.FileIndex.entries()){
    if(r.type!==2||!r.size)continue
    ensure((total+=r.size)<=bytes.length*2,'OLE 目录长度异常')
    const name=db.FullPaths[i].slice(root.length)
    ensure(name&&r.content?.length===r.size,'未能完整读取 '+name)
    out.set(name,r.content instanceof Uint8Array?r.content:Uint8Array.from(r.content))
  }
  return out
}
export function writeStreams(files){
  const db=CFB.utils.cfb_new()
  for(const [p,b] of files){
    ensure(p.split('/').every(s=>s&&s!=='.'&&s!=='..'&&s.length<=31))
    CFB.utils.cfb_add(db,p,b)
  }
  return new Uint8Array(CFB.write(db,{type:'array'}))
}
export function frames(bytes){
  const r=new Binary(bytes),out=[]
  while(r.left){
    const len=r.u32(),kind=len>>>24,n=len&0xffffff
    if(!n){if(!r.left)break;throw Error('空记录位于文件中间')}
    ensure(out.length<750000&&n<=r.left,'原理图记录越界')
    out.push([kind,r.take(n)])
  }
  return out
}
export function packedPin(bytes){
  const r=new Binary(bytes)
  ensure(r.u32()===2,'无法读取这个二进制符号记录')
  r.skip(1)
  const pin={RECORD:2,OWNERPARTID:r.i16(),OWNERPARTDISPLAYMODE:r.u8(),
    SYMBOL_INNEREDGE:r.u8(),SYMBOL_OUTEREDGE:r.u8(),SYMBOL_INSIDE:r.u8(),SYMBOL_OUTSIDE:r.u8(),
    DESCRIPTION:r.str(),FORMALTYPE:r.u8(),ELECTRICAL:r.u8(),PINCONGLOMERATE:r.u8(),PINLENGTH:r.i16(),
    'LOCATION.X':r.i16(),'LOCATION.Y':r.i16(),COLOR:r.u32(),NAME:r.str(),DESIGNATOR:r.str()}
  return pin
}
export function readProperty(b){
  // A single stream can hold both ANSI and %UTF8% versions of a key.
  const fields=Object.create(null)
  let p=0
  while(p<b.length){
    const bar=b.indexOf(124,p),end=bar<0?b.length:bar
    const item=b.subarray(p,end),eq=item.indexOf(61)
    if(eq>0){
      const key=decode(item.subarray(0,eq)).trim().toUpperCase()
      fields[key]=decode(item.subarray(eq+1)).replace(/\0+$/g,'').trim()
    }
    p=end+1
  }
  for(const k of Object.keys(fields))if(k.startsWith('%UTF8%'))fields[k.slice(6)]=fields[k]
  return fields
}
export const family={1:'Arcs6',2:'Pads6',3:'Vias6',4:'Tracks6',5:'Texts6',6:'Fills6',11:'Regions6',12:'ComponentBodies6'}
export function readFootprint(data){
  const r=new Binary(data),name=r.sub(r.u32()).str()
  const groups=new Map(),warnings=new Set()
  let n=0
  while(r.left){
    const pos=r.p,tag=r.u8(),key=family[tag]
    ensure(++n<=300000)
    if(!tag&&!r.left)break
    const blocks=tag===2?6:tag===5?2:1
    for(let i=0;i<blocks;i++)r.skip(r.u32())
    if(!key){warnings.add('部分非标准图元未显示');continue}
    if(!groups.has(key))groups.set(key,[])
    groups.get(key).push(data.subarray(pos,r.p))
  }
  return {groups,name,warnings}
}
export function pcbStreams(groups,board){
  const out=new Map()
  if(!groups.has('Board6'))groups.set('Board6',[property(board||'|KIND=Protel_Advanced_PCB|VERSION=5.00')])
  for(const [family,records] of groups){
    out.set(family+'/Header',u32(records.length))
    out.set(family+'/Data',join(records))
  }
  return writeStreams(out)
}
const families=/^(Board|Components|Nets|Classes|Rules|Polygons|Tracks|Vias|Pads|Arcs|Fills|Regions|Texts|WideStrings|ComponentBodies)(?:5|6)?\/(Header|Data)$/i

// Certain Board6 writers mix "|SELECTION=..." with "SELECTION=..." in the
// same Rules6 stream. Only accept a byte-exact, fully framed table and add
// the missing delimiter in a throwaway copy. No rules or other streams are dropped.
function ruleProjection(files){
  const src=files.get('Rules6/Data'),header=files.get('Rules6/Header')
  if(!src||!header||header.length!==4||!files.has('Board6/Data')||!files.has('Board6/Header'))return null
  const count=new Binary(header).u32(),r=new Binary(src),patches=[]
  ensure(count>0&&count<=100000&&src.length>=count*7,'规则表长度不正确')
  const prefix=encode('SELECTION=')
  for(let i=0;i<count;i++){
    r.skip(2)
    const length=r.u32(),offset=r.p,raw=r.take(length)
    ensure(length>1&&raw[length-1]===0,'规则记录缺少结束符')
    if(raw[0]===124)continue
    ensure(prefix.every((v,n)=>raw[n]===v)&&raw.indexOf(124)>prefix.length,'规则字段无法识别')
    patches.push(offset)
  }
  ensure(!r.left,'规则表与记录数量不一致')
  if(!patches.length)return null
  const result=new Uint8Array(src.length+patches.length),view=new DataView(result.buffer)
  let start=0,delta=0
  for(const offset of patches){
    result.set(src.subarray(start,offset),start+delta)
    const n=offset+delta
    view.setUint32(n-4,view.getUint32(n-4,true)+1,true)
    result[n]=124
    start=offset
    delta++
  }
  result.set(src.subarray(start),start+delta)
  return {result,delta}
}
export function compatibleRules(files){
  const recovery=ruleProjection(files)
  if(!recovery)return null
  const {result,delta}=recovery
  const patched=new Map(files)
  patched.set('Rules6/Data',result)
  return restricted(writeStreams(patched),'Altium PCB · 规则兼容',{warnings:['已兼容 '+delta+' 条省略首分隔符的规则，原文件未改动']})
}

export function oldPCB(bytes){
  const aligned=alignLegacySectors(bytes)
  const data=streams(aligned),out=new Map()
  const isBoard=data.has('Board6/Data')&&data.has('Board6/Header')
  if(isBoard||!['Board/Data','Board5/Data'].some(key=>data.has(key))){
    if(isBoard&&data.has('Rules6/Data')){
      const rules=compatibleRules(data)
      if(rules)return rules
    }
    if(aligned===bytes)return null
    if(!isBoard&&!data.has('FileHeader'))return null
    return restricted(aligned,isBoard?'Altium PCB':'Altium 原理图',{warnings:['已核对旧版文件末尾的数据长度，原文件未改动']})
  }
  let version=''
  for(const [path,value] of data){
    const match=families.exec(path)
    if(!match)continue
    const kind=match[1],key=kind+'6/'+match[2]
    if(!out.has(key)||path===key)out.set(key,value)
    if(/^Board/i.test(path))version=path.split('/')[0]
  }
  if(!out.has('Board6/Data')||version==='Board6'&&out.has('Board6/Header'))return null
  if(!out.has('Board6/Header'))out.set('Board6/Header',u32(1))
  const notes=[]
  if(out.has('Rules6/Data')){
    try{
      ensure(out.get('Rules6/Header')?.length===4,'规则表缺少数量')
      const recovered=ruleProjection(out)
      if(recovered)out.set('Rules6/Data',recovered.result)
    }catch{
      notes.push('旧版规则表不完整，仅显示能确认的阻焊开窗')
      out.delete('Rules6/Data');out.delete('Rules6/Header')
    }
  }
  if(data.has('Pads/Data')&&out.get('Pads6/Data')===data.get('Pads/Data')){
    const src=data.get('Pads/Data'),projected=projectDXPPads(src,data.get('Pads/Header'))
    if(projected!==src){
      out.set('Pads6/Data',projected)
      return restricted(writeStreams(out),'Protel DXP PCB',{warnings:[...notes,'旧版焊盘兼容预览，未加载独立模型']})
    }
  }
  return restricted(writeStreams(out),'Altium PCB 旧版',{warnings:[...notes,'旧版数据流兼容预览，未加载独立模型']})
}
