// A library member is a temporary preview, never a replacement for the library.
import {Binary,decode,encode,ensure,line,marker,props} from './common.js'
import {streams,frames,readFootprint,packedPin,readProperty,pcbStreams,join} from './compound.js'
import {binarySheet,asciiSheet,convertSheet,schHeader} from './schematic.js'

const wrapper=(bytes)=>join([encode('PT-VIEW\n'),bytes])
const skip=/^(?:library|fileversioninfo|models|classes|signalclasses|storage|fileheader|sectionkeys|layerkindmapping|componentlayerpairs|componentbodies6|uniqueidprimitiveinformation)$/i
const visible=new Set([2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,22,25,26,27,28,29,32,33,37,44])
const xyKeys=[['LOCATION.X','LOCATION.Y'],['CORNER.X','CORNER.Y']]
function positions(fields,fn){
  for(const [x,y] of xyKeys)if(x in fields||y in fields)fn(x,y)
  const count=Number(fields.LOCATIONCOUNT)||0
  ensure(count>=0&&count<=50000)
  for(let k=1;k<=count;k++)fn('X'+k,'Y'+k)
}
function symbolSheet(name,all,unit,header){
  const recs=all.filter(r=>visible.has(+r.RECORD)&&Number(r.OWNERPARTDISPLAYMODE||0)===0&&(!(r.OWNERPARTID>0)||+r.OWNERPARTID===unit)).map(r=>({...r}))
  ensure(recs.length,'符号没有可显示的二维数据')
  let minX=0,minY=0,maxX=0,maxY=0,points=0
  const touch=(x,y,rx,ry)=>{
    ensure(++points<=350000&&Number.isFinite(x+y+rx+ry),'符号坐标不正确')
    minX=Math.min(minX,x-rx);maxX=Math.max(maxX,x+rx);minY=Math.min(minY,y-ry);maxY=Math.max(maxY,y+ry)
  }
  for(const p of recs){
    const kind=+p.RECORD
    if([2,4,8,9,10,11,12,13,14,17,22,25,29].includes(kind)){
      p['LOCATION.X']??=0;p['LOCATION.Y']??=0
    }
    if([10,13,14,37].includes(kind)){p['CORNER.X']??=0;p['CORNER.Y']??=0}
    const radius=Math.abs(+p.RADIUS||0),pin=Math.abs(+p.PINLENGTH||0)
    positions(p,(a,b)=>touch(+(p[a]||0),+(p[b]||0),Math.max(radius,pin),Math.max(Math.abs(+p.SECONDARYRADIUS||radius),pin)))
  }
  const margin=60,dx=Math.round(margin-minX),dy=Math.round(margin-minY)
  const paper={USECUSTOMSHEET:'T',CUSTOMX:Math.max(150,Math.ceil(maxX+dx+margin)),CUSTOMY:Math.max(150,Math.ceil(maxY+dy+margin)),BORDERON:'F',TITLEBLOCKON:'F',AREACOLOR:16777215}
  for(const [k,v] of Object.entries(header))if(/^(?:FONTIDCOUNT|SIZE\d+|FONTNAME\d+|BOLD\d+|ITALIC\d+)$/.test(k))paper[k]=v
  const rows=[schHeader+'|MACPREVIEW=SYMBOL',line(31,paper),
    line(1,{LIBREFERENCE:name,'LOCATION.X':dx,'LOCATION.Y':dy,OWNERPARTID:-1,PARTCOUNT:2,CURRENTPARTID:1,DISPLAYMODECOUNT:1}),
    line(34,{OWNERINDEX:1,OWNERPARTID:-1,NAME:'Designator',TEXT:name,ISHIDDEN:'T','LOCATION.X':dx,'LOCATION.Y':dy})]
  for(const p of recs){
    positions(p,(x,y)=>{p[x]=Number(p[x]||0)+dx;p[y]=Number(p[y]||0)+dy})
    p.OWNERINDEX=1;p.OWNERPARTID=1
    const k=p.RECORD;delete p.RECORD;rows.push(line(k,p))
  }
  return wrapper(encode(rows.join('\r\n')+'\r\n'))
}
function addSymbols(add,shortName,all,header){
  const comp=all.find(p=>p.RECORD==='1')||{}
  const name=comp.LIBREFERENCE||shortName
  const count=Math.max(1,(Number(comp.PARTCOUNT)||2)-1)
  ensure(count<=256,'符号单元数量超出范围')
  for(let i=1;i<=count;i++){
    const display=count>1?name+' · '+i:name
    add([],display+'.SchDoc',0,()=>symbolSheet(display,all,i,header),'','符号')
  }
}
function oldSymbols(doc,add){
  for(const sym of doc.symbols){
    for(const [i,modes] of sym.units.entries()){
      const name=(sym.name||sym.aliases[0]||'Symbol')+(sym.units.length>1?' · '+(i+1):'')
      const list=modes[0],coords=[point(0,0)]
      function point(x,y){return {x,y}}
      for(const it of list){
        if(it.x!=null)coords.push(it)
        if(it.to)coords.push(it.to)
        for(const p of it.points||[])coords.push(p)
      }
      let left=0,right=0,top=0,bottom=0
      for(const p of coords){
        const r=Math.max(p.len||0,Math.abs(p.rx||0),Math.abs(p.ry||0))
        left=Math.min(left,p.x-r);right=Math.max(right,p.x+r);bottom=Math.min(bottom,p.y-r);top=Math.max(top,p.y+r)
      }
      const x=55-left,y=55-bottom
      add([],name+'.SchDoc',0,()=>wrapper(convertSheet({fonts:doc.fonts,symbols:[sym],custom:true,width:right-left+110,height:top-bottom+110,
        items:[{t:1,x,y,lib:sym.name,rot:0,unit:i+1,children:[{t:34,x,y,hidden:true,text:name}]}]}).bytes),'','符号')
    }
  }
}
async function unpack(raw,isModel=false){
  if(isModel&&marker(raw).startsWith('ISO-10303-21'))return raw
  if(raw[0]===208&&raw[1]===207)return raw
  if(raw[1]===208&&raw[2]===207)return raw.subarray(1)
  const start=raw[0]===0x78?0:raw[1]===0x78?1:-1
  ensure(start>=0,'此集成库的压缩格式暂不支持')
  const stream=new Blob([raw.subarray(start)]).stream().pipeThrough(new DecompressionStream('deflate')).getReader()
  let total=0;const chunks=[]
  try{
    while(true){const {value,done}=await stream.read();if(done)break
      ensure((total+=value.length)<=128*1024*1024,'内嵌库超过 128 MB');chunks.push(value)}
  }finally{await stream.cancel().catch(()=>{})}
  const bytes=join(chunks)
  if(isModel)ensure(/ISO-10303-21/i.test(marker(bytes)),'内嵌 STEP 数据不完整');else ensure(bytes[0]===208&&bytes[1]===207,'集成库内的数据不完整')
  return bytes
}
export async function libraryEntries(bytes,format,add){
  const head=marker(bytes)
  if(/^.?Protel for Windows - Schematic Library Editor Binary File/i.test(head))return oldSymbols(binarySheet(bytes,true),add)
  if(/^Protel for Windows - Schematic (?:Library Editor|Capture) Ascii/i.test(head))return oldSymbols(asciiSheet(bytes),add)
  if(/^\|HEADER=.*Schematic Library/i.test(head)){
    const data=decode(bytes).split(/\r\n?|\n/).filter(Boolean).map(props)
    let group=[]
    for(const record of data.slice(1)){
      if(record.RECORD==='1'&&group.length){addSymbols(add,'Symbol',group,data[0]);group=[]}
      if(group.length||record.RECORD==='1')group.push(record)
    }
    if(group.length)addSymbols(add,'Symbol',group,data[0])
    return
  }
  if(bytes[0]!==0xd0||bytes[1]!==0xcf)throw Error('未识别这个库的格式。请使用 Altium SchLib、PcbLib、IntLib 或 Protel 符号库。')
  const files=streams(bytes)
  if(format==='intlib'||[...files.keys()].some(p=>/^(?:SchLib|PcbLib)\/[^/]+$/i.test(p))){
    for(const [path,raw] of files){
      const match=/^(SchLib|PcbLib)\/([^/]+)$/i.exec(path)
      if(!match)continue
      const name=/\.(?:schlib|pcblib)$/i.test(match[2])?match[2]:match[2]+'.'+match[1]
      add([],name,raw.length,()=>unpack(raw),'',/^sch/i.test(match[1])?'符号库':'封装库')
    }
    return
  }
  const fh=files.get('FileHeader'),info=fh?marker(fh):''
  const isSch=/Schematic Library/i.test(info)||format==='schlib'
  const header=isSch&&fh?readProperty(fh.subarray(4)):Object.create(null)
  let failures=0,successes=0
  if(!isSch&&files.has('Library/Models/Data')){
    const models=frames(files.get('Library/Models/Data'))
    for(const [i,[,bytes]] of models.entries()){
      const data=files.get('Library/Models/'+i),info=readProperty(bytes)
      if(!data||!info.NAME||!/\.(step|stp)$/i.test(info.NAME))continue
      add(['三维模型'],info.NAME.split(/[\\/]/).pop(),0,()=>unpack(data,true),'','STEP')
      successes++
    }
  }
  for(const [path,data] of files){
    const m=/^([^/]+)\/Data$/i.exec(path)
    if(!m||skip.test(m[1]))continue
    try{
      if(isSch){
        const all=frames(data).map(([kind,b])=>kind===0?readProperty(b):packedPin(b))
        if(!all.some(p=>p.RECORD==='1'))continue
        addSymbols(add,m[1],all,header)
      }else{
        const r=new Binary(data),rawName=r.sub(r.u32()).str()
        if(!r.left)continue
        if(data[r.p]===12&&r.left>=5&&r.view.getUint32(r.p+1,true)+5===r.left&&files.has('Library/Models/Data'))continue
        const name=rawName||m[1]
        add([],name+'.PcbDoc',0,()=>{
          const {groups}=readFootprint(data)
          ensure(groups.size,'此封装没有可预览的二维图元')
          return wrapper(pcbStreams(groups))
        },'','封装')
      }
      successes++
    }catch{
      failures++
      add([],m[1]+(isSch?'.SchDoc':'.PcbDoc'),data.length,null,'库记录不完整或暂不支持')
    }
  }
  if(!successes&&!failures)throw Error('这个元件库未包含可显示的元件。')
}
