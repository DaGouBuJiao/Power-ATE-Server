import {alignLegacySectors,projectDXPPads} from '../compat/dxp.js'
import {legacyLayerStack} from '../compat/legacy-stack.mjs'
// Run after node build.mjs. All fixtures below are generated, no user files required.
import fs from 'node:fs'
import {sphereSurface,sphereCenter} from '../compat/sphere.mjs'
import os from 'node:os'
import path from 'node:path'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import {deflateSync} from 'node:zlib'
import {adjustMDB} from '../compat/mdb.mjs'
import {indexEDA,extractEDA} from '../compat/container.js'
import {writeStreams,readProperty,property,join,streams,compatibleRules} from '../compat/compound.js'
import {decode,encode,real48} from '../compat/common.js'
import {drawingFileType} from '../src/library.js'
import {companions} from '../app/project.cjs'
import associations from '../app/eda-types.json' with {type:'json'}
globalThis.self=globalThis; globalThis.__POWERTEST_CAD_WORKER__=true
for(const f of ['vendor/altium-parser.min','vendor/cfb.min','eda','cad-core'])
 vm.runInThisContext(fs.readFileSync('app/web/'+f+'.js','utf8'),{filename:f})
const fill=n=>Buffer.alloc(n)
const pack=(...args)=>Buffer.concat(args.map(x=>typeof x==='number'?Buffer.from([x]):Buffer.from(x)))
function u16(n){const b=fill(2);b.writeUInt16LE(n);return b}
function u32(n){const b=fill(4);b.writeUInt32LE(n);return b}
function str(s){return pack(Buffer.byteLength(s),s)}
const parse=(bytes,name)=>PowerTestCad.parse(new Uint8Array(bytes),name,{offThread:false})

const sphere=sphereSurface(1,2,3,1.5)
assert.equal(sphere.triangles.length,24*30*3)
assert.equal(sphereSurface(0,0,0,0),null)
assert.equal(sphereSurface(0,NaN,0,1),null)
for(let i=0;i<sphere.vertices.length;i+=3){
  const [x,y,z]=sphere.vertices.slice(i,i+3)
  const [u,v,w]=sphere.normals.slice(i,i+3)
  assert.ok(Math.abs(Math.hypot(x-1,y-2,z-3)-1.5)<1e-8)
  assert.ok(Math.abs(Math.hypot(u,v,w)-1)<1e-8)
}
for(let i=0;i<sphere.triangles.length;i+=3){
  const [a,b,c]=sphere.triangles.slice(i,i+3).map(ix=>sphere.normals.slice(3*ix,3*ix+3))
  const dot=a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0])
  assert.ok(dot>0)
}
const center=(z,under)=>sphereCenter(150,220,z,30,15,{x:100,y:200},1.6,under,0.0254)
assert.deepEqual(center(45,false),[50*0.0254,20*0.0254,45*0.0254,15*0.0254])
assert.deepEqual(center(NaN,true),[50*0.0254,20*0.0254,-1.6-45*0.0254,15*0.0254])
console.log('PASS sphere bodies, radius, normals, face winding, both mounting sides')

