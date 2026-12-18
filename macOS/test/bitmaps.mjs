// Run from the source root after node build.mjs. No customer fixtures.
import {bitmapScanlines,readSheetStorage} from '../compat/bitmap.js'
import {property,join,writeStreams,u32} from '../compat/compound.js'
import assert from 'node:assert/strict'
import {deflateSync,inflateSync} from 'node:zlib'
import fs from 'node:fs'
import vm from 'node:vm'
if(!globalThis.PowerTestCad){
  globalThis.self=globalThis;globalThis.__POWERTEST_CAD_WORKER__=true
  for(const f of ['vendor/altium-parser.min','vendor/cfb.min','eda','cad-core'])
    vm.runInThisContext(fs.readFileSync('app/web/'+f+'.js','utf8'),{filename:f})
}

const black=[0,0,0,255],red=[255,0,0,255],green=[0,255,0,255],blue=[0,0,255,255]
const colorTable=[black,red,green,blue]
function bmp(bits,payload,{width=3,height=1,colors=bits<=8?Math.min(4,2**bits):0,encoding=0,masks=[],core=false}={}){
 const header=core?12:40
 const offset=14+header+(core?3:4)*colors+4*masks.length
 const data=Buffer.alloc(offset+payload.length)
 data.write('BM');data.writeUInt32LE(data.length,2);data.writeUInt32LE(offset,10);data.writeUInt32LE(header,14)
 if(core){data.writeUInt16LE(width,18);data.writeUInt16LE(height,20)}
 else{
  data.writeInt32LE(width,18);data.writeInt32LE(height,22)
  data.writeUInt32LE(encoding,30);data.writeUInt32LE(payload.length,34);data.writeUInt32LE(colors,46)
 }
 data.writeUInt16LE(1,core?22:26);data.writeUInt16LE(bits,core?24:28)
 for(let k=0;k<colors;k++){
  const [r,g,b]=colorTable[k]||black
  data.set([b,g,r],14+header+(core?3:4)*k)
 }
 masks.forEach((v,i)=>data.writeUInt32LE(v,54+4*i))
 data.set(payload,offset)
 return data
}
function check(data,expected){
 const original=Buffer.from(data)
 const {width,height,rgba}=bitmapScanlines(new Uint8Array(data.buffer,data.byteOffset,data.length))
 assert.equal(width,expected[0].length);assert.equal(height,expected.length)
 assert.deepEqual([...rgba],expected.flatMap(row=>[0,...row.flat()]))
 assert.deepEqual(data,original)
}
const packed=bmp(4,[0x12,0x3e,0xaa,0xcc,0x32,0x1f,0xbb,0xcc],{height:2})
check(packed,[[blue,green,red],[red,green,blue]])
check(bmp(4,packed.subarray(-8),{height:-2}),[[red,green,blue],[blue,green,red]])
check(bmp(4,[0x32,0x1a,0x12,0x23],{core:true,colors:16}),[[blue,green,red]])
check(bmp(1,[0xaa,0x80,0xfa,0x40],{width:9}),[[red,black,red,black,red,black,red,black,red]])
check(bmp(2,[0x6c,3,0,0]),[[red,green,blue]])
check(bmp(8,[3,2,1,4]),[[blue,green,red]])
check(bmp(16,[0,0x7c,0xe0,3,31,0,0,0]),[[red,green,blue]])
check(bmp(16,[0,0xf8,0xe0,7,31,0,0,0],{encoding:3,masks:[0xf800,0x7e0,31]}),[[red,green,blue]])
check(bmp(24,[0,0,255,0,255,0,255,0,0,0,0,0]),[[red,green,blue]])
check(bmp(32,[0,0,255,0,0,255,0,0,255,0,0,0]),[[red,green,blue]])
check(bmp(32,[0,0,255,128,0,255,0,255,255,0,0,0]),[[[255,0,0,128],green,[0,0,255,0]]])
check(bmp(32,[255,0,0,0],{width:1,encoding:6,masks:[255,65280,16711680,4278190080]}),[[[255,0,0,0]]])
check(bmp(4,[0,5,0x12,0x32,0x30,0,0,0,5,0x23,0,1],{encoding:2,width:5,height:2}),
  [[green,blue,green,blue,green],[red,green,blue,green,blue]])
check(bmp(8,[0,2,2,0,0,3,1,2,3,0,0,0,5,1,0,1],{encoding:1,width:5,height:2}),
  [[red,red,red,red,red],[black,black,red,green,blue]])
for(const broken of [
 packed.subarray(0,-1),bmp(4,[0x1f,0x10,0,0]),bmp(4,[6,0x21,0,1],{encoding:2}),
 bmp(8,[0,3,1,2,3],{encoding:1}),bmp(8,[0,2,3,1,0,1],{encoding:1}),
 bmp(16,[0,0,0,0,0,0,0,0],{encoding:3,masks:[0xffff,0x400,0]}),
 bmp(4,[1,0,0,1],{height:-1,encoding:2}),bmp(1,[0,0,0,0],{width:16384,height:16384}),
 bmp(8,[1,0,0,0],{width:0}),bmp(4,[0x12,0x10,0,0],{colors:2})
])assert.throws(()=>bitmapScanlines(broken))
assert.throws(()=>readSheetStorage({},()=>{throw Error('故障')}),/故障/)
console.log('PASS indexed BMP, bottom-up, top-down, padding, bitfields, RLE4/8 and malformed images')

