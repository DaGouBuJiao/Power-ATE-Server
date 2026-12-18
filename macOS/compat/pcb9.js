// Advanced PCB 2.x. See EDA-NOTICE.txt for the format research used here.
// Coordinates are MSW first, each word little endian. Attributes persist
// across sections; consuming a tag in the wrong place affects later records.
import {Binary,ensure,decode} from './common.js'
import {Board,layer,shape,mil} from './pcb.js'

const sizes=new Map()
for(const n of [0,1,2,4,7,13,16,20,21,22,29])sizes.set(n,2)
for(const n of [3,5,6,9,10,12,14,15,18,19,23,24,25,26,27,28])sizes.set(n,4)
const markers=new Set('M E a f p x th tv t+ t- tn v G X TH TV T+ T- TN F A V P D N ( ) { }'.split(' '))

class Stream extends Binary {
  fields=new Float64Array(256)
  align(){
    const remaining=4096-this.p%4096
    if((remaining&1)||remaining>1024||remaining>this.left)return
    for(let i=this.p;i<this.p+remaining;i+=2)if(this.b[i]||this.b[i+1]!==160)return
    this.skip(remaining)
  }
  word(){this.align();return this.u16()}
  words(n){for(let i=0;i<n;i++)this.word()}
  dim(){this.align();return (this.u16()*65536+this.u16())/1e4}
  string(){
    this.align()
    const n=this.u8()
    ensure(this.u8()===161,'Protel 2.x 字符串标记错误')
    const s=decode(this.take(n))
    this.skip(n%2)
    return s
  }
  number(){
    const n=Number(this.string().trim().replace(',','.'))
    ensure(Number.isFinite(n)&&Math.abs(n)<1e8,'Protel 2.x 角度无效')
    return n
  }
  tag(){
    this.align()
    const i=this.p,len=this.b[i]
    if(this.b[i+1]!==161||len<1||len>2||this.left<4)return ''
    const key=String.fromCharCode(...this.b.subarray(i+2,i+2+len))
    return markers.has(key)?key:''
  }
  consume(expected){
    ensure(this.tag()===expected,'Protel 2.x 区段不完整 · '+expected+' @ '+this.p)
    this.skip(4)
  }
  state(){
    this.align()
    while(this.b[this.p+1]===163){
      const id=this.u8(),size=sizes.get(id)
      ensure(size,'未知的 Protel 2.x 属性 '+id)
      this.skip(1)
      this.fields[id]=size===4?(this.u16()*65536+this.u16())/1e4:this.u16()
      this.align()
    }
    return this.fields
  }
}