let pass=0
async function draw(bytes,name,kind,counts={},ro=true){
 const original=Buffer.from(bytes)
 const m=await parse(bytes,name)
 try{
  assert.equal(m.kind,kind,name)
  if(ro)assert.equal(m.compatReadOnly,true,name)
  for(const [key,value] of Object.entries(counts))assert.equal(m.counts[key],value,name+' '+key)
  assert.ok(m.svg.includes('<svg')&&m.contentBounds,'empty '+name)
  assert.deepEqual(Buffer.from(bytes),original)
  console.log('PASS',name,JSON.stringify(counts));pass++
 }finally{PowerTestCad.dispose(m)}
}
const line='|RECORD=Track|X1=10mil|Y1=20mil|X2=310mil|Y2=95mil|WIDTH=12mil|LAYER=TOP'
const pcb='|RECORD=Board|KIND=Protel_Advanced_PCB|VERSION=4.00\r\n'+line+'\r\n'
const sch='|HEADER=Protel for Windows - Schematic Capture Ascii File Version 5.0\r\n|RECORD=31|SHEETSTYLE=0\r\n|RECORD=27|LOCATIONCOUNT=2|X1=10|Y1=20|X2=40|Y2=20|COLOR=8388608\r\n'
await draw(encode(pcb),'旧版 ASCII.PCB','pcb',{tracks:1})
await draw(encode(sch),'ASCII.prj','sch',{wires:1})
await draw(Buffer.from('\ufeff'+pcb,'utf16le'),'UTF16.PcbDoc','pcb',{tracks:1})
await draw(encode(sch),'原理图.SchDot','sch',{wires:1})
await draw(encode(pcb.replace('4.00','5.00')),'板图.PcbDot','pcb',{tracks:1})
await draw(encode('PCB FILE 5\nFT\n10 20 100 100 8 1 0\nENDPCB\n'),'EasyTrax.pcb','pcb',{tracks:1})
for(const version of ['1.10','2.70','2.80']){
 const scale=version==='1.10'?1:1000
 await draw(encode('PCB FILE 6 VERSION '+version+'\nFT\n0 0 0 0 '+(110*scale)+' '+(90*scale)+' '+(12*scale)+' 1 0 0\nENDPCB\n'),'PCB FILE 6 '+version+'.pcb','pcb',{tracks:1})
}
// The 2.x binary writer used high-word-first 1/10000 mil dimensions.
function board9(version){
 const word=v=>pack(u16(Math.trunc(v*1e4/65536)),u16(v*1e4%65536))
 const string=s=>pack(s.length,161,s,fill(s.length%2))
 const att=(id,x)=>pack(id,163,x)
 const full=version==='2.70',stack=version!=='2.00'
 const location=pack(att(14,word(25)),att(15,word(30)))
 const sizes=stack?pack(...[23,24,25,26,27,28].map(k=>att(k,word(24)))):pack(att(9,word(24)),att(10,word(24)))
 const pad=pack(att(1,u16(34)),location,sizes,att(12,word(10)),u16(1),stack?pack(u16(1),u16(1)):fill(0),
   full?pack(string('9.00E+01'),fill(22)):fill(0),string('A1'))
 const track=pack(att(1,u16(1)),att(3,word(14)),word(25),word(150),word(30),fill(full?4:2))
 return pack(string('PCB FILE 9 VERSION '+version),fill(40),string('G'),string('X'),string('TH'),track,
   ...['TV','T+','T-','TN','F','A','V','P'].map(string),pad,string('D'))
}
for(const version of ['2.00','2.60','2.70']){
 const fixture=board9(version)
 const text=decode((await PowerTestEDA.prepare(fixture,'a.PCB')).bytes)
 assert.match(text,/X1=25mil\|Y1=30mil\|X2=150mil\|Y2=30mil\|WIDTH=14mil/)
 assert.match(text,/NAME=A1/)
 await draw(fixture,'Advanced PCB '+version+'.PCB','pcb',{pads:1,tracks:1})
 await assert.rejects(()=>parse(fixture.subarray(0,fixture.length-5),'bad.PCB'))
}
function oldBoard(version){
 const old=version===3,off=old?14:19
 const sections=[['PCB '+version+'.0 Binary File'],['Tracks',old?36:41],['Pads',old?69:95]]
 const bytes=[]
 let at=0
 for(const [i,[name,size]] of sections.entries()){
  const head=fill(266)
  str(name).copy(head);head.writeUInt16LE(size||0,256);head.writeUInt32LE(size?1:0,258)
  at+=266+(size||0)
  if(i+1<sections.length)head.writeUInt32LE(at,262)
  bytes.push(head)
  if(!size)continue
  const record=fill(size)
  record[2]=1
  for(const p of [4,off-6,off-8])record.writeInt16LE(-1,p)
  const data=i===1?[25,38,400,250,8]:[400,250,50,60,50,60,50,60,30]
  data.forEach((n,j)=>record.writeInt32LE(n*10000,off+j*4))
  if(i===2){record.fill(1,off+36,off+39);str('1').copy(record,off+39)}
  bytes.push(record)
 }
 return Buffer.concat(bytes)
}
for(const version of [3,4]){
 const b=oldBoard(version);await draw(b,'PCB '+version+'.0.PCB','pcb',{tracks:1,pads:1})
 await assert.rejects(()=>parse(b.subarray(0,b.length-10),'incomplete.PCB'))
}

// Legacy schematic, symbol library, AD CFB preload and integration containers.
const oldText='Protel for Windows - Schematic Capture Ascii File Version 1.2 - 2.0\n1\n[Font_Table]\n1\nEndFont\nLibrary\n0\nEndLibrary\nSheet\n 0 7 0 1 0 0 16777215 1 5 0 10 2000 1500 0\n Wire 1 8388608 0 2 100 100 120 100\nEndSheet\n'
await draw(encode(oldText),'早期原理图.sch','sch',{wires:1})
const wire=pack(27,1,u32(8388608),0,u16(2),u16(10),u16(20),u16(80),u16(20))
const oldBinary=pack(str('Protel for Windows - Schematic Capture Binary File Version 1.2 - 2.0'),fill(4),u16(0),u16(0),fill(8),u16(1),u16(1),fill(4),fill(31),u16(1200),u16(950),1,wire,255)
await draw(oldBinary,'早期二进制.SCH','sch',{wires:1})

