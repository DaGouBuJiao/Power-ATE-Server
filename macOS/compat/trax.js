// Text PCB FILE 4 / 5 / 6. Units and type layouts credited in EDA-NOTICE.txt.
import {ensure,decode} from './common.js'
import {mil,layer,shape,Board} from './pcb.js'
const dosLayer=[0,1,2,3,4,5,16,17,18,6,7,29,28,34]
export function trax(bytes){
  const rows=decode(bytes).split(/\r\n?|\n/),header=rows[0].trim()
  const advanced=/PCB FILE 6/i.test(header),scale=advanced&&!/VERSION 1\./i.test(header)?1000:1
  const l=id=>layer(advanced?id:(dosLayer[id]??id),true)
  const board=new Board(advanced?'Protel PCB '+(header.split(/version/i)[1]?.trim()||'ASCII'):/FILE 4/.test(header)?'Protel Autotrax':'Protel Easytrax')
  const m=x=>mil(x/scale),net=n=>n>0?n-1:undefined
  let cursor=1,component,textCount=0,finished=false
  function read(){
    ensure(cursor<rows.length,'Protel 记录提前结束')
    return rows[cursor++].trim()
  }
  function nums(n){
    const a=read().split(/\s+/).map(Number)
    ensure(a.length>=n&&a.slice(0,n).every(Number.isFinite),'第 '+cursor+' 行 PCB 数据不完整')
    return a
  }
  function label(f,text,idx){
    const [x,y,h,rot,w,ly]=f
    board.add('Text',{X:m(x),Y:m(y),HEIGHT:m(h),ROTATION:(rot&3)*90,MIRROR:!!(rot&16),WIDTH:m(w),LAYER:l(ly),TEXT:text,COMPONENT:component,DESIGNATOR:idx===1,COMMENT:idx===2})
  }
  const pending=[],netlist=new Map()
  while(cursor<rows.length){
    const tag=read().toUpperCase()
    if(tag==='ENDPCB'){finished=true;break}
    if(tag==='ENDCOMP'){component=undefined;continue}
    if(tag==='COMP'){
      component=board.components.length;textCount=0
      if(advanced){
        const pattern=read(),v=nums(4)
        board.components.push({ID:component,PATTERN:pattern,LAYER:v[4]?'BOTTOM':'TOP',X:m(v[2]),Y:m(v[3]),ROTATION:v[11]||0,NAMEON:true,COMMENTON:false})
      }else{
        const des=read(),pattern=read(),comment=read(),value=nums(6),ref=nums(6),a=nums(2)
        board.components.push({ID:component,SOURCEDESIGNATOR:des,SOURCECOMMENT:comment,PATTERN:pattern,
          LAYER:ref[5]===8?'BOTTOM':'TOP',X:m(a[0]),Y:m(a[1]),NAMEON:a[2]!==0,COMMENTON:a[3]!==0})
        if(des)label(ref,des,1)
        if(comment)label(value,comment,2)
      }
      continue
    }
    if(tag==='NETDEF'){
      const name=read(),idx=board.nets.length
      board.nets.push({ID:idx,NAME:name})
      read()
      for(const [open,close] of [['(',')'],['{','}']]){
        if(rows[cursor]?.trim()!==open)continue
        read()
        while(cursor<rows.length){
          const key=read()
          if(key===close)break
          if(open==='(')netlist.set(key.toUpperCase(),idx)
        }
      }
      continue
    }
    if(!/^[CF][ATPSVF]$/.test(tag))continue
    const id=tag[0]==='C'?component:undefined,k=tag[1],offset=advanced?2:0
    const raw=nums(({A:6,T:6,P:8,S:6,V:4,F:5})[k]+offset),v=raw.slice(offset)
    const [x,y,a,b,c,d]=v,p={COMPONENT:id,X:m(x),Y:m(y)}
    if(k==='T'||k==='F'){
      board.add(k==='F'?'Fill':'Track',{COMPONENT:id,X1:p.X,Y1:p.Y,X2:m(a),Y2:m(b),LAYER:l(k==='F'?c:d),
        WIDTH:k==='T'?m(c):undefined,NET:advanced&&k==='T'?net(raw[9]):undefined})
    }
    if(k==='P'){
      const full=advanced&&raw.length>=19
      const fields={...p,NAME:read(),XSIZE:m(a),YSIZE:m(b),SHAPE:shape(c),HOLESIZE:m(full?raw[13]:d),
        LAYER:l(full?raw[15]:v[7]),ROTATION:full?raw[18]:0,PLATED:true}
      if(full)Object.assign(fields,{MIDXSIZE:m(raw[7]),MIDYSIZE:m(raw[8]),MIDSHAPE:shape(raw[9]),
        BOTTOMXSIZE:m(raw[10]),BOTTOMYSIZE:m(raw[11]),BOTTOMSHAPE:shape(raw[12]),NET:net(raw[16])})
      pending.push(fields)
    }
    if(k==='V')board.add('Via',{...p,LAYER:'MULTILAYER',DIAMETER:m(a),HOLESIZE:m(b),NET:advanced?net(raw[8]):undefined,STARTLAYER:'TOP',ENDLAYER:'BOTTOM'})
    if(k==='S'){
      const text=read()
      if(!advanced){label(v,text,0);continue}
      const role=id==null?0:++textCount
      if(role===1||role===2){
        const owner=board.components[id]
        owner[role===1?'SOURCEDESIGNATOR':'SOURCECOMMENT']=text
        if(!x&&!y){p.X=owner.X;p.Y=owner.Y}
      }
      board.add('Text',{...p,HEIGHT:m(a),ROTATION:b,MIRROR:!!c,LAYER:l(raw[8]),WIDTH:m(raw[13]||scale),TEXT:text,DESIGNATOR:role===1,COMMENT:role===2})
    }
    if(k==='A'){
      const draw=(sa,ea)=>board.add('Arc',{COMPONENT:id,'LOCATION.X':p.X,'LOCATION.Y':p.Y,RADIUS:m(a),STARTANGLE:sa,ENDANGLE:ea,WIDTH:m(advanced?d:c),LAYER:l(advanced?v[6]:d)})
      if(advanced)draw(b,c)
      else if(!(b&15)||(b&15)===15)draw(0,360)
      else for(let i=0;i<4;i++)if(b&(1<<i))draw(i*90,(i+1)*90)
    }
  }
  for(const pad of pending){
    const owner=board.components[pad.COMPONENT]
    if(owner&&pad.NET==null)pad.NET=netlist.get((owner.SOURCEDESIGNATOR+'-'+pad.NAME).toUpperCase())
    board.add('Pad',pad)
  }
  if(!finished)board.warnings.push('缺少 ENDPCB，文件可能未保存完整')
  return board.result()
}
