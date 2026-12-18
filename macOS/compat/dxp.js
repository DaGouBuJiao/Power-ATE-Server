import {Binary,ensure} from './common.js'

// Early CFB writers sometimes stop at the final byte of the last stream.
// Extend only *unused* sector space. Require a complete FAT, directory,
// and exact declared length at EOF. Never replace missing payload bytes.
export function alignLegacySectors(b){
  const tail=b.length%512
  if(!tail)return b
  const error='OLE 扇区不完整或数据流长度异常'
  const ok=v=>ensure(v,error)
  ok(b.length>=1536&&b.length<=256*1024*1024)
  const v=new DataView(b.buffer,b.byteOffset,b.byteLength)
  const u16=p=>v.getUint16(p,true),u32=p=>v.getUint32(p,true)
  ok(u32(0)===0xe011cfd0&&u32(4)===0xe11ab1a1&&u16(26)===3&&u16(28)===0xfffe&&
     u16(30)===9&&u16(32)===6&&u32(56)===4096)
  const end=0xfffffffe,last=Math.floor(b.length/512)-1,used=new Uint8Array(last+1)
  function reserve(s,allowLast=false){
    ok(s<last||s===last&&allowLast)
    ok(!used[s]);used[s]=1
    return (s+1)*512
  }
  const fatCount=u32(44),extra=u32(72),fat=[],difat=[]
  ok(fatCount>0&&fatCount<=last&&extra<=last&&fatCount*128>last)
  for(let j=0;j<Math.min(fatCount,109);j++)fat.push(reserve(u32(76+j*4)))
  let nextSector=u32(68)
  for(let n=0;n<extra;n++){
    const p=reserve(nextSector)
    difat.push(nextSector)
    for(let j=0;j<127&&fat.length<fatCount;j++)fat.push(reserve(u32(p+4*j)))
    nextSector=u32(p+508)
  }
  ok(fat.length===fatCount&&(!extra||nextSector===end))
  const next=s=>u32(fat[s>>>7]+(s&127)*4)
  for(const p of fat)ok(next(p/512-1)===0xfffffffd)
  for(const d of difat)ok(next(d)===0xfffffffc)
  ok(next(last)===end)
  let match=false
  function chain(s,count,remaining){
    ok(count>0&&count<=last+1)
    for(let i=0;i<count;i++){
      reserve(s,remaining===tail&&i===count-1)
      if(s===last)match=true
      s=next(s)
    }
    ok(s===end)
  }
  if(u32(64))chain(u32(60),u32(64),0)
  let directory=u32(48),entries=0
  while(directory!==end){
    const p=reserve(directory)
    for(let i=p;i<p+512;i+=128){
      ok(++entries<=65536)
      const kind=b[i+66]
      if(kind!==2&&kind!==5)continue
      const length=u32(i+120)
      if(!length||kind===2&&length<4096)continue
      ok(length<=b.length)
      chain(u32(i+116),Math.ceil(length/512),length%512)
    }
    directory=next(directory)
  }
  ok(match)
  const out=new Uint8Array(b.length+512-tail)
  out.set(b)
  return out
}

// In DXP's original Board/Pads streams the geometry ends after the mask
// fields. The subsequent 110-byte revision has four unused zero bytes.
// Validate every block and keep all 106 source bytes and pad-stack data.
export function projectDXPPads(src,header){
  const message='旧版焊盘的记录数或子记录长度不一致'
  ensure(header?.length===4,message)
  const n=new Binary(header).u32()
  ensure(n>0&&n<=500000&&src.length>=n*131,message)
  const r=new Binary(src),offsets=[]
  for(let k=0;k<n;k++){
    ensure(r.u8()===2,message)
    for(let i=0;i<6;i++){
      const offset=r.p,length=r.u32()
      if(i===4){
        ensure(length===106||length>=110,message)
        if(length===106)offsets.push(offset)
      }
      r.skip(length)
    }
  }
  ensure(r.left===0,message)
  if(!offsets.length)return src
  ensure(offsets.length===n,message)
  const out=new Uint8Array(src.length+offsets.length*4)
  const view=new DataView(out.buffer)
  let from=0,shift=0
  for(const p of offsets){
    const end=p+4+106
    out.set(src.subarray(from,end),from+shift)
    view.setUint32(p+shift,110,true)
    shift+=4
    from=end
  }
  out.set(src.subarray(from),from+shift)
  return out
}
