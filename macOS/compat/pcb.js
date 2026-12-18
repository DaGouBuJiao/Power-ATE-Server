// Protel PCB binary 3.x / 4.x -> temporary Altium ASCII in memory.
// Record layout references and MIT credits in EDA-NOTICE.txt.
import {Outline} from './outline.js'
import {Binary,ensure,real48,encode,decode,line,props,restricted} from './common.js'
export const mil=x=>Number.isFinite(x)?+(x.toFixed(5))+'mil':undefined
export const shape=n=>['','ROUND','RECTANGLE','OCTAGONAL','ROUNDEDRECTANGLE'][n]||'ROUND'
export function layer(id,old=false){
  const bottom=old?16:32
  if(id===1)return 'TOP'
  if(id>1&&id<bottom)return 'MID'+(id-1)
  if(id>=bottom&&id<=bottom+6)return ['BOTTOM','TOPOVERLAY','BOTTOMOVERLAY','TOPPASTE','BOTTOMPASTE','TOPSOLDER','BOTTOMSOLDER'][id-bottom]
  if(id>=bottom+7&&id<=(old?26:54))return 'PLANE'+(id-bottom-6)
  if(id>=(old?29:57)&&id<=(old?32:72))return 'MECHANICAL'+(id-(old?28:56))
  return ({[old?27:55]:'DRILLGUIDE',[old?28:56]:'KEEPOUT',[old?33:73]:'DRILLDRAWING',[old?34:74]:'MULTILAYER'})[id]||'LAYER'+id
}
export class Board {
  head={KIND:'Protel_Advanced_PCB',VERSION:'5.00'}
  components=[];nets=[];rows=[];warnings=[];count=0
  constructor(format){this.format=format;this.contour=new Outline()}
  add(type,fields){
    ensure(++this.count<=850000,'板图图元过多，无法一次显示')
    this.contour.add(type,fields)
    this.rows.push(line(type,fields))
  }
  result(){
    ensure(this.count>0,'这张板没有可显示的图元')
    const records=[line('Board',this.head),...this.nets.map(x=>line('Net',x)),...this.components.map(x=>line('Component',x)),...this.rows]
    return restricted(encode(records.join('\r\n')+'\r\n'),this.format,{warnings:[...new Set(this.warnings)],preview:this.contour.preview()})
  }
}
const minima={Components:315,Arcs:42,Pads:65,Vias:33,Tracks:34,Texts:297,Fills:36,Dimensions:55,Polygons:45}
function fixed(b){
  const v=new DataView(b.buffer,b.byteOffset,b.length)
  return {
    h:i=>v.getUint16(i,true),s:i=>v.getInt16(i,true),len:i=>mil(v.getInt32(i,true)/1e4),
    angle:i=>real48(b,i),str:i=>{const n=b[i];ensure(i+n+1<=b.length,'Protel 文本被截断');return decode(b.subarray(i+1,i+1+n)).replace(/\0.*$/s,'')}
  }
}
export function binaryBoard(bytes,version){
  const old=version===3, board=new Board('Protel PCB '+version+'.0'),sections=new Map()
  let pos=0
  for(let i=0;i<512;i++){
    const r=new Binary(bytes,pos),name=r.str()
    r.p=pos+256
    const size=r.u16(),count=r.u32(),next=r.u32(),end=next||bytes.length
    ensure(end>=r.p&&end<=bytes.length&&size*count<=end-r.p&&count<=850000,'Protel PCB 区段损坏 · '+name)
    ensure(!sections.has(name),'PCB 区段重复')
    sections.set(name,{size,count,reader:new Binary(bytes,r.p,end)})
    if(!next)break
    pos=next;ensure(i<511,'PCB 区段过多')
  }
  const compIDs=new Map(),netIDs=new Map()
  function each(name,fn){
    const part=sections.get(name)
    if(!part||!part.count)return
    const {size,count,reader:r}=part
    ensure(size>0&&size>=(minima[name]||0),'当前不支持这种 '+name+' 记录长度 '+size)
    for(let i=0;i<count;i++){
      const b=r.take(size)
      fn(b,fixed(b),i,r)
    }
  }
  const netId=n=>n<0?undefined:netIDs.get(n)??n
  each('Nets',(b,f,i,r)=>{
    const p=old?{NAME:f.str(27)}:props(r.str(f.h(2)))
    netIDs.set(old?f.h(4):i,i)
    board.nets.push({NAME:p.NAME||'Net '+(i+1),ID:i})
  })
  each('Components',(b,f,i)=>{
    compIDs.set(f.h(4),i)
    board.components.push({ID:i,LAYER:layer(b[2],old),X:f.len(39),Y:f.len(43),PATTERN:f.str(47),
      ROTATION:f.angle(309),NAMEON:b[303]!==0,COMMENTON:b[304]!==0})
  })
  const generated=new Set()
  for(const name of ['Tracks','Arcs','Pads','Vias','Fills','Texts']){
    each(name,(b,f,i)=>{
      const p=old&&!(name==='Fills'&&b.length>=41)?14:19
      const owner=f.s(p-6),c=owner<0?undefined:compIDs.get(owner)??owner
      const net=netId(f.s(4)),ly=layer(b[2],old),part=board.components[c]
      const common={LAYER:ly,NET:net,COMPONENT:c}
      const xy={X:f.len(p),Y:f.len(p+4)}
      if(name==='Arcs'||name==='Tracks'){
        const poly=f.s(p-8)
        if(poly>=0){generated.add(poly);common.POLYGON=poly}
        if(name==='Arcs')board.add('Arc',{...common,'LOCATION.X':xy.X,'LOCATION.Y':xy.Y,RADIUS:f.len(p+8),
          STARTANGLE:f.angle(p+12),ENDANGLE:f.angle(p+18),WIDTH:f.len(p+24)})
        else board.add('Track',{...common,X1:xy.X,Y1:xy.Y,X2:f.len(p+8),Y2:f.len(p+12),WIDTH:f.len(p+16)})
      }else if(name==='Pads'){
        const rot=old?58:79
        const same=(f.len(p+8)===f.len(p+16)&&f.len(p+16)===f.len(p+24)&&f.len(p+12)===f.len(p+20)&&f.len(p+20)===f.len(p+28)&&b[p+36]===b[p+37]&&b[p+36]===b[p+38])
        board.add('Pad',{...common,...xy,XSIZE:f.len(p+8),YSIZE:f.len(p+12),MIDXSIZE:f.len(p+16),MIDYSIZE:f.len(p+20),
          BOTTOMXSIZE:f.len(p+24),BOTTOMYSIZE:f.len(p+28),HOLESIZE:f.len(p+32),SHAPE:shape(b[p+36]),
          MIDSHAPE:shape(b[p+37]),BOTTOMSHAPE:shape(b[p+38]),NAME:f.str(p+39),ROTATION:f.angle(rot),
          PLATED:b[rot+6]!==0,PADMODE:same?0:1,PADSTACKMODE:same?'SIMPLE':'TOPMIDDLEBOTTOM'})
      }else if(name==='Vias'){
        const start=old?31:35
        board.add('Via',{...common,...xy,LAYER:'MULTILAYER',DIAMETER:f.len(p+8),HOLESIZE:f.len(p+12),
          STARTLAYER:layer(b[start],old),ENDLAYER:layer(b[start+1],old)})
      }else if(name==='Fills'){
        board.add('Fill',{...common,X1:xy.X,Y1:xy.Y,X2:f.len(p+8),Y2:f.len(p+12),ROTATION:f.angle(p+16)})
      }else{
        const text=f.str(p+21),comment=!!b[p+281],des=!!b[p+282]
        if(part&&comment)part.SOURCECOMMENT=text
        if(part&&des)part.SOURCEDESIGNATOR=text
        board.add('Text',{...common,...xy,HEIGHT:f.len(p+8),ROTATION:f.angle(p+14),MIRROR:!!b[p+20],TEXT:text,
          WIDTH:f.len(p+277),COMMENT:comment,DESIGNATOR:des})
      }
    })
  }
  each('Polygons',(b,f,i,r)=>{
    const count=f.h(43)+1,ly=layer(b[2],old)
    ensure(count<=r.left/33,'覆铜轮廓数据不完整')
    // Poured copper already exists as the actual hatched tracks and clearance arcs.
    // Do not fill the polygon envelope across isolation gaps.
    if(generated.has(i)||generated.has(f.h(4))){r.skip(33*count);return}
    let first,last
    for(let k=0;k<count;k++){
      const v=fixed(r.take(33)),point=[v.len(1),v.len(5)]
      if(!first)first=point
      if(last)board.add('Track',{LAYER:ly,X1:last[0],Y1:last[1],X2:point[0],Y2:point[1],WIDTH:'1mil'})
      last=point
    }
    if(last&&first)board.add('Track',{LAYER:ly,X1:last[0],Y1:last[1],X2:first[0],Y2:first[1],WIDTH:'1mil'})
    if(count)board.warnings.push('未铺铜的多边形仅显示轮廓')
  })
  each('Dimensions',(b,f)=>{
    board.add('Dimension',{LAYER:layer(b[2],old),X1:f.len(23),Y1:f.len(27),X2:f.len(31),Y2:f.len(35),
      HEIGHT:f.len(39),LINEWIDTH:f.len(43),TEXTHEIGHT:f.len(47),TEXTWIDTH:f.len(51)})
  })
  if(sections.get('Embeddeds')?.count)board.warnings.push('未显示嵌入附件')
  return board.result()
}