// Older writers can use ten type-36 fields instead of explicit 35/38 tags.
const fixedPart=(ref,value)=>pack(1,u16(40),u16(55),fill(4),1,fill(5),str('CAP'),str('0603'),
  34,u16(41),u16(65),fill(9),str(ref),36,u16(41),u16(45),fill(9),str(value),
  ...Array.from({length:8},()=>pack(36,fill(12),1,str('*'))),36,fill(13),0)
const prefixOld=oldBinary.subarray(0,oldBinary.length-wire.length-1)
const packedSch=pack(prefixOld,fixedPart('C1','10nF'),wire,fixedPart('C2','1nF'),wire,255,203,1)
const doc=await parse(packedSch,'固定字段.SCH')
assert.deepEqual(doc.components.map(c=>[c.designator,c.comment]),[['C1','10nF'],['C2','1nF']])
PowerTestCad.dispose(doc)
await draw(packedSch,'固定字段.SCH','sch',{components:2,wires:2})
await assert.rejects(()=>parse(pack(prefixOld,fixedPart('C3','1nF'),203,1,255),'损坏字段.SCH'))

function oldLib(){
 const prefix=pack(str('Protel for Windows - Schematic Library Editor Binary File Version 1.2 - 2.0'),fill(4),0,fill(11),u16(0),u16(1))
 const ref=pack(u16(1),str('LAMP'))
 const symbol=pack(str('LAMP'),str('Lamp'),fill(12),str('L?'),0,u16(1),fill(4),
   14,u16(3),u16(6),u16(14),u16(20),0,u32(255),u32(0xdddddd),0,1,255,255,255)
 return pack(prefix,u32(prefix.length+4+ref.length),ref,symbol)
}
const lib=await indexEDA(new Blob([oldLib()]),'lib')
const old=await extractEDA(lib,'LAMP.SchDoc')
assert.ok(old.preview)
await draw(new Uint8Array(old.bytes),'LAMP.SchDoc','sch',{components:1})
const nativeLibrary=writeStreams(new Map([
 ['FileHeader',property('|HEADER=Protel for Windows - Schematic Library Editor Binary File Version 5.0|COMPONENTCOUNT=1')],
 ['Test/Data',join([property('|RECORD=1|LIBREFERENCE=TEST|PARTCOUNT=2'),property('|RECORD=14|LOCATION.X=10|LOCATION.Y=5|CORNER.X=80|CORNER.Y=20|COLOR=255|AREACOLOR=16777215')])]
]))
const intLib=writeStreams(new Map([['SchLib/test.schlib',pack(2,deflateSync(nativeLibrary))]]))
const nested=await extractEDA(await indexEDA(new Blob([intLib]),'intlib'),'test.schlib')
assert.equal(nested.preview,false)
assert.deepEqual(new Uint8Array(nested.bytes),nativeLibrary)
const member=await extractEDA(await indexEDA(new Blob([nested.bytes]),'schlib'),'TEST.SchDoc')
assert.ok(member.preview)
await draw(new Uint8Array(member.bytes),'TEST.SchDoc','sch',{components:1})
const binarySch=writeStreams(new Map([['FileHeader',join(sch.split('\r\n').filter(Boolean).map((s,i)=>property(i?s:s.replace('Ascii','Binary'))))]]))
await draw(binarySch,'Schematic V5.SchDoc','sch',{wires:1},false)
const mixed=pack('|NAME=',0xd6,0xd0,0xce,0xc4,'|%UTF8%NAME=中文说明|LOCATION.X=26')
assert.equal(readProperty(mixed).NAME,'中文说明')
const field=pack('|RECORD=4|LOCATION.X=24|LOCATION.Y=24|COLOR=0|TEXT=',0xd6,0xd0,0xce,0xc4,0)
const chineseDoc=writeStreams(new Map([['FileHeader',join([streamsForTest(),u32(field.length),field])]]))
function streamsForTest(){return join(sch.split('\r\n').filter(Boolean).map((s,i)=>property(i?s:s.replace('Ascii','Binary'))))}
const ch=await parse(chineseDoc,'中文.SchDoc')
assert.match(ch.svg,/中文/)
assert.ok(ch.compatReadOnly)
PowerTestCad.dispose(ch)
await draw(Buffer.from('\ufeff'+pcb,'utf16le').swap16(),'UTF16BE.PcbDoc','pcb',{tracks:1})
await draw(encode(sch.slice(8)),'省略字段的原理图.SchDoc','sch',{wires:1})
const record=pack(4,u32(36),1,0,0,fill(10).fill(255),u32(50000),u32(60000),u32(1500000),u32(1600000),u32(70000),fill(3))
for(const suffix of ['','5','6']){
 const f=writeStreams(new Map([['Board'+suffix+'/Header',u32(1)],['Board'+suffix+'/Data',property('|KIND=Protel_Advanced_PCB|VERSION=5.00')],
 ['Tracks'+suffix+'/Header',u32(1)],['Tracks'+suffix+'/Data',record]]))
 await draw(f,'Board'+suffix+'.PcbDoc','pcb',{tracks:1},suffix!=='6')
}

