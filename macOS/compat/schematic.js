// Protel for Windows 1.2–2.0 streams. Byte layout references in EDA-NOTICE.txt.
// Coordinates use tenths of an inch divided by ten (10 mil units), Y grows up.
import {Binary,ensure,encode,line,decode,real48,restricted} from './common.js'
const lengths=[0,14,17,14,12,8,9,13,19,29,23,26,24,15,19,19,18,11,22,9,9,9,9,9,16,12,8,8,29,10,16,0,13,13,13,13,13,14,13,0]
const names=[null,'Part','Pin','IEEE','Label','Bezier','Polyline','Polygon','Ellipse','Pie','RoundRectangle','EllipticalArc','Arc','Line','Rectangle','SheetSymbol','SheetEntry','PowerObject','Port','Probe','TestVector','Stimulus','NoERC','ErrorMarker','PCBLayout','NetLabel','Bus','Wire','TextFrame','Junction','Image',null,'SheetName','FileName','Designator','PartType','Field','BusEntry','SheetPartFileName','Template']
const point=(x,y)=>({x,y})
const rgb=n=>n&0xffffff
function primitiveList(r,depth=0,component=false){
  ensure(depth<24,'原理图子对象层级过深')
  const items=[]
  while(r.left){
    // Some schematic writers store the value, eight user fields, and a
    // sheet reference all as type 36. In this fixed set the last field
    // terminates the component, and the next byte belongs to its parent.
    if(component&&items.length===11&&items[0].t===34&&items.slice(1).every(p=>p.t===36)&&r.b[r.p]!==38){
      items[1].t=35
      items.pop()
      return items
    }
    const t=r.u8()
    if(t===255)return items
    if(t===38&&depth){r.skip(13);r.str();return items}
    ensure(names[t]!=null,'尚未支持 Protel 原理图对象 '+t+'（偏移 '+(r.p-1)+'）')
    ensure(items.length<220000,'原理图记录过多')
    const b=r.take(lengths[t]),view=new DataView(b.buffer,b.byteOffset,b.length)
    const i=n=>view.getInt16(n,true),c=n=>rgb(view.getUint32(n,true)),f=n=>real48(b,n)
    const at=(n=0)=>point(i(n),i(n+2)),fromTo=()=>({...at(),to:at(4)})
    const put=fields=>items.push({t,...fields})
    const points=n=>{
      const count=i(n)
      ensure(count>=0&&count<=r.left/4,'折线顶点数据不完整')
      return Array.from({length:count},()=>point(r.i16(),r.i16()))
    }
    switch(t){
      case 1:put({...at(),mode:b[4],mirror:!!b[5],rot:b[6],unit:b[8],showPins:b[13],lib:r.str(),footprint:r.str(),children:primitiveList(r,depth+1,true)});break
      case 2:put({...at(8),dot:b[0],clock:b[1],electrical:b[2],hidden:!!b[3],showName:b[4],showNumber:b[5],len:b[6],rot:b[12],color:c(13),name:r.str(),number:r.str()});break
      case 3:put({...at(1),symbol:b[0],size:i(5),rot:b[7],width:b[8],color:c(9)});break
      case 4:case 25:case 32:case 33:case 34:case 35:case 36:case 38:
        put({...at(),rot:b[4],color:c(5),font:i(9),hidden:!!b[12],text:r.str()});break
      case 5:case 26:case 27:put({width:b[0],color:c(1),points:points(6)});break
      case 6:put({width:b[0],style:b[1],color:c(2),points:points(7)});break
      case 7:put({width:b[0],color:c(1),fill:c(5),solid:!!b[9],points:points(11)});break
      case 8:put({...at(),rx:i(4),ry:i(6),width:b[8],color:c(9),fill:c(13),solid:!!b[17]});break
      case 9:put({...at(),rx:i(4),width:b[6],sa:f(7),ea:f(13),color:c(19),fill:c(23),solid:!!b[27]});break
      case 10:put({...fromTo(),rx:i(8),ry:i(10),width:b[12],color:c(13),fill:c(17),solid:!!b[22]});break
      case 11:put({...at(),rx:i(4),ry:i(6),width:b[8],sa:f(9),ea:f(15),color:c(21)});break
      case 12:put({...at(),rx:i(4),width:b[6],sa:f(7),ea:f(13),color:c(19)});break
      case 13:put({...fromTo(),width:b[8],style:b[9],color:c(10)});break
      case 14:put({...fromTo(),width:b[8],color:c(9),fill:c(13),solid:!!b[18]});break
      case 15:put({...at(),sx:i(4),sy:i(6),width:b[8],color:c(9),fill:c(13),solid:true,children:primitiveList(r,depth+1)});break
      case 16:put({io:b[0],style:b[1],side:b[2],pos:i(3),color:c(5),fill:c(9),ink:c(13),text:r.str()});break
      case 17:put({...at(1),style:b[0],rot:b[5],color:c(6),text:r.str()});break
      case 18:put({...at(5),style:b[0],io:b[1],align:b[2],len:i(3),color:c(9),fill:c(13),ink:c(17),text:r.str()});break
      case 19:case 20:case 21:put({...at(),color:c(4),text:r.str()});break
      case 22:case 23:put({...at(),color:c(4)});break
      case 24:put({...at(7),color:c(11)});break
      case 28:put({...fromTo(),width:b[8],color:c(9),fill:c(13),ink:c(17),font:i(21),text:r.big()});r.skip(1);break
      case 29:put({...at(),size:b[4],color:c(5)});break
      case 30:put({...fromTo(),width:b[8],color:c(9),text:r.str()});break
      case 37:put({...fromTo(),width:b[8],color:c(9)});break
      case 39:put({name:r.str(),children:primitiveList(r,depth+1)});break
    }
  }
  throw Error('原理图对象列表未结束')
}
function strings(r,count){
  ensure(count>=0&&count<=r.left&&count<=32767)
  return Array.from({length:count},()=>r.str())
}
function body(r,aliases){
  const name=r.str(),description=r.str(),footprints=strings(r,4),fields=strings(r,8),ref=r.str(),source=r.str()
  const count=r.u16(),units=[]
  ensure(count<=2048,'符号单元过多')
  for(let j=0;j<count;j++){
    r.skip(4)
    units.push([primitiveList(r),primitiveList(r),primitiveList(r)])
  }
  return {name:aliases[0]||name,aliases:[name,...aliases].filter(Boolean),description,footprints,fields,ref,source,units}
}
export function binarySheet(bytes,library=false){
  const r=new Binary(bytes),header=r.str()
  ensure(/Schematic (Capture|Library Editor) Binary/i.test(header),'不是 Protel 原理图或符号库')
  r.skip(4)
  if(library){r.str();r.skip(11)}
  const fonts=[],symbols=[],fc=r.u16()
  ensure(fc<=4096,'字体数量超出限制')
  for(let i=0;i<fc;i++){
    const size=r.u16();r.skip(2)
    const flags=r.take(4)
    fonts.push({size,name:r.str(),italic:flags[1],bold:flags[2]})
  }
  const count=r.u16(),used=new Set()
  for(let i=0;i<count;i++){
    const start=library?r.u32():0
    const aliases=strings(r,r.u16())
    if(library){ensure(start>0&&start<bytes.length,'符号库目录损坏');if(used.has(start))continue;used.add(start)}
    symbols.push(body(library?new Binary(bytes,start):r,aliases))
  }
  if(library)return {fonts,symbols}
  const labels=strings(r,8)
  const page=r.i16(),total=r.i16()
  r.skip(4)
  const style=r.u8()
  r.skip(11)
  const titleType=r.u8();r.skip(1)
  const portrait=r.u8(),border=r.u8(),title=r.u8()
  r.skip(14)
  const width=r.i16(),height=r.i16(),custom=r.u8(),items=primitiveList(r)
  return {fonts,symbols,items,labels,page,total,style,portrait,border,title,titleType,width,height,custom}
}

