// Pure geometry cache for one offline viewer. Array identity is safe here:
// contours are immutable after clipping. No object survives by a strong
// reference to a source board, and no cached mesh is passed to the GPU.
export function addBoardCache(source){
  const pairs=[
    ['function cl(n,t){let e=Lh(n);return t.filter(i=>r_(e,Lh([i])))}',[
      'const macClipBounds=new WeakMap();',
      'function cl(n,t){if(!t.length||!n.length)return [];const e=Lh(n);',
      'let boxes=macClipBounds.get(t);if(!boxes){boxes=t.map(i=>Lh([i]));macClipBounds.set(t,boxes)}',
      'return t.filter((i,j)=>r_(e,boxes[j]))}'
    ].join('')],
    ['o("board-and-drills");',[
      'o("board-and-drills");',
      'const macThrough=M.filter(h=>h.span.touchesTop&&h.span.touchesBottom);',
      'function macLayerHoles(layer){const list=M.filter(h=>Nh(h,layer));',
      'if(list.length===macThrough.length&&list.every((a,k)=>a===macThrough[k]))return T;',
      'return Pn(list.map(h=>h.area))}',
      'function macSubstrate(layer){const h=macLayerHoles(layer);return h===T?x:bn(y,h)}'
    ].join('')],
    ['let W=P?Pn(M.filter(K=>Nh(K,P)).map(K=>K.area)):T,Z=', 'let W=P?macLayerHoles(P):T,Z='],
    ['Js(bn(y,Pn(M.filter(P=>Nh(P,N)).map(P=>P.area))),N.zBottom,','Js(macSubstrate(N),N.zBottom,'],
    ['function Js(n,t,e,i,r,o,c,l){','const macDielectrics=new WeakMap();function Js(n,t,e,i,r,o,c,l){'],
    ['let u=new fs(d_(n),{depth:e-t,bevelEnabled:!1,steps:1,curveSegments:12});u.translate(0,0,t);',[
      'let u;const repeated=l==="substrate"&&n.length===1&&n[0].length>64;',
      'const depth=Math.fround(e-t);let templates=repeated&&macDielectrics.get(n);',
      'if(templates&&templates.has(depth)){u=templates.get(depth).clone()}',
      'else{u=new fs(d_(n),{depth:e-t,bevelEnabled:!1,steps:1,curveSegments:12});',
      'if(repeated){if(!templates){templates=new Map();macDielectrics.set(n,templates)}',
      'if(templates.size<4)templates.set(depth,u.clone())}}',
      'u.translate(0,0,t);'
    ].join('')],
    ['physical-stack-1.2.1-linked-v7','physical-stack-1.2.1-layers-v9']
  ]
  for(const [a,b] of pairs){
    if(source.split(a).length!==2)throw Error('Review board cache: '+a)
    source=source.replace(a,()=>b)
  }
  return source
}
