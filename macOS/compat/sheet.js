// Altium can omit SHEETSTYLE for the first standard (A4) and retain
// stale CUSTOMX / CUSTOMY values even while custom paper is turned off.
// Keep print geometry and the view area separate. This is a display
// projection only: original records and sheet dimensions are untouched.
const layouts=new WeakMap()
const isDimension=v=>Number.isFinite(v)&&v>0&&v<=1e6
const location={xKey:'LOCATION.X',yKey:'LOCATION.Y'}
const corner={xKey:'CORNER.X',yKey:'CORNER.Y'}
const features=new Set(['1','17','18','22','25','26','27','29','30'])
export const sheetLayout=document=>layouts.get(document)
export function sheetFrame(document,sheet,records,sizes){
  const raw=key=>sheet?.getCaseInsensitive(key)
  const custom=sheet?.getBoolean('USECUSTOMSHEET')===true
  const portrait=Number(raw('WORKSPACEORIENTATION')||0)!==0
  const cw=Number(raw('CUSTOMX')),ch=Number(raw('CUSTOMY'))
  const useDimensions=isDimension(cw)&&isDimension(ch)
  const style=Number(raw('SHEETSTYLE')||0)
  const supported=Number.isInteger(style)&&Array.isArray(sizes[style])
  const opaque=(custom&&!useDimensions)||(!custom&&!supported)
  const preset=supported?sizes[style]:sizes[0]
  let [width,height]=custom&&useDimensions||!supported&&useDimensions
    ?[cw,ch]:portrait?[preset[1],preset[0]]:preset
  if(!sheet){width=1000;height=800}
  const parser=globalThis.PowerTestAltium
  let left=0,bottom=0,right=0,top=0
  let unbounded=0
  function point(p){
    if(!p||!Number.isFinite(p.x)||!Number.isFinite(p.y))return
    if(Math.max(Math.abs(p.x),Math.abs(p.y))>1e6){unbounded++;return}
    left=Math.min(left,p.x);bottom=Math.min(bottom,p.y)
    right=Math.max(right,p.x);top=Math.max(top,p.y)
  }
  for(const r of records){
    const k=r.recordKind
    if(!features.has(k))continue
    // Do not count pins from other units or invisible library primitives.
    if(k!=='30'&&r.getNumber('OWNERINDEX')>=0&&k!=='1')continue
    if(k==='26'||k==='27'){
      for(const p of parser.getSchematicRecordPoints(r))point(p)
    }else{
      point(parser.getSchematicPoint(r,location))
      if(k==='30')point(parser.getSchematicPoint(r,corner))
    }
  }
  // Some third-party and older sheets only give custom coordinates.
  // Keep these if they fit content that would extend past the default.
  if(!custom&&raw('SHEETSTYLE')===undefined&&useDimensions&&
     (right>width||top>height)&&right<=cw&&top<=ch){
    width=cw;height=ch
  }
  const clip={minX:0,minY:0,maxX:width,maxY:height}
  let extended=false
  // Leave space for the end of a wire, the symbol body or the last
  // pixel of an embedded drawing. Ignore remote drafting artefacts
  // rather than turning a small circuit into a dot.
  const pad=Math.max(5,Math.min(35,Math.max(width,height)*.025))
  for(const [key,coordinate,direction] of [['minX',left,-1],['minY',bottom,-1],['maxX',right,1],['maxY',top,1]]){
    const spill=direction*(coordinate-clip[key])
    if(spill<=.001)continue
    if(spill>2*Math.max(width,height)&&!opaque){unbounded++;continue}
    clip[key]=coordinate+direction*pad
    extended=true
  }
  const note=opaque?'纸张规格无法识别，按可用尺寸和图元范围预览'
    :unbounded?'有图元远离图框，未纳入整页视图'
    :extended?'已扩大查看范围以显示图框外的内容':''
  if(document&&typeof document==='object')layouts.set(document,{
    x:clip.minX,y:clip.minY,width:clip.maxX-clip.minX,height:clip.maxY-clip.minY,
    paperWidth:width,paperHeight:height,readOnly:opaque,note
  })
  return [width,height,clip]
}


// Model parameters and pin connection metadata are not drawing labels.
// Empty comments must not be rendered as the literal field name "Comment".
// Keep these records in the document for lookup, editing and round trips.
export function modelProperty(record,parent){
  if(parent?.recordKind==='48')return true
  const name=record.getDecoded('NAME')?.toLowerCase()
  if(parent?.recordKind==='2'&&name==='hiddennetname')return true
  return parent?.recordKind==='1'&&name==='comment'&&!record.getDecoded('TEXT')&&!record.getBoolean('SHOWNAME')
}

// Bounds used for search and editor hit testing should follow the
// currently displayed unit. A component can own unused symbol bodies,
// invisible power pins and simulation metadata well outside this unit.
export function visibleComponentRecords(doc,component,items){
  const part=component.getNumber('CURRENTPARTID')??1
  const mode=component.getNumber('DISPLAYMODE')??0
  return items.filter(r=>{
    if(r===component)return true
    const kind=Number(r.recordKind)
    if(kind===41){
      if(modelProperty(r,doc.getParent(r)))return false
    }else if(!(kind>=2&&kind<=14||kind===28||kind===30||kind===34))return false
    if(r.getBoolean('ISHIDDEN')||kind===2&&(r.getNumber('PINCONGLOMERATE')&4))return false
    const owner=r.getNumber('OWNERPARTID')
    if(owner!=null&&owner<=0)return true
    if(owner!=null&&owner!==part)return false
    return (r.getNumber('OWNERPARTDISPLAYMODE')??0)===mode
  })
}
