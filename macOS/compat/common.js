// Read bounded, little-endian Protel/Altium streams. All projections are for display only.
export function ensure(ok, message='文件数据不完整或格式错误') { if(!ok) throw Error(message) }
const plain=new TextDecoder('latin1'), utf8=new TextDecoder('utf-8',{fatal:true})
const chinese=new TextDecoder('gb18030',{fatal:true}), utf16=new TextDecoder('utf-16le')
export function decode(b,ansi=false){
  if(b[0]===255&&b[1]===254)return utf16.decode(b.subarray(2))
  if(b[0]===254&&b[1]===255)return new TextDecoder('utf-16be').decode(b.subarray(2))
  if(!ansi)try{return utf8.decode(b)}catch{}
  try{return chinese.decode(b)}catch{return plain.decode(b)}
}
export const encode=s=>new TextEncoder().encode(s)
export function marker(b){return plain.decode(b.subarray(0,240)).replace(/^\u00ef\u00bb\u00bf/,'')}
export const field=s=>String(s??'').replace(/[\r\n|\u0000-\u001f]/g,' ').trim()
export class Binary {
  constructor(b,start=0,end=b.length){
    ensure(Number.isInteger(start)&&start>=0&&start<=end&&end<=b.length)
    this.b=b;this.p=start;this.end=end;this.view=new DataView(b.buffer,b.byteOffset,end)
  }
  get left(){return this.end-this.p}
  skip(n){ensure(Number.isInteger(n)&&n>=0&&n<=this.left,'在第 '+this.p+' 字节处数据不完整');this.p+=n}
  take(n){const p=this.p;this.skip(n);return this.b.subarray(p,this.p)}
  sub(n){const p=this.p;this.skip(n);return new Binary(this.b,p,p+n)}
  u8(){this.skip(1);return this.b[this.p-1]}
  i8(){this.skip(1);return this.view.getInt8(this.p-1)}
  u16(){this.skip(2);return this.view.getUint16(this.p-2,true)}
  i16(){this.skip(2);return this.view.getInt16(this.p-2,true)}
  u32(){this.skip(4);return this.view.getUint32(this.p-4,true)}
  i32(){this.skip(4);return this.view.getInt32(this.p-4,true)}
  f64(){this.skip(8);const v=this.view.getFloat64(this.p-8,true);ensure(Number.isFinite(v));return v}
  r6(){return real48(this.take(6),0)}
  str(n=this.u8()){return decode(this.take(n)).replace(/\0.*$/s,'')}
  big(){return this.str(this.u16())}
}
export function real48(b,i){
  ensure(i>=0&&i+6<=b.length)
  if(!b[i])return 0
  const m=(b[i+5]&127)+(b[i+4]+(b[i+3]+(b[i+2]+b[i+1]/256)/256)/256)/256
  return (b[i+5]&128?-1:1)*(1+m/128)*Math.pow(2,b[i]-129)
}
export function line(type,fields){
  let s='|RECORD='+type
  for(const key of Object.keys(fields)){
    const v=fields[key]
    if(v!=null&&v!==''&&!(typeof v==='number'&&!Number.isFinite(v)))
      s+='|'+key+'='+(typeof v==='boolean'?(v?'TRUE':'FALSE'):field(v))
  }
  return s
}
export function props(s){
  const out=Object.create(null)
  for(const pair of s.replace(/\0+$/g,'').split('|')){
    const i=pair.indexOf('=')
    if(i>0)out[pair.slice(0,i).trim().toUpperCase()]=pair.slice(i+1).trim()
  }
  return out
}
export function restricted(bytes,format,extra={}){
  ensure(bytes.length>0&&bytes.length<=256*1024*1024,'转换后的图纸过大，请分图打开')
  return {bytes,format,readOnly:true,...extra}
}