export function advancedPCB(bytes){
  const r=new Stream(bytes),name=r.string().trim(),version=name.split(' ').pop()
  ensure(/^PCB FILE 9 VERSION 2\.(00|60|70)$/.test(name),'尚不能读取 '+name)
  const board=new Board('Protel PCB '+version),full=version==='2.70',stack=version!=='2.00'
  r.word()
  const header=Array.from({length:9},()=>r.u32())
  r.word()
  let owner,counts=Array(9).fill(0)
  const d=()=>mil(r.dim())
  const common=a=>({COMPONENT:owner,LAYER:layer(a[1],true),NET:a[2]?a[2]-1:undefined})
  function text(type){
    const a=r.state(),X=d(),Y=d(),ROTATION=r.number()
    for(let n=0;n<4;n++)r.dim()
    const TEXT=r.string()
    if(TEXT)board.add('Text',{...common(a),X,Y,ROTATION,TEXT,HEIGHT:mil(a[18]),WIDTH:mil(a[19]),MIRROR:!!a[20],
      DESIGNATOR:type==='des',COMMENT:type==='comment'})
    return TEXT
  }
  function primitive(kind){
    if(kind==='X')return text()
    const a=r.state(),base=common(a)
    if(kind==='A'){
      counts[4]++
      board.add('Arc',{...base,'LOCATION.X':d(),'LOCATION.Y':d(),RADIUS:d(),STARTANGLE:r.number(),ENDANGLE:r.number(),WIDTH:d()})
      r.word()
    }else if(kind==='F'){
      counts[7]++
      board.add('Fill',{...base,X1:d(),Y1:d(),X2:d(),Y2:d()})
    }else if(kind==='V'){
      counts[5]++
      board.add('Via',{...base,LAYER:'MULTILAYER',X:d(),Y:d(),DIAMETER:mil(a[5]),HOLESIZE:mil(a[6]),STARTLAYER:'TOP',ENDLAYER:'BOTTOM'})
      r.words(full?5:1)
    }else if(kind==='P'){
      counts[8]++
      const top=r.word(),mid=stack?r.word():top,bot=stack?r.word():top,ROTATION=full?r.number():0
      if(full)r.words(11)
      const dims=stack?a.slice(23,29):[a[9],a[10],a[9],a[10],a[9],a[10]]
      const simple=top===mid&&top===bot&&dims.every((n,i)=>n===dims[i%2])
      const [XSIZE,YSIZE,MIDXSIZE,MIDYSIZE,BOTTOMXSIZE,BOTTOMYSIZE]=Array.from(dims,mil)
      board.add('Pad',{...base,X:mil(a[14]),Y:mil(a[15]),NAME:r.string(),XSIZE,YSIZE,MIDXSIZE,MIDYSIZE,
        BOTTOMXSIZE,BOTTOMYSIZE,SHAPE:shape(top),MIDSHAPE:shape(mid),BOTTOMSHAPE:shape(bot),HOLESIZE:mil(a[12]),
        ROTATION,PADMODE:simple?0:1,PADSTACKMODE:simple?'SIMPLE':'TOPMIDDLEBOTTOM'})
    }else{
      counts[1]++
      const x=r.dim(),y=r.dim(),z=r.dim()
      let [x1,y1,x2,y2]=[x,y,z,0]
      if(kind==='TH'){y1=y2=z;x2=y}
      else if(kind==='TV'){x2=x;y2=z}
      else if(kind==='TN')y2=r.dim()
      else{x2=x+z;y2=y+(kind==='T+'?z:-z)}
      r.words(full?2:1)
      board.add('Track',{...base,X1:mil(x1),Y1:mil(y1),X2:mil(x2),Y2:mil(y2),WIDTH:mil(a[3])})
    }
  }
  function sections(list){
    for(const section of list.split(' ')){
      r.consume(section)
      const kind=section.toUpperCase()
      while(!r.tag())primitive(kind)
    }
  }
  while(r.tag()==='M'){
    ensure(board.components.length<100000,'板上元件过多')
    r.consume('M')
    const PATTERN=r.string()
    r.word()
    const X=d(),Y=d()
    for(let i=0;i<4;i++)r.dim()
    const LAYER=r.word()===1?'BOTTOM':'TOP'
    r.words(full?4:2)
    const ROTATION=full?r.number():0
    owner=board.components.length
    board.components.push({ID:owner,PATTERN,X,Y,LAYER,ROTATION,SOURCEDESIGNATOR:text('des'),SOURCECOMMENT:text('comment')})
    sections('a f p x th tv t+ t- tn v')
    r.consume('E')
  }
  owner=undefined
  counts[6]=board.components.length
  r.consume('G')
  if(r.tag()!=='X'){
    const base=common(r.state())
    r.words(6);r.dim();r.dim()
    const n=r.word();r.word()
    ensure(n>=2&&8*n<=r.left,'旧版覆铜边界不完整')
    let first,prev
    for(let j=0;j<=n;j++){
      const p=j===n?first:[mil(r.i32()/1e4),mil(r.i32()/1e4)]
      if(!first)first=p
      if(prev)board.add('Track',{...base,X1:prev[0],Y1:prev[1],X2:p[0],Y2:p[1],WIDTH:'1mil'})
      prev=p
    }
    board.warnings.push('旧版覆铜只显示首个多边形的外框和已有走线')
    while(r.left>=4&&r.tag()!=='X')r.skip(2)
  }
  sections('X TH TV T+ T- TN F A V P')
  while(r.tag()==='N'){
    r.consume('N')
    const NAME=r.string()
    r.dim();r.dim();r.words(2)
    r.consume('(')
    while(r.tag()!==')'){r.words(2);counts[2]++}
    r.consume(')');r.consume('{')
    while(r.tag()!=='}'){r.words(4);counts[0]++}
    r.consume('}');r.words(full?7:stack?4:0)
    ensure(board.nets.length<200000,'网络过多')
    board.nets.push({NAME,ID:board.nets.length})
  }
  counts[3]=board.nets.length
  r.consume('D')
  if(header.some(Boolean)&&header.some((h,i)=>h!==counts[i]))board.warnings.push('文件声明的图元数量与读出结果不一致')
  return board.result()
}