// DXP 5.0 used a 106-byte pad geometry in unsuffixed Pads tables.
const dxpGeometry=fill(106)
dxpGeometry[0]=74;dxpGeometry[1]=12;dxpGeometry.fill(255,3,13)
for(const [i,v] of [110,230,58,75,58,75,58,75,24].entries())dxpGeometry.writeInt32LE(v*10000,13+4*i)
dxpGeometry.fill(1,49,52)
dxpGeometry.writeDoubleLE(90,52);dxpGeometry[60]=1
const dxpRecord=pack(2,u32(3),str('A1'),u32(0),u32(0),u32(0),u32(106),dxpGeometry,u32(0))
const legacyTables=new Map([['Board/Header',u32(1)],['Board/Data',property('|KIND=Protel_Advanced_PCB|VERSION=5.00')],
 ['Tracks/Header',u32(1)],['Tracks/Data',record],
 ['Pads/Header',u32(1)],['Pads/Data',dxpRecord],
 ['Rules/Header',u32(1)],['Rules/Data',pack(u16(0),property('SELECTION=FALSE|RULEKIND=SolderMaskExpansion|SCOPE1EXPRESSION=All|ENABLED=TRUE|EXPANSION=4mil'))]])
const dxpFixture=writeStreams(legacyTables)
await draw(dxpFixture,'DXP 5.PcbDoc','pcb',{tracks:1,pads:1})
const dxpDoc=PowerTestAltium.parseAltiumFile(PowerTestEDA.oldPCB(dxpFixture).bytes).document
assert.deepEqual(['X','Y','XSIZE','YSIZE','HOLESIZE','ROTATION'].map(k=>dxpDoc.pads[0].get(k)),['110mil','230mil','58mil','75mil','24mil','90'])
assert.equal(dxpDoc.rules[0].get('EXPANSION'),'4mil')
const alignedPads=projectDXPPads(dxpRecord,u32(1))
assert.equal(alignedPads.length,dxpRecord.length+4)
assert.equal(projectDXPPads(alignedPads,u32(1)),alignedPads)
for(const b of [dxpRecord.subarray(0,-1),pack(dxpRecord,0),pack(1,dxpRecord.subarray(1))])
 assert.throws(()=>projectDXPPads(b,u32(1)))
assert.throws(()=>projectDXPPads(dxpRecord,u32(2)))
assert.throws(()=>projectDXPPads(pack(dxpRecord,alignedPads),u32(2)))
assert.throws(()=>projectDXPPads(dxpRecord,fill(3)))

// The last regular sector may contain only a complete partial stream.
// Any missing payload byte, extra byte, bad FAT link or length must fail.
const longSchematic=join([property('|HEADER=Protel for Windows - Schematic Capture Binary File Version 5.0|NOTE='+'A'.repeat(4145)),
 property('|RECORD=31|SHEETSTYLE=0'),property('|RECORD=27|LOCATIONCOUNT=2|X1=30|Y1=50|X2=66|Y2=50')])
