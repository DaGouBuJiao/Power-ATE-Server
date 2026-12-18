// Dense silk artwork can be several thousand round-ended strokes. The
// combined contour of a whole layer is pathological for a single clipping
// and triangulation pass. Prepare local same-material batches instead.
// Every batch still clips to the saved board, holes, cutouts and mask openings.
// This is a visual representation. No merged area or DRC result is implied.
export function silkBatches(primitives,board,holes,mask,intersect,subtract){
  const painted=[]
  let batches=0
  // Even a handful of coincident arc strokes can make a union pathological.
  // Clip strokes independently, then extrude one same-material mesh per side.
  function bounds(polygons){
    let xmin=Infinity,ymin=Infinity,xmax=-Infinity,ymax=-Infinity
    for(const polygon of polygons)for(const ring of polygon)for(const [x,y] of ring){
      xmin=Math.min(xmin,x);xmax=Math.max(xmax,x)
      ymin=Math.min(ymin,y);ymax=Math.max(ymax,y)
    }
    return {xmin,ymin,xmax,ymax}
  }
  const index=(polygons=[])=>polygons.map(p=>({p,...bounds([p])}))
  const obstacles=[index(holes),index(mask)]
  for(const item of primitives){
    if(!item.length)continue
    let shapes=intersect(item,board)
    const box=bounds(shapes)
    for(const group of obstacles){
      if(!shapes.length)break
      const hits=[]
      for(const b of group)if(box.xmax>=b.xmin&&box.xmin<=b.xmax&&box.ymax>=b.ymin&&box.ymin<=b.ymax)hits.push(b.p)
      if(hits.length)shapes=subtract(shapes,hits)
    }
    for(const polygon of shapes)painted.push(polygon)
    batches++
  }
  return {painted,batches}
}
export function addSilkBatches(source){
  const edits=[
    ['function Bh(n,t,e,i){',silkBatches.toString()+'\nfunction Bh(n,t,e,i){'],
    ['if(ll(N)&&o_(Z)>5e4)',[
      'if((N==="TOPOVERLAY"||N==="BOTTOMOVERLAY")&&o_(Z)>6000){',
      'const batch=silkBatches(Z,y,W,J[N==="TOPOVERLAY"?"TOPSOLDER":"BOTTOMSOLDER"],gs,bn);',
      'j[N]=batch.painted;(i.silkBatches??={})[N]={groups:batch.batches,primitives:Z.length}',
      '}else if(ll(N)&&o_(Z)>15000)'
    ].join('')],
    ['Z=bn(j[P]||[],J[N+"SOLDER"]);Js(Z,','Z=i.silkBatches?.[P]?j[P]:bn(j[P]||[],J[N+"SOLDER"]);Js(Z,'],
    ['physical-stack-1.2-planes-sphere-v3','physical-stack-1.2-silk-v5']
  ]
  for(const [before,after] of edits){
    if(source.split(before).length!==2)throw Error('Review 3D silkscreen adapter: '+before)
    source=source.replace(before,()=>after)
  }
  return source
}
