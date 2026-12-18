// Convert the BMP previews in Altium's Storage stream to top-down RGBA
// scanlines for the existing PNG writer. All input views remain read-only.
// See the Microsoft BITMAPINFOHEADER, BITMAPV4HEADER and Bitmap Compression
// specifications. Indexed pixels are stored most significant bits first.
import {ensure} from './common.js'
const maxPixels = 16 * 1024 * 1024
const indexed = (byte,index,depth) =>
  (byte >>> (8-depth-(index*depth%8))) & ((1<<depth)-1)

// Coordinates here are in the source's bottom-up order. For compressed
// images, unpainted pixels (including deltas) have palette index zero.
function readRuns(data,width,height,bits) {
  const indices=new Uint8Array(width*height)
  let pos=0,x=0,y=0
  while(pos+2<=data.length){
    const length=data[pos++], op=data[pos++]
    if(!length&&op===1)return indices
    ensure(y<height,'位图压缩行超出范围')
    if(!length&&op===0){x=0;y++;continue}
    if(!length&&op===2){
      ensure(pos+2<=data.length,'位图偏移记录不完整')
      x+=data[pos++];y+=data[pos++]
      ensure(x<=width&&y<height,'位图偏移超出范围')
      continue
    }
    const count=length||op
    ensure(x+count<=width,'位图游程超过行宽')
    const start=y*width+x
    if(length){
      if(bits===8)indices.fill(op,start,start+count)
      else for(let k=0;k<count;k++)indices[start+k]=indexed(op,k,4)
    }else{
      // Absolute-mode bytes are padded to a 16-bit boundary.
      const size=Math.ceil(count*bits/8),padded=size+(size&1)
      ensure(pos+padded<=data.length,'位图原始游程不完整')
      for(let k=0;k<count;k++)indices[start+k]=indexed(data[pos+Math.floor(k*bits/8)],k,bits)
      pos+=padded
    }
    x+=count
  }
  throw Error('位图压缩数据缺少结束标记')
}

function bitFields(view,dib,offset,bits,compression) {
  let masks=[0x7c00,0x03e0,0x001f]
  if(compression===3||compression===6){
    const alpha=compression===6||dib>=56
    const count=alpha?4:3
    ensure((dib===40||dib>=40+count*4)&&offset>=54+count*4,'位图通道信息不完整')
    masks=Array.from({length:count},(_,i)=>view.getUint32(54+i*4,true))
    if(!masks[3]&&compression===3)masks.length=3
  }
  let seen=0
  return masks.map(mask=>{
    ensure(mask!==0&&!(mask&seen)&&(bits===32||mask<65536),'位图通道重叠或越界')
    seen|=mask
    const shift=31-Math.clz32(mask&-mask),high=mask>>>shift
    ensure((high&(high+1))===0,'位图颜色掩码不连续')
    return value=>Math.round(((value&mask)>>>shift)*255/high)
  })
}

export function bitmapScanlines(bytes){
  ensure(bytes.byteLength>=26&&bytes[0]===66&&bytes[1]===77,'不是 Windows 位图')
  const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength)
  const u16=p=>view.getUint16(p,true),u32=p=>view.getUint32(p,true),i32=p=>view.getInt32(p,true)
  const dib=u32(14),core=dib===12,offset=u32(10)
  const size=u32(2)||bytes.length
  ensure(size<=bytes.length&&[12,40,52,56,108,124].includes(dib)&&offset>=14+dib&&offset<=size,'位图数据长度不正确')
  const width=core?u16(18):i32(18),signed=core?u16(20):i32(22),height=Math.abs(signed)
  const planes=u16(core?22:26),bits=u16(core?24:28),encoding=core?0:u32(30)
  const runs=(encoding===1&&bits===8)||(encoding===2&&bits===4)
  const fields=(encoding===3||encoding===6)&&(bits===16||bits===32)
  ensure(width>0&&height>0&&width<=16384&&height<=16384&&width*height<=maxPixels&&planes===1,'位图尺寸无效或过大')
  ensure([1,2,4,8,16,24,32].includes(bits)&&(encoding===0||fields||(runs&&signed>0)),'位图颜色或压缩方式暂不支持')
  const stride=Math.ceil(width*bits/32)*4,rowLength=1+4*width
  if(!runs)ensure(offset+stride*height<=size,'位图像素数据不完整')
  const colorStart=14+dib,entrySize=core?3:4
  const palette=bits<=8?((core?0:u32(46))||(1<<bits)):0
  ensure(!palette||(palette<=1<<bits&&colorStart+palette*entrySize<=offset),'位图调色板不完整')
  const masks=fields||bits===16?bitFields(view,dib,offset,bits,encoding):null
  let runData
  if(runs){
    const end=u32(34)?offset+u32(34):size
    ensure(end<=size,'位图压缩数据被截断')
    runData=readRuns(bytes.subarray(offset,end),width,height,bits)
  }
  const rgba=new Uint8Array(rowLength*height)
  let hasAlpha=false
  for(let y=0;y<height;y++){
    const sourceY=signed<0?y:height-1-y
    const row=offset+sourceY*stride
    let dest=y*rowLength+1
    for(let x=0;x<width;x++,dest+=4){
      let p=row+Math.floor(x*bits/8)
      if(palette){
        const color=runData?runData[sourceY*width+x]:indexed(bytes[p],x,bits)
        ensure(color<palette,'位图颜色索引越界')
        p=colorStart+color*entrySize
      }else if(masks){
        const value=bits===16?u16(p):u32(p)
        rgba[dest]=masks[0](value);rgba[dest+1]=masks[1](value);rgba[dest+2]=masks[2](value)
        rgba[dest+3]=masks[3]?masks[3](value):255
        continue
      }
      rgba[dest]=bytes[p+2];rgba[dest+1]=bytes[p+1];rgba[dest+2]=bytes[p]
      const alpha=bits===32?bytes[p+3]:255
      rgba[dest+3]=alpha
      if(alpha)hasAlpha=true
    }
  }
  // Many old BI_RGB writers set the reserved high byte to 0 everywhere.
  // Honour explicit bitfield alpha even for an entirely transparent image.
  if(bits===32&&!masks&&!hasAlpha){
    for(let y=0;y<height;y++){
      const a=y*rowLength
      for(let i=a+4;i<a+rowLength;i+=4)rgba[i]=255
    }
  }
  return {width,height,rgba}
}