const alignedCFB=Buffer.from(writeStreams(new Map([['FileHeader',longSchematic]])))
const dirOffset=512*(1+alignedCFB.readUInt32LE(48))
const miniOffset=512*(1+alignedCFB.readUInt32LE(dirOffset+116))
const eof=miniOffset+alignedCFB.readUInt32LE(dirOffset+120)
const compactCFB=alignedCFB.subarray(0,eof)
assert.equal(alignLegacySectors(alignedCFB),alignedCFB)
assert.deepEqual(Buffer.from(alignLegacySectors(compactCFB)),alignedCFB)
assert.deepEqual(Buffer.from(streams(alignLegacySectors(compactCFB)).get('FileHeader')),Buffer.from(longSchematic))
for(const bytes of [compactCFB.subarray(0,-1),pack(compactCFB,0),compactCFB.subarray(0,1540)])assert.throws(()=>alignLegacySectors(bytes))
const cycleCFB=Buffer.from(compactCFB)
cycleCFB.writeUInt32LE(cycleCFB.readUInt32LE(48),512*(1+cycleCFB.readUInt32LE(76))+4*cycleCFB.readUInt32LE(48))
assert.throws(()=>alignLegacySectors(cycleCFB))
// Move the actual FileHeader tail to physical EOF, exchanging sectors with the root's mini stream.
const shortFinal=Buffer.from(alignedCFB)
const fatAt=512*(1+shortFinal.readUInt32LE(76)),endCFB=miniOffset/512-1
const lastPayload=endCFB-1
assert.equal(shortFinal.readUInt32LE(fatAt+4*(lastPayload-1)),lastPayload)
assert.equal(shortFinal.readUInt32LE(fatAt+4*lastPayload),0xfffffffe)
shortFinal.writeUInt32LE(lastPayload,dirOffset+116)
shortFinal.writeUInt32LE(endCFB,fatAt+4*(lastPayload-1))
alignedCFB.copy(shortFinal,miniOffset,miniOffset-512,miniOffset)
alignedCFB.copy(shortFinal,miniOffset-512,miniOffset)
const exactCFB=shortFinal.subarray(0,miniOffset+longSchematic.length%512)
assert.deepEqual(Buffer.from(alignLegacySectors(exactCFB)),shortFinal)
await draw(exactCFB,'省略文件末尾空白.SchDoc','sch',{wires:1})
await assert.rejects(()=>parse(exactCFB.subarray(0,-1),'截断数据.SchDoc'))

const linked={}
for(const [n,p,q] of [[1,0,40],[40,1,39],[39,40,32],[32,39,0]]){
  const k='LAYER'+n
  linked[k+'NAME']='L'+n;linked[k+'NEXT']=String(q);linked[k+'PREV']=String(p)
  linked[k+'COPTHICK']='1.4mil';linked[k+'DIELHEIGHT']='12.6mil'
}
for(const side of ['TOP','BOTTOM']){
  linked[side+'MATERIAL']='Solder Resist';linked[side+'HEIGHT']='0.4mil';linked[side+'TYPE']='3'
}
const linkedLayers=legacyLayerStack(linked)
assert.deepEqual(linkedLayers.filter(k=>k.id).map(k=>k.id),['TOPSOLDER','TOP','INTERNALPLANE2','INTERNALPLANE1','BOTTOM','BOTTOMSOLDER'])
assert.ok(Math.abs(linkedLayers[0].thicknessMm-.01016)<1e-6)
for(const invalid of [{LAYER40NEXT:1},{LAYER40NEXT:12},{LAYER40PREV:39},{LAYER1COPTHICK:'?'},{LAYER1NEXT:0}])
  assert.equal(legacyLayerStack({...linked,...invalid}),null)
console.log('PASS legacy layer links, 106-byte DXP pads, partial CFB sectors and truncation checks')

const templateBoard='|RECORD=Board|KIND=Protel_Advanced_PCB|VERSION=5.00|VX0=0mil|VY0=0mil|VX1=100mil|VY1=0mil|VX2=100mil|VY2=90mil|VX3=0mil|VY3=90mil|VX4=0mil|VY4=0mil'
for(const off of [true,false]){
 const padPositions=off?[5140,5220]:[10,6000]
 const rows=padPositions.map((x,i)=>'|RECORD=Pad|NAME='+i+'|LAYER=TOP|X='+x+'mil|Y=55mil|XSIZE=18mil|YSIZE=20mil|SHAPE=ROUND')
 const data=encode([templateBoard,...rows,''].join('\r\n'))
 const m=await parse(data,'模板框.PcbDoc')
 try{
  assert.equal(!!m.detachedOutline,off)
  assert.equal(m.compatReadOnly,true)
  assert.equal(m.counts.pads,2)
  assert.equal(!!m.boardBounds,!off)
  const z=await PowerTestCad.get3DBoardSource(m)
  assert.equal(z.outline.length>0,!off)
  const box=PowerTestCad.fitBounds(m,{fit:'board'})
  const point=padPositions[0]-m.sourceViewBox.x
  assert.ok(point>=box.x&&point<=box.x+box.width)
  await assert.rejects(()=>PowerTestCad.beginEdit(m),{code:'CAD_EDIT_UNSUPPORTED'})
 }finally{PowerTestCad.dispose(m)}
}
console.log('PASS detached template, valid outline with a spare off-board pad and ASCII read-only preview')