function imageSheet(compressed,mode){
 const filename='PICT.BMP'
 const header=join([
   property('|HEADER=Protel for Windows - Schematic Capture Binary File Version 5.0'),
   property('|RECORD=31|SHEETSTYLE=0'),
   property('|RECORD=27|LOCATIONCOUNT=2|X1=10|Y1=20|X2=40|Y2=20|COLOR=8388608'),
   property('|RECORD=30|LOCATION.X=10|LOCATION.Y=40|CORNER.X=80|CORNER.Y=70|EMBEDIMAGE=T|FILENAME='+filename)
 ])
 const frame=join([Uint8Array.of(208,filename.length),Buffer.from(filename),u32(compressed.length),compressed])
 const data=new Map([['FileHeader',header]])
 if(mode!=='missing')data.set('Storage',join([property('|HEADER=Icon storage|WEIGHT=1'),u32(0x1000000+frame.length+(mode==='short'?30:0)),frame]))
 return writeStreams(data)
}
for(const mode of ['normal','missing','short','deflate','checksum','truncated']){
 const payload=mode==='deflate'?Buffer.from([1,2,3]):deflateSync(mode==='truncated'?packed.subarray(0,-4):packed)
 if(mode==='checksum')payload[payload.length-4]^=0x70
 const data=imageSheet(payload,mode)
 const before=Buffer.from(data)
 const model=await PowerTestCad.parse(data,mode+'.SchDoc',{offThread:false})
 try{
  assert.equal(model.counts.wires,1)
  assert.ok(model.contentBounds)
  if(mode==='normal'){
   assert.ok(!model.compatReadOnly)
   const src=model.svg.match(/href="data:image\/png;base64,([^"]+)"/)?.[1]
   assert.ok(src)
   const png=Buffer.from(src,'base64')
   assert.equal(png.readUInt32BE(16),3)
   assert.equal(png.readUInt32BE(20),2)
   const rgba=inflateSync(png.subarray(41,41+png.readUInt32BE(33)))
   assert.deepEqual([...rgba],[0,...blue,...green,...red,0,...red,...green,...blue])
  }else{
   assert.ok(model.compatReadOnly,mode)
   assert.match(model.warnings[0],/图片.*交叉框/)
   assert.ok(!model.svg.includes('data:image/png'))
   assert.ok(model.svg.includes('data-record="30"')&&model.svg.includes('#94a3b8'))
  }
  assert.deepEqual(Buffer.from(data),before)
 }finally{PowerTestCad.dispose(model)}
}
console.log('PASS embedded picture, missing stream, invalid framing, deflate and BMP, preserved wiring')

const entry=(name,bmp)=>{
 const bytes=deflateSync(bmp)
 const frame=join([Uint8Array.of(208,name.length),Buffer.from(name),u32(bytes.length),bytes])
 return join([u32(0x1000000+frame.length),frame])
}
const imgRec=(name,x,embed)=>property('|RECORD=30|LOCATION.X='+x+'|LOCATION.Y=50|CORNER.X='+(x+60)+'|CORNER.Y=80|FILENAME='+name+(embed?'|EMBEDIMAGE=T':''))
const testDoc=writeStreams(new Map([
 ['FileHeader',join([
   property('|HEADER=Protel for Windows - Schematic Capture Binary File Version 5.0'),
   property('|RECORD=31|SHEETSTYLE=0'),
   imgRec('not_attached.bmp',20,false),
   imgRec('C:\\TEMP\\EXACT.bmp',120,true),
   imgRec('second.bmp',220,true),
   imgRec('exact.bmp',320,true)
 ])],
 ['Storage',join([
   property('|HEADER=Icon storage|WEIGHT=2'),
   entry('SECOND.BMP',bmp(8,[0,2,3,0])),
   entry('exact.BMP',packed)
 ])]
]))
const sheet=PowerTestAltium.parseAltiumFile(testDoc).document
assert.deepEqual(sheet.embeddedImages.map(i=>[i.index,i.name]),[[1,'exact.BMP'],[2,'SECOND.BMP'],[3,'exact.BMP']])
const mixed=await PowerTestCad.parse(testDoc,'Mixed.SchDoc',{offThread:false})
try{
 assert.equal(mixed.counts.embeddedImages,3)
 assert.match(mixed.warnings[0],/1 张外部图片未加载/)
 assert.ok(!mixed.compatReadOnly)
 const hrefs=[...mixed.svg.matchAll(/href="data:image\/png;base64,([^"]+)"/g)].map(m=>m[1])
 assert.equal(hrefs.length,3)
 assert.notEqual(hrefs[0],hrefs[1])
 assert.equal(hrefs[0],hrefs[2])
}finally{PowerTestCad.dispose(mixed)}
console.log('PASS mixed linked and embedded references, reordered entries, repeated names')