// Only the image layer is optional. A failed drawing parser is never
// treated as a picture problem. Preserve every original record and use
// the renderer's standard crossed rectangle when an image cannot be read.
const damagedStorage=new WeakSet(),images=new WeakMap()
export function readSheetStorage(doc,read){
  try{return read()}
  catch(error){
    if(!/schematic image storage/i.test(String(error?.message)))throw error
    damagedStorage.add(doc)
    return []
  }
}
export function sheetImageUrl(image,vector){
  if(images.has(image))return images.get(image)
  let url
  try{
    const raw=image.getEnhancedMetafileBytes()
    if(raw)url=vector(raw)
  }catch{ /* An unsupported vector preview may still have a valid BMP. */ }
  if(!url){
    try{url=image.getDataUrl()}
    catch{url=null}
  }
  images.set(image,url)
  return url
}
const imageKey=name=>String(name||'').replace(/^.*[\\/]/,'').normalize('NFC').toLowerCase()
function embed(record){
  const value=record.getCaseInsensitive('EMBEDIMAGE')
  if(value===undefined||value===null||value==='')return undefined
  return record.getBoolean('EMBEDIMAGE')===true
}

// Never give an unmatched external reference the next available bitmap.
// Explicit embedded names take precedence over old records with no flag.
export function attachSheetImages(entries,records,create){
  const keys=new Map(),matches=new Array(records.length)
  const remaining=new Set(entries)
  for(const entry of entries){
    const key=imageKey(entry.name)
    if(!key)continue
    if(!keys.has(key))keys.set(key,{list:[],next:0})
    keys.get(key).list.push(entry)
  }
  const refs=records.map((record,i)=>({i,flag:embed(record),key:imageKey(record.fileName)}))
  for(const flag of [true,undefined]){
    for(const ref of refs){
      if(ref.flag!==flag)continue
      const group=keys.get(ref.key)
      if(!group)continue
      const entry=group.list[group.next]||(flag===true&&group.list.length===1?group.list[0]:null)
      if(!entry)continue
      group.next++
      remaining.delete(entry)
      matches[ref.i]=entry
    }
  }
  const missing=refs.filter(ref=>ref.flag===true&&!matches[ref.i])
  if(missing.length===1&&remaining.size===1){
    const entry=remaining.values().next().value
    if(!missing[0].key||!imageKey(entry.name))matches[missing[0].i]=entry
  }
  return matches.flatMap((entry,i)=>[create(entry,records[i],i)])
}
export function sheetImageNotice(doc){
  if(damagedStorage.has(doc))return {readOnly:true,note:'内嵌图片目录损坏，图片以交叉框标出，电路仍可查看'}
  let failed=0,external=0
  const attached=new Set()
  for(const image of doc.embeddedImages){
    attached.add(image.record)
    if(images.get(image)===null)failed++
  }
  for(const record of doc.getRecordsByKind('30')){
    if(!attached.has(record)){
      if(embed(record))failed++
      else external++
    }
  }
  if(!failed&&!external)return null
  const parts=[]
  if(failed)parts.push(failed+' 张内嵌图片无法读取')
  if(external)parts.push(external+' 张外部图片未加载')
  return {readOnly:failed>0,note:parts.join('，')+'，已用交叉框标出'}
}

// The existing inflater bounds the output but skips the zlib trailer.
// Validate the Adler-32 on the complete storage payload, including any
// appended PNG or metafile, before exposing it to the drawing layer.
export function verifyPicturePayload(input,output){
  ensure(input.length>=6&&(input[0]&15)===8&&!(input[1]&32)&&((input[0]<<8)+input[1])%31===0,'无效的图片压缩头')
  let a=1,b=0
  for(let start=0;start<output.length;start+=4096){
    const end=Math.min(output.length,start+4096)
    for(let i=start;i<end;i++){a+=output[i];b+=a}
    a%=65521;b%=65521
  }
  const expected=new DataView(input.buffer,input.byteOffset,input.byteLength).getUint32(input.length-4,false)
  ensure(b*65536+a===expected,'内嵌图片校验未通过')
  return output
}
