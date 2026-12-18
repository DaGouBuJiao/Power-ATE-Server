// The upstream parser and the PNG writer remain vendor code. Keep
// all resource limits, palette decoding and compatibility logic in bitmap.js.
// A vendor update must be reviewed if any of these boundaries move.
export function addSheetBitmaps(code){
  const start='function Vi(e){if(e.byteLength<54||e[0]!==66'
  const end='let P=new Uint8Array(13),$=new DataView(P.buffer);return $.setUint32(0,i)'
  const entry=code.indexOf(start),writer=code.indexOf(end,entry)
  if(entry<0||code.lastIndexOf(start)!==entry||writer<entry||writer-entry>2800)throw Error('Check schematic BMP / PNG boundary')
  const pixels='function Vi(e){let {width:i,height:u,rgba:y}=globalThis.PowerTestEDA.bitmapScanlines(e);'
  code=code.slice(0,entry)+pixels+code.slice(writer)
  const payload='let c=pa(s);if(c.byteLength<6||c[0]!==66||c[1]!==77)'
  if(code.split(payload).length!==2)throw Error('Check schematic picture decompression')
  code=code.replace(payload,()=>payload.replace('pa(s)','globalThis.PowerTestEDA.verifyPicturePayload(e,pa(s))'))
  const oldMatch='let n=ma(e.content),r=new Set(n);return t.flatMap((i,o)=>{let a=As(i.fileName),s=n.find(c=>r.has(c)&&As(c.name)===a)??n.find(c=>r.has(c));return s?(r.delete(s),[new ha({compressedBytes:s.compressedBytes,index:o,name:s.name,record:i,storage:e})]):[]})'
  const newMatch='return globalThis.PowerTestEDA.attachSheetImages(ma(e.content),t,(s,i,o)=>new ha({compressedBytes:s.compressedBytes,index:o,name:s.name,record:i,storage:e}))'
  if(code.split(oldMatch).length!==2)throw Error('Check image record matching')
  code=code.replace(oldMatch,()=>newMatch)
  const storage='ga((n=this.compoundFile)==null?void 0:n.getStream("/Storage"),this.records.filter(r=>r instanceof Sr))'
  const render='if(P){let $=P.getEnhancedMetafileBytes(),k;$&&(k=Gh($)),k===void 0&&(k=P.getDataUrl());let X="xMidYMid meet";'
  if(code.split(storage).length!==2||code.split(render).length!==2)throw Error('Check schematic image bindings')
  return code.replace(storage,()=> 'globalThis.PowerTestEDA.readSheetStorage(this,()=>'+storage+')')
    .replace(render,()=> 'let k=P&&globalThis.PowerTestEDA.sheetImageUrl(P,Gh);if(k){let X="xMidYMid meet";')
}
