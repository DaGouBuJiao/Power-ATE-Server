// Legacy Altium board tables contain every possible layer, including
// unused ones. Follow the reciprocal links from TOP to BOTTOM. A bad
// link, cycle or incomplete thickness must not fabricate a stack.
export function legacyLayerStack(fields){
  const distance=key=>{
    const match=/^\s*(\d+(?:\.\d*)?|\.\d+)\s*(mm|mil|um|µm)\s*$/i.exec(fields[key]||'')
    if(!match)return null
    const unit=match[2].toLowerCase(),v=Number(match[1])*(unit==='mil'?.0254:unit==='mm'?1:.001)
    return Number.isFinite(v)&&v>0&&v<=25.4?v:null
  }
  const number=key=>/^\d+$/.test(fields[key])?Number(fields[key]):-1
  const seen=new Set(),layers=[]
  const add=(id,name,kind,thicknessMm)=>layers.push({index:layers.length,id,name,kind,thicknessMm,source:'LAYER_NEXT'})
  function outer(side){
    const name=fields[side+'MATERIAL'],thickness=distance(side+'HEIGHT')
    if(number(side+'TYPE')===3&&thickness&&/^solder[\s_-]*(resist|mask)$/i.test(name))
      add(side+'SOLDER',name,'soldermask',thickness)
  }
  outer('TOP')
  let n=1,previous=0
  for(;;){
    if(seen.has(n))return null
    seen.add(n)
    const id=n===1?'TOP':n===32?'BOTTOM':n>=2&&n<=31?'MID-LAYER'+(n-1):
      n>=39&&n<=54?'INTERNALPLANE'+(n-38):null
    const key='LAYER'+n,name=fields[key+'NAME'],copper=distance(key+'COPTHICK')
    if(!id||!name||!copper||number(key+'PREV')!==previous)return null
    add(id,name,'copper',copper)
    const next=number(key+'NEXT')
    if(n===32){if(next!==0)return null;break}
    const gap=distance(key+'DIELHEIGHT')
    if(!gap||next<=0)return null
    add(null,fields[key+'DIELMATERIAL']||'','dielectric',gap)
    previous=n;n=next
  }
  outer('BOTTOM')
  if(layers.reduce((s,a)=>s+a.thicknessMm,0)>50)return null
  return layers
}
export function addLegacyStack(source){
  const changes=[
    ['function s_(n){let t=n.boardFields',legacyLayerStack.toString()+'\nfunction s_(n){let t=n.boardFields'],
    ['let r=[],o="stored-stack";if(!i.some(m=>m.id==="TOP")',[
       'let r=[],o="stored-stack";',
       'if(!e.length){const legacy=legacyLayerStack(t);if(legacy){i=legacy;o="legacy-linked-stack";',
       'r.push("按旧版文件记录显示层叠，板厚可能沿用设计软件默认值")}}',
       'if(!i.some(m=>m.id==="TOP")'
    ].join('')],
    // Suppress one face only if *all* its openings are unresolved. Drawing
    // solid green over every contact would misrepresent missing mask data.
    ['if(N.kind==="soldermask"){let P=bn(ft[N.id],J[N.id]);',[
       'if(N.kind==="soldermask"){',
       'if(!J[N.id].length&&F[N.id==="TOPSOLDER"?"top":"bottom"]>0){',
       '(i.hiddenUnresolvedMask??=[]).push(N.id==="TOPSOLDER"?"顶面":"底面");',
       'O.push({id:N.id,kind:"soldermask",hiddenForPreview:true,zBottom:N.zBottom,zTop:N.zTop,areaMm2:null,openingAreaMm2:null,unresolvedPadViaOpenings:F[N.id==="TOPSOLDER"?"top":"bottom"]});',
       'continue}',
       'let P=bn(ft[N.id],J[N.id]);'
    ].join('')],
    ['(F.top||F.bottom)&&p.push(', '(F.top||F.bottom)&&p.push(i.hiddenUnresolvedMask?.length?"无可确认的开窗，预览已隐藏"+i.hiddenUnresolvedMask.join("和")+"阻焊层":'],
    ['physical-stack-1.2-silk-v5','physical-stack-1.2.1-linked-v7']
  ]
  for(const [before,after] of changes){
    if(source.split(before).length!==2)throw Error('Review legacy stack adapter: '+before)
    source=source.replace(before,()=>after)
  }
  return source
}
