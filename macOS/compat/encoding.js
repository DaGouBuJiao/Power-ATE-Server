// Early ANSI documents can contain local CP936 strings. Only try Chinese
// decoding on human-readable fields without their own Unicode companion.
// Do not change source bytes, and keep this fallback out of the edit path.
const utf=new TextDecoder('utf-8',{fatal:true})
const gb=new TextDecoder('gb18030',{fatal:true})
const han=/[\u3400-\u9fff]/
const translated=new WeakSet()
export function correctANSI(raw,items,Field){
 let changed=false
 for(let i=0;i<items.length;i++){
  const f=items[i]
  if(f.type!=='field'||!/^(?:TEXT|COMMENT|NAME|DESIGNATOR|PATTERN|FOOTPRINT|LIBREFERENCE|DESCRIPTION|COMPONENTDESCRIPTION|MODELNAME|SOURCEDESIGNATOR|SOURCECOMMENT|SOURCELIBREFERENCE|NETNAME)$/i.test(f.key))continue
  if(!/[\u0080-\uffff]/.test(f.value))continue
  const key=f.key.toUpperCase()
  if(items.some(p=>p.key?.toUpperCase()==='%UTF8%'+key||p.key?.toUpperCase()==='UNICODE__'+key))continue
  const data=raw[i].subarray(raw[i].indexOf(61)+1)
  let value
  try{
   value=utf.decode(data)
   if(!han.test(value))continue
  }catch{
   // Isolated Western µ, °, Ω or accented text should retain its code page.
   if(!/[\u0080-\uffff]{4}/.test(f.value))continue
   try{value=gb.decode(data)}catch{continue}
   if(!/[\u3400-\u9fff]{2}/.test(value))continue
  }
  if(/[\0|]/.test(value))continue
  items[i]=new Field({key:f.key,value:value.replace(/[\r\n]/g,'')})
  changed=true
 }
 return changed
}
export function markANSI(record){translated.add(record)}
export function hasANSI(records){return records.some(record=>translated.has(record))}

