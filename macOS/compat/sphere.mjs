// Native Altium MODELTYPE=3. All incoming numeric positions are in mil,
// and the viewer's component group is in millimetres relative to the board.
// This pure function is inserted into the bundled offline Three.js viewer at build time.
export function sphereSurface(cx,cy,cz,radius){
  if(![cx,cy,cz,radius].every(x=>Number.isFinite(x)&&Math.abs(x)<1e6)||radius<=0)return null
  const segments=24,bands=16,vertices=[],normals=[],triangles=[]
  for(let j=0;j<=bands;j++){
    const phi=j*Math.PI/bands
    const polar=Math.sin(phi),nz=Math.cos(phi)
    for(let k=0;k<segments;k++){
      const lon=k*2*Math.PI/segments
      const nx=polar*Math.cos(lon),ny=polar*Math.sin(lon)
      vertices.push(cx+radius*nx,cy+radius*ny,cz+radius*nz)
      normals.push(nx,ny,nz)
      if(j===bands)continue
      const a=j*segments+k,b=j*segments+(k+1)%segments
      if(j!==0)triangles.push(a,a+segments,b)
      if(j!==bands-1)triangles.push(b,a+segments,b+segments)
    }
  }
  return {vertices,normals,triangles}
}
export function sphereCenter(x,y,height,standoff,radius,origin,thickness,bottom,mil){
  const z=Number.isFinite(height)?height:standoff+radius
  return [(x-origin.x)*mil,(y-origin.y)*mil,bottom?-thickness-z*mil:z*mil,radius*mil]
}
export function addSpheres(source){
  const previous='if(l!=="0"&&l!=="2"){r.unsupportedNativeBodies='
  const begin='if(l==="2"){let M=cn(c["MODEL.CYLINDER.RADIUS"])'
  if(!source.includes(previous)||!source.includes(begin)||!source.includes('Ie=class n extends w')||
     !source.includes('Ne=class extends we')||!source.includes('function N_(n,t,e,i,r){'))throw Error('Review 3D native body adapter')
  const code=[
    'if(l==="3"){',
    'const radius=cn(c["MODEL.SPHERE.RADIUS"]),center=o.position||{x:cn(c["MODEL.2D.X"],NaN),y:cn(c["MODEL.2D.Y"],NaN)};',
    'const xyz=sphereCenter(center.x,center.y,cn(c["MODEL.3D.DZ"],NaN),o.standoffMil??0,radius,i.origin,i.thickness,u,je);',
    'const shape=sphereSurface(...xyz);if(!shape){r.unsupportedNativeBodies=(r.unsupportedNativeBodies||0)+1;continue}',
    'm=new Ie;m.setAttribute("position",new Ne(shape.vertices,3));m.setAttribute("normal",new Ne(shape.normals,3));m.setIndex(shape.triangles);',
    'r.sphereBodies=(r.sphereBodies||0)+1;',
    '}else '
  ].join('')
  return source.replace('function N_(n,t,e,i,r){',()=>sphereSurface.toString()+'\n'+sphereCenter.toString()+'\nfunction N_(n,t,e,i,r){')
    .replace(previous,previous.replace('l!=="2"','l!=="2"&&l!=="3"')).replace(begin,()=>code+begin)
}

// Map the V9 power plane ID range independently of the user's layer name.
// Preserve the stack position and thickness without implying that a negative
// artwork layer is an ordinary signal layer. Never infer pads for an unknown ID.
export function addPlaneSupport(source){
  const changes=[
    ['t===16842751?"BOTTOM":t>=16777218','t===16842751?"BOTTOM":t>=16842753&&t<=16842768?"INTERNALPLANE"+(t-16842752):t>=16777218'],
    ['function a_(n,t){var u,f;let e=Cn(n),i=t.replace','function a_(n,t){if(!t||t.startsWith("INTERNALPLANE"))return null;var u,f;let e=Cn(n),i=t.replace'],
    ['let c=0;for(let m of i)m.zTop=c',[
      'if(i.some(m=>m.kind==="copper"&&!m.id))r.push("存在未识别的铜层，仅保留层叠厚度");',
      'if(i.some(m=>m.id?.startsWith("INTERNALPLANE")))r.push("内电层仅显示已解析图元，未还原负片与热焊盘");',
      'let c=0;for(let m of i)m.zTop=c'
    ].join('')],
    ['physical-stack-lazy-persist-20261020-v2','physical-stack-1.2-planes-sphere-v3'],
    ['20261020-performance-rollback','drawings-1.2-planes-sphere-v3']
  ]
  for(const [before,after] of changes){
    if(source.split(before).length!==2)throw Error('Review 3D stackup adapter: '+before.slice(0,40))
    source=source.replace(before,()=>after)
  }
  return source
}