// Mixed Board6 rule records. The in-memory projection must retain unrelated streams.
const ruleA='|SELECTION=FALSE|LAYER=TOP|RULEKIND=Clearance|NAME=Gap'
const ruleB='SELECTION=FALSE|LAYER=UNKNOWN|RULEKIND=Width|NAME=Width'
const ruleC='SELECTION=TRUE|LAYER=BOTTOM|RULEKIND=Width|NAME=Min'
const withRules=new Map([['Board6/Header',u32(1)],['Board6/Data',property('|KIND=Protel_Advanced_PCB|VERSION=5.00')],
  ['Tracks6/Header',u32(1)],['Tracks6/Data',record],['TestData/Unknown',pack(41,55,21,77)],
  ['Rules6/Header',u32(3)],['Rules6/Data',pack(u16(1),property(ruleA),u16(0),property(ruleB),u16(0),property(ruleC))]])
const withRulesBytes=writeStreams(withRules)
const projection=compatibleRules(streams(withRulesBytes))
const mapped=streams(projection.bytes)
assert.deepEqual(Buffer.from(mapped.get('Rules6/Data')),pack(u16(1),property(ruleA),u16(0),property('|'+ruleB),u16(0),property('|'+ruleC)))
for(const [k,data] of withRules)if(k!=='Rules6/Data')assert.deepEqual(Buffer.from(mapped.get(k)),Buffer.from(data))
assert.equal(compatibleRules(mapped),null)
for(const bad of [pack(u16(0),u32(99999),ruleB),pack(u16(0),property('WRONG=2|NAME=Z')),pack(u16(0),property(ruleB),0,0),pack(u16(0),u32(18),'SELECTION=2|NAME=X')]){
 const copy=new Map(withRules)
 copy.set('Rules6/Header',u32(1));copy.set('Rules6/Data',bad)
 assert.throws(()=>compatibleRules(copy))
}
await draw(withRulesBytes,'省略分隔符.PcbDoc','pcb',{tracks:1})

// Directory readers must not read unrelated files or follow links outside a project.
const scratch=fs.mkdtempSync(path.join(os.tmpdir(),'drawing-tests-')),root=path.join(scratch,'design')
try{
 fs.mkdirSync(root)
 fs.writeFileSync(path.join(root,'图纸.SchDoc'),sch)
 fs.writeFileSync(path.join(scratch,'private.PcbDoc'),pcb)
 fs.symlinkSync(path.join(scratch,'private.PcbDoc'),path.join(root,'link.PcbDoc'))
 fs.writeFileSync(path.join(root,'skip.xlsx'),'skip')
 const raw=Buffer.from(['图纸.SchDoc','link.PcbDoc','../private.PcbDoc','skip.xlsx','Z:\\outside.PcbDoc','图纸.SchDoc'].map(x=>'DocumentPath='+x+'\r\n').join(''))
 const files=await companions(path.join(root,'test.PrjPcb'),raw)
 assert.equal(files.length,1);assert.equal(files[0].name,'图纸.SchDoc')
}finally{fs.rmSync(scratch,{recursive:true,force:true})}
for(const group of associations){
 for(const ext of group.extensions){
   assert.equal(drawingFileType('test.'+ext.toUpperCase()).kind,group.kind)
   assert.ok(!['xlsx','xlsm','xls','zip','pdf','csv','tsv','json','ptwave'].includes(ext))
 }
}
for(const bad of [fill(6).fill(255),encode('EESchema Schematic File Version 4'),encode('PCB FILE 9 VERSION 2.10'),encode('<?xml version="1.0"?><eagle>')])
 await assert.rejects(()=>parse(bad,'bad.sch'))
assert.equal(decode(Buffer.from([0xd6,0xd0,0xce,0xc4])),'中文')
assert.equal(real48(pack(129,0,0,0,0,0),0),1)
// Exercise the patched browser build with synthetic Jet long values.
const input=fs.readFileSync('node_modules/mdb-reader/lib/browser/data/ole.js','utf8')
const module=adjustMDB(input,'ole.js').replace(/^import .*$/gm,'').replace('export function readOLE','function readOLE')
const readOLE=vm.runInNewContext(module+'\nreadOLE',{Buffer})
const longSize=0x01000003
const inline=pack(u32(0x80000000+longSize),fill(8),fill(longSize))
inline[inline.length-1]=27
assert.equal(readOLE(inline).length,longSize)
assert.equal(readOLE(inline).at(-1),27)
assert.throws(()=>readOLE(pack(u32(9),u32(1),u32(0)),null,{findPageRow:()=>fill(5)}))
console.log('PASS',pass,'generated drawings, archive nesting, project boundaries, GBK, invalid files, OLE lengths and association allowlist')