function textItem(type,nums,q){
  const [x,y,a,b,c,d,e,g,h,j,k]=nums
  const last=q[q.length-1]||''
  const t=names.indexOf(type),pt={t,x,y}
  if(t<=0||!Number.isFinite(y))return
  const pairs=n=>{
    const list=[]
    for(let i=n;i+1<nums.length&&list.length<nums[n-1];i+=2)list.push(point(nums[i],nums[i+1]))
    return list
  }
  switch(t){
    case 1:return {...pt,rot:a,mirror:!!b,unit:e||1,mode:c||0,lib:q.at(-2)||'',footprint:last,children:[]}
    case 2:return {t,x:g,y:h,rot:j,dot:x,clock:y,electrical:a,hidden:!!b,showName:c,showNumber:d,len:e,color:k??0,name:q.at(-2)||'',number:last}
    case 4:case 25:case 32:case 33:case 34:case 35:case 36:return {...pt,rot:a,color:b,font:c,hidden:!!e,text:last}
    case 5:case 26:case 27:return {t,width:x,color:y,points:pairs(4)}
    case 6:return {t,width:x,style:y,color:a,points:pairs(5)}
    case 7:return {t,width:x,color:y,fill:a,solid:!!b,points:pairs(6)}
    case 8:return {...pt,rx:a,ry:b,width:c,color:d,fill:e,solid:!!g}
    case 10:case 14:return {...pt,to:point(a,b),width:c,color:d,fill:e,solid:!!g}
    case 11:return {...pt,rx:a,ry:b,width:c,sa:d,ea:e,color:g}
    case 12:return {...pt,rx:a,width:b,sa:c,ea:d,color:e}
    case 13:case 37:return {...pt,to:point(a,b),width:c,style:d,color:e}
    case 15:return {...pt,sx:a,sy:b,color:d,fill:e,children:[]}
    case 17:return {...pt,style:a,rot:b,color:c,text:last}
    case 18:return {...pt,style:a,io:b,len:c,color:d,fill:e,text:last}
    case 22:case 23:return {...pt,color:a}
    case 29:return {...pt,size:a,color:b}
    case 28:return {...pt,to:point(a,b),color:d,fill:e,text:last}
  }
}
export function asciiSheet(bytes){
  const lines=decode(bytes).replace(/^\uFEFF/,'').split(/\r\n|\n|\r/)
  const sheet={symbols:[],items:[],fonts:[],style:0,border:1,title:0,ascii:true}
  let area='',sym=null,unit=null,mode=0,placed=null,meta=false,header=[]
  for(const raw of lines){
    const row=raw.trim()
    if(!row)continue
    const q=Array.from(row.matchAll(/'((?:[^']|'')*)'|"([^"]*)"/g),m=>(m[1]??m[2]).replace(/''/g,"'"))
    const tokens=row.split(/['"]/)[0].trim().split(/\s+/)
    const type=tokens[0],nums=tokens.slice(1).map(Number)
    if(row==='Library'||row==='Sheet'||row==='[Font_Table]'){area=row;meta=area==='Sheet';continue}
    if(['EndLibrary','EndSheet','EndFont'].includes(row)){area='';continue}
    if(area==='Library'){
      if(type==='Component'){sym={name:'',units:[],aliases:[]};header=[];unit=null;continue}
      if(!sym)continue
      if(type==='EndComponent'){
        sym.aliases=header.filter(t=>t&&!/^\d+$/.test(t)&&!t.includes('?')).reverse().slice(0,16)
        sym.name=sym.aliases[0]||'Symbol '+(sheet.symbols.length+1)
        sym.ref=header.find(t=>t.includes('?'))||'U?'
        sheet.symbols.push(sym);sym=null;continue
      }
      if(type==='Part'){unit=[[],[],[]];sym.units.push(unit);mode=0;continue}
      if(type==='EndNormalPart'){mode=1;continue}
      if(type==='EndDeMorganPart'){mode=2;continue}
      if(type==='EndIEEEPart'||type==='EndPart'){unit=null;continue}
      if(!unit){if(!sym.units.length)header.push(q[0]||row);continue}
      const item=textItem(type,nums,q)
      if(item)unit[mode].push(item)
    }else if(area==='Sheet'){
      if(meta&&/^[-\d]/.test(row)){
        const info=tokens.map(Number)
        if(info.length>=14)Object.assign(sheet,{style:info[1],portrait:info[2],border:info[3],title:info[4],width:info[11],height:info[12],custom:info[13]})
        meta=false;continue
      }
      if(type==='EndPart'){placed=null;continue}
      const item=textItem(type,nums,q)
      if(!item)continue
      if([34,35,36].includes(item.t)&&placed)placed.children.push(item)
      else{placed=item.t===1?item:null;sheet.items.push(item)}
    }else if(area==='[Font_Table]'&&q.length)sheet.fonts.push({size:Number(type)||10,name:q[0]})
  }
  return sheet
}
const freeze=(n,lo,hi,fallback=0)=>Number.isFinite(n)&&n>=lo&&n<=hi?n:fallback
const sizes=[[1150,760],[1550,1110],[2230,1570],[3150,2230],[4460,3150],[950,750],[1500,1100],[2000,1500],[3200,2000],[4200,3200],[1100,850],[1700,1100],[990,790],[1540,990],[2060,1560],[3260,2060],[4280,3280]]
export const schHeader='|HEADER=Protel for Windows - Schematic Capture Ascii File Version 5.0'
export function convertSheet(doc,format=doc.ascii?'Protel SCH 文本':'Protel SCH 1.2–2.0'){
  const defs=new Map(),warnings=new Set()
  for(const s of doc.symbols)for(const name of [s.name,...s.aliases])if(name&&!defs.has(name.toUpperCase()))defs.set(name.toUpperCase(),s)
  const records=[''],fonts=doc.fonts.length?doc.fonts:[{name:'Times New Roman',size:10}]
  const paper={FONTIDCOUNT:fonts.length,USECUSTOMSHEET:'T',SHOWBORDER:doc.border?'T':'F',TITLEBLOCKON:doc.title?'T':'F',AREACOLOR:16777215}
  fonts.forEach((f,i)=>{const n=i+1;paper['SIZE'+n]=freeze(f.size,1,120,10);paper['FONTNAME'+n]=f.name||'Arial'
    if(f.italic)paper['ITALIC'+n]='T';if(f.bold)paper['BOLD'+n]='T'})
  let [w,h]=doc.custom&&doc.width>0&&doc.height>0?[doc.width,doc.height]:sizes[doc.style]||sizes[0]
  if(doc.portrait&&w>h)[w,h]=[h,w]
  let maxX=0,maxY=0,emitted=0,points=0
  const add=(type,p)=>{
    ensure(++emitted<=350000,'原理图图元过多')
    const id=records.length
    records.push(line(type,p))
    return id
  }
  function emit(item,owner,part,level=0){
    ensure(level<24,'符号嵌套过深')
    const t=item.t,rot=part?.rot&3||0,mirror=!!part?.mirror
    function project(p){
      let x=p.x,y=p.y
      if(mirror)x=-x
      if(rot===1)[x,y]=[-y,x]
      if(rot===2)[x,y]=[-x,-y]
      if(rot===3)[x,y]=[y,-x]
      x+=part?.x||0;y+=part?.y||0
      ensure(Number.isFinite(x)&&Number.isFinite(y)&&Math.abs(x)<1e6&&Math.abs(y)<1e6,'原理图坐标不完整')
      if(!item.hidden){maxX=Math.max(maxX,x);maxY=Math.max(maxY,y)}
      return {x,y}
    }
    const p={OWNERINDEX:owner,OWNERPARTID:part?1:-1,COLOR:item.color,AREACOLOR:item.fill,
      TEXTCOLOR:item.ink,LINEWIDTH:item.width,LINESTYLE:item.style,ISSOLID:item.solid?'T':undefined}
    if(item.x!=null){
      const at=project(item)
      p['LOCATION.X']=at.x;p['LOCATION.Y']=at.y
    }
    if(item.to){
      const to=project(item.to)
      p['CORNER.X']=to.x;p['CORNER.Y']=to.y
    }
    if(item.points){
      ensure((points+=item.points.length)<=1200000,'原理图折线过多')
      p.LOCATIONCOUNT=item.points.length
      item.points.forEach((a,i)=>{const v=project(a);p['X'+(i+1)]=v.x;p['Y'+(i+1)]=v.y})
    }
    if(item.rot!=null)p.ORIENTATION=((mirror?2-item.rot:item.rot)+rot)&3
    if(item.hidden)p.ISHIDDEN='T'
    if(item.text!=null){p.TEXT=item.text;p.FONTID=freeze(item.font,1,fonts.length,1)}
    if(t===1){
      const s=defs.get((item.lib||'').toUpperCase())
      const id=add(1,{...p,LIBREFERENCE:item.lib,PARTCOUNT:2,CURRENTPARTID:1,DISPLAYMODECOUNT:1,
        COMPONENTDESCRIPTION:s?.description,ISMIRRORED:item.mirror?'T':'F',FOOTPRINT:item.footprint})
      const unit=s?.units[Math.max(0,(item.unit||1)-1)]
      const drawing=unit?.[item.mode]?.length?unit[item.mode]:unit?.[0]
      if(!drawing?.length)warnings.add('部分元件缺少内嵌符号')
      for(const a of drawing||[])emit(a,id,item,level+1)
      for(const a of item.children||[])emit(a,id,null,level+1)
      return
    }
    if(t===2){
      p.PINCONGLOMERATE=(p.ORIENTATION||0)|(item.hidden&&!part?.showPins?4:0)|(item.showName?8:0)|(item.showNumber?16:0)
      if(part?.showPins)delete p.ISHIDDEN
      p.PINLENGTH=item.len;p.ELECTRICAL=item.electrical;p.NAME=item.name;p.DESIGNATOR=item.number
      if(item.dot)p.SYMBOLOUTEREDGE=1
      if(item.clock)p.SYMBOLINNEREDGE=3
    }
    if([8,9,10,11,12].includes(t)){
      const swap=(rot%2===1&&item.ry!=null)
      p.RADIUS=swap?item.ry:item.rx;p.SECONDARYRADIUS=(swap?item.rx:item.ry)??item.rx
      p.CORNERRADIUSX=p.RADIUS;p.CORNERRADIUSY=p.SECONDARYRADIUS
      if(item.sa!=null){
        const angle=x=>((x+rot*90)%360+360)%360
        p.STARTANGLE=angle(mirror?180-item.ea:item.sa)
        p.ENDANGLE=angle(mirror?180-item.sa:item.ea)
        if(Math.abs(item.ea-item.sa)>=359.999){p.STARTANGLE=0;p.ENDANGLE=360}
      }
    }
    if(t===15){
      const id=add(t,{...p,XSIZE:item.sx,YSIZE:item.sy})
      for(const a of item.children||[])emit(a,id,null,level+1)
      return
    }
    if(t===16)Object.assign(p,{NAME:item.text,SIDE:item.side,IOTYPE:item.io,DISTANCEFROMTOP:item.pos,STYLE:item.style})
    if(t===17){p.STYLE=item.style;p.SHOWNETNAME=/^(?:GND|VSS|AGND|DGND)$/i.test(item.text)&&item.style>=4?'F':'T'}
    if(t===18)Object.assign(p,{NAME:item.text,STYLE:item.style,IOTYPE:item.io,WIDTH:item.len,ALIGNMENT:item.align})
    if(t===29)p.SIZE=item.size
    if(t===34)p.NAME='Designator'
    if(t===35){if(!item.text)return;p.NAME='Comment'}
    if(t===36||t===38){if(item.hidden||!item.text||item.text==='*')return;p.NAME='Field'}
    if(t===39){for(const child of item.children)emit(child,owner,null,level+1);return}
    if(t===3&&item.symbol===1){
      // IEEE inversion bubble, positioned at a pin end.
      const size=Math.max(1,Math.abs(item.size)/2)
      add(8,{...p,RADIUS:size,SECONDARYRADIUS:size});return
    }
    if([3,19,20,21,23,24,30].includes(t)){
      if(t===30)warnings.add('未加载外部图片')
      else warnings.add('部分辅助标记未显示')
      return
    }
    if(t===9)warnings.add('扇形以圆弧显示')
    add(t===35||t===36||t===38?41:t===9?12:t,p)
  }
  for(const item of doc.items)emit(item)
  ensure(emitted,'原理图没有可显示的记录')
  paper.CUSTOMX=Math.max(w,maxX+15);paper.CUSTOMY=Math.max(h,maxY+15)
  records[0]=line(31,paper)
  return restricted(encode([schHeader+'|WEIGHT='+records.length,...records].join('\r\n')+'\r\n'),format,{warnings:[...warnings]})
}
