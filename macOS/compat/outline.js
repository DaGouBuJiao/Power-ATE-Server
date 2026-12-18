// The old Protel board format may only contain a mechanical drawing. Use a closed
// contour for an explicitly marked 3D preview only. Never change the 2D geometry.
// Coalesce overlapping axis-aligned edges. Do not turn a gap into an
// extension: this pass only handles line intervals that already overlap.
function coalesce(edges){
  const lines=new Map(),result=[]
  for(const it of edges){
    const [a,b,width]=it
    const axis=a[0]===b[0]?0:a[1]===b[1]?1:-1
    if(axis<0){result.push(it);continue}
    const k=axis+' '+a[axis],j=1-axis
    if(!lines.has(k))lines.set(k,[])
    lines.get(k).push(a[j]<b[j]?[a,b,width,axis]:[b,a,width,axis])
  }
  for(const items of lines.values()){
    const j=1-items[0][3]
    let last=null
    for(const [a,b,w] of items.sort((l,r)=>l[0][j]-r[0][j])){
      if(last&&a[j]<last[1][j]){
        if(b[j]>last[1][j])last[1]=b
        last[2]=Math.min(last[2],w)
      }else{
        last=[a,b,w];result.push(last)
      }
    }
  }
  return result
}
// Accept only unambiguous ends already covered by each other's stroke.
// Never join different layers, use a rectangle in lieu of an outline,
// or substitute the estimated outline for the original data.
function connectOverlaps(graph,pos,widths){
  const ends=[...graph.keys()].filter(k=>graph.get(k).size===1)
  if(ends.length>1024)return
  const peers=new Map()
  for(const k of ends){
    const [x,y]=pos.get(k)
    let found
    for(const m of ends){
      if(k===m||graph.get(k).has(m))continue
      const [u,v]=pos.get(m)
      const tolerance=Math.min(5,widths.get(k)/2,widths.get(m)/2)
      if(Math.hypot(x-u,y-v)>tolerance)continue
      if(found){found=null;break}
      found=m
    }
    if(found)peers.set(k,found)
  }
  for(const [k,m] of peers)if(peers.get(m)===k){graph.get(k).add(m);graph.get(m).add(k)}
}
export class Outline {
  sets=new Map();anchors=[];count=0
  add(type,f){
    if(type==='Pad'&&this.anchors.length<32000)this.anchors.push([parseFloat(f.X),parseFloat(f.Y)])
    if(f.COMPONENT!=null||!/^MECHANICAL1$|^KEEPOUT$/.test(f.LAYER)||this.count>12000)return
    const edges=this.sets.get(f.LAYER)||[]
    this.sets.set(f.LAYER,edges)
    const put=(a,b)=>{
      if(Math.hypot(a[0]-b[0],a[1]-b[1])>.001){edges.push([a,b,Math.max(0,parseFloat(f.WIDTH)||0)]);this.count++}
    }
    if(type==='Track')put([parseFloat(f.X1),parseFloat(f.Y1)],[parseFloat(f.X2),parseFloat(f.Y2)])
    if(type==='Arc'){
      const x=parseFloat(f['LOCATION.X']),y=parseFloat(f['LOCATION.Y']),r=parseFloat(f.RADIUS)
      const span=((f.ENDANGLE-f.STARTANGLE)%360+360)%360||360,n=Math.ceil(span/7.5)
      const vertex=i=>{const a=(Number(f.STARTANGLE)+span*i/n)*Math.PI/180;return [x+r*Math.cos(a),y+r*Math.sin(a)]}
      for(let i=0;i<n;i++)put(vertex(i),vertex(i+1))
    }
  }
  preview(){
    if(this.count>12000||!this.anchors.length)return
    let best,score=0
    for(const [layer,edges] of this.sets){
      const graph=new Map(),pos=new Map(),widths=new Map()
      const key=p=>p.map(v=>Math.round(v*10)).join(',')
      const add=(k,p)=>{if(!graph.has(k))graph.set(k,new Set());graph.get(k).add(key(p));pos.set(key(p),p)}
      for(const [a,b,width] of coalesce(edges)){
        const k=key(a),m=key(b)
        if(k===m)continue
        widths.set(k,width);widths.set(m,width)
        add(k,b);add(m,a)
      }
      connectOverlaps(graph,pos,widths)
      const visited=new Set()
      for(const start of graph.keys()){
        if(visited.has(start)||graph.get(start).size!==2)continue
        let p=start,prev=null
        const chain=[]
        do{
          if(visited.has(p)||graph.get(p)?.size!==2)break
          visited.add(p);chain.push(pos.get(p))
          const next=[...graph.get(p)].find(k=>k!==prev)
          prev=p;p=next
        }while(p!==start)
        if(p!==start||chain.length<3||chain.length>5000)continue
        const area=Math.abs(chain.reduce((s,[x,y],i)=>{const b=chain[(i+1)%chain.length];return s+x*b[1]-y*b[0]},0))/2
        if(area<=score||area<400)continue
        const xs=chain.map(a=>a[0]),ys=chain.map(a=>a[1])
        const l=Math.min(...xs),r=Math.max(...xs),b=Math.min(...ys),t=Math.max(...ys)
        if(this.anchors.filter(([x,y])=>x>=l-2&&x<=r+2&&y>=b-2&&y<=t+2).length<this.anchors.length*.88)continue
        best={outline:chain.map(([x,y])=>({x,y})),label:'板框按'+(layer==='KEEPOUT'?'禁止布线层':'机械层 1')+'的线条轮廓估算，无元件实体'};score=area
      }
    }
    return best
  }
}