// Integrated renderer regression: negative-plane IDs and native sphere bodies.
vm.runInThisContext(fs.readFileSync('app/web/cad-3d.js','utf8'),{filename:'cad-3d'})
const boardFields={}
for(const [i,id] of [0x1000001,0x1040001,0x1010001,0x1040002,0x1010002,0x1040003,0x100ffff].entries()){
 const k='V9_STACK_LAYER'+i+'_'
 boardFields[k+'LAYERID']=String(id)
 boardFields[k+'NAME']='Layer'+i
 boardFields[k+(i%2===0?'COPTHICK':'DIELHEIGHT')]=i%2===0?'1.4mil':'20mil'
}
const sourceBoard={units:'mil',boardFields,outline:[{x:0,y:0},{x:1000,y:0},{x:1000,y:800},{x:0,y:800}],
 pads:[{fields:{X:'82mil',Y:'84mil',XSIZE:'20mil',YSIZE:'20mil',SHAPE:'ROUND',LAYER:'MULTILAYER'}}],
 bodies:[{fields:{'MODEL.MODELTYPE':'3','MODEL.SPHERE.RADIUS':'15mil','MODEL.2D.X':'200mil','MODEL.2D.Y':'245mil','MODEL.3D.DZ':'40mil'}}]}
const pcb3d=PowerTestCad3D.computeBoard(sourceBoard)
assert.equal(pcb3d.stats.nativeBodies,1)
assert.equal(pcb3d.stats.sphereBodies,1)
assert.deepEqual(pcb3d.stats.physicalLayers.stack.layers.map(l=>l.id).filter(Boolean),['TOP','INTERNALPLANE1','INTERNALPLANE2','BOTTOM'])
assert.ok(pcb3d.meshes.length>3)
assert.ok(pcb3d.meshes.every(mesh=>mesh.boundingBox.min.concat(mesh.boundingBox.max).every(Number.isFinite)))
const unlisted=PowerTestCad3D.computeBoard({...sourceBoard,boardFields:{...boardFields,V9_STACK_LAYER2_LAYERID:'12345'}})
assert.ok(unlisted.stats.physicalLayers.warnings.some(s=>s.includes('未识别的铜层')))
console.log('PASS combined 3D renderer, internal planes, unknown layers, finite meshes and a sphere')

// The dense artwork path must remain visible, aligned and bounded.
const ink=Array.from({length:750},(_,i)=>{
  const x=50+i%30*28,y=80+Math.floor(i/30)*25
  return {fields:{X1:x+'mil',X2:(x+16)+'mil',Y1:y+'mil',Y2:y+'mil',WIDTH:'3mil',LAYER:'BOTTOMOVERLAY'}}
})
const artwork=PowerTestCad3D.computeBoard({...sourceBoard,tracks:ink})
assert.equal(artwork.stats.silkBatches.BOTTOMOVERLAY.primitives,ink.length)
assert.ok(artwork.stats.silkBatches.BOTTOMOVERLAY.groups>1)
assert.ok(artwork.meshes.length>pcb3d.meshes.length)
console.log('PASS 750 silkscreen strokes in bounded batches')

// A small gap can be covered by overlapping stroke widths. A wider one
// must keep the outline open. Copper or component artwork never closes it.
const {Outline}=await import('../compat/outline.js')
function legacyOutline(gap,opts={}){
 const outline=new Outline()
 outline.add('Pad',{X:'52mil',Y:'35mil'})
 for(const [x1,y1,x2,y2] of [[0,0,110,0],[110,0,110,80],[110,80,0,80],[0,80,0,43],[0,45,0,gap]]){
  outline.add('Track',{X1:x1,Y1:y1,X2:x2,Y2:y2,LAYER:'KEEPOUT',WIDTH:'8mil',...opts})
 }
 return outline.preview()
}
assert.ok(legacyOutline(0).outline.length>=4)
assert.ok(legacyOutline(3).label.includes('估算'))
assert.equal(legacyOutline(6),undefined)
assert.equal(legacyOutline(0,{LAYER:'TOP'}),undefined)
assert.equal(legacyOutline(0,{COMPONENT:0}),undefined)
console.log('PASS overlapping mechanical strokes, genuine gaps and unrelated copper')

await import('./bitmaps.mjs')

// Regressions for an omitted default page, an active custom page,
// a portrait and a sheet with model fields at the coordinate origin.
{
 const prototype=(opts,fields=[])=>writeStreams(new Map([['FileHeader',join([
  property('|HEADER=Protel for Windows - Schematic Capture Binary File Version 5.0'),
  property('|RECORD=31|'+opts),
  property('|RECORD=27|LOCATIONCOUNT=2|X1=25|Y1=25|X2=100|Y2=75'),
  ...fields.map(property)
 ])]]))
 const placed=prototype('CUSTOMX=1000|CUSTOMY=800|BORDERON=T',[
  '|RECORD=1|LOCATION.X=1075|LOCATION.Y=100|LIBREFERENCE=Connector|PARTCOUNT=3|CURRENTPARTID=1',
  '|RECORD=14|OWNERINDEX=2|OWNERPARTID=1|LOCATION.X=1050|LOCATION.Y=90|CORNER.X=1090|CORNER.Y=140',
  '|RECORD=14|OWNERINDEX=2|OWNERPARTID=2|LOCATION.X=30|LOCATION.Y=40|CORNER.X=50|CORNER.Y=50',
  '|RECORD=34|OWNERINDEX=2|OWNERPARTID=-1|LOCATION.X=1070|LOCATION.Y=142|NAME=Designator|TEXT=J16',
  '|RECORD=41|OWNERINDEX=2|OWNERPARTID=-1|LOCATION.X=1060|LOCATION.Y=75|NAME=Comment|TEXT=LCD',
  '|RECORD=48|OWNERINDEX=2|OWNERPARTID=-1',
  '|RECORD=41|OWNERINDEX=7|NAME=Spice Prefix|TEXT=MODEL_ONLY|LOCATION.X=400|LOCATION.Y=190',
  '|RECORD=2|OWNERINDEX=2|LOCATION.X=1050|LOCATION.Y=120|OWNERPARTID=1|PINLENGTH=10|PINCONGLOMERATE=58',
  '|RECORD=41|OWNERINDEX=9|NAME=HiddenNetName|TEXT=HIDDEN_ONLY'
 ])
 const source=Buffer.from(placed)
 const sheet=await parse(placed,'Default.SchDoc')
 try{
  assert.deepEqual(sheet.sourceViewBox,{x:0,y:0,width:1150,height:760})
  assert.equal(sheet.components[0].designator,'J16')
  assert.equal(sheet.components[0].comment,'LCD')
  assert.ok(sheet.components[0].sourceBounds.x>=1039)
  assert.match(sheet.svg,/J16/);assert.match(sheet.svg,/LCD/)
  assert.doesNotMatch(sheet.svg,/MODEL_ONLY|HIDDEN_ONLY/)
  assert.deepEqual(Buffer.from(placed),source)
 }finally{PowerTestCad.dispose(sheet)}
 for(const [options,w,h,ro] of [
   ['SHEETSTYLE=0|WORKSPACEORIENTATION=1',760,1150,false],
   ['SHEETSTYLE=1|CUSTOMX=800|CUSTOMY=600|USECUSTOMSHEET=T',800,600,false],
   ['SHEETSTYLE=99|CUSTOMX=720|CUSTOMY=480',720,480,true],
   ['SHEETSTYLE=0|USECUSTOMSHEET=T|CUSTOMX=0|CUSTOMY=10',1150,760,true]
 ]){
  const page=await parse(prototype(options),'Paper.SchDoc')
  assert.equal(page.sourceViewBox.width,w)
  assert.equal(page.sourceViewBox.height,h)
  assert.equal(!!page.compatReadOnly,ro)
  PowerTestCad.dispose(page)
 }
 const extended=await parse(prototype('SHEETSTYLE=0',[
  '|RECORD=27|LOCATIONCOUNT=2|X1=-40|Y1=75|X2=140|Y2=75',
  '|RECORD=30|LOCATION.X=400|LOCATION.Y=600|CORNER.X=800|CORNER.Y=860|FILENAME=outside.bmp'
 ]),'Outside.SchDoc')
 assert.ok(extended.sourceViewBox.x< -40&&extended.sourceViewBox.height>860)
 assert.equal(extended.sheetFrame.paperHeight,760)
 assert.equal(extended.sheetFrame.paperWidth,1150)
 assert.ok(extended.warnings.some(w=>w.includes('图框外')))
 PowerTestCad.dispose(extended)
 console.log('PASS default and custom pages, off-paper drawings, alternate parts and model metadata')
}
