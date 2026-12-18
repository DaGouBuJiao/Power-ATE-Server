// Independently compare each early 106-byte PCB pad with the displayed model.
// Run after node build.mjs and pass directly sourced DXP .PcbDoc files.
import {streams,oldPCB} from '../compat/compound.js'
import {alignLegacySectors} from '../compat/dxp.js'
import fs from 'node:fs'
import vm from 'node:vm'
import crypto from 'node:crypto'
import assert from 'node:assert/strict'
globalThis.self=globalThis
globalThis.__POWERTEST_CAD_WORKER__=true
for(const f of ['vendor/altium-parser.min','vendor/cfb.min','eda','cad-core'])
 vm.runInThisContext(fs.readFileSync('app/web/'+f+'.js','utf8'),{filename:f})
const hash=b=>crypto.createHash('sha256').update(b).digest('hex')
let files=0,pads=0,checks=0
const seen=new Set()
for(const file of process.argv.slice(2)){
  const bytes=fs.readFileSync(file),before=hash(bytes)
  if(seen.has(before))continue
  seen.add(before)
  const raw=streams(alignLegacySectors(bytes))
  const data=Buffer.from(raw.get('Pads/Data')||[]),header=raw.get('Pads/Header')
  if(!data.length||header?.length!==4)continue
  const projected=oldPCB(bytes)
  if(projected?.format!=='Protel DXP PCB')continue
  const actual=PowerTestAltium.parseAltiumFile(projected.bytes).document.pads
  const count=Buffer.from(header).readUInt32LE(0)
  assert.equal(actual.length,count)
  const model=await PowerTestCad.parse(bytes,file,{offThread:false})
  try{
    assert.equal(model.compatReadOnly,true)
    assert.ok(model.contentBounds&&model.counts.pads===count&&model.svg.length>400)
    assert.equal(model.format,projected.format)
  }finally{PowerTestCad.dispose(model)}
  let p=0
  for(const pad of actual){
    assert.equal(data[p++],2)
    let geom
    for(let i=0;i<6;i++){
      const size=data.readUInt32LE(p)
      p+=4;const end=p+size
      assert.ok(end<=data.length)
      if(i===4)geom=data.subarray(p,end)
      p=end
    }
    assert.equal(geom.length,106)
    for(const [i,name] of ['X','Y','XSIZE','YSIZE','MIDXSIZE','MIDYSIZE','BOTTOMXSIZE','BOTTOMYSIZE','HOLESIZE'].entries()){
      const rendered=pad.get(name)
      assert.ok(rendered.endsWith('mil'))
      assert.equal(Math.round(parseFloat(rendered)*10000),geom.readInt32LE(13+4*i),file+' '+name)
      checks++
    }
    assert.equal(Number(pad.get('NET')),geom.readUInt16LE(3))
    assert.equal(Number(pad.get('COMPONENT')),geom.readUInt16LE(7))
    assert.equal(pad.get('PLATED')==='TRUE',geom[60]!==0)
    assert.ok(Math.abs(Number(pad.get('ROTATION'))-geom.readDoubleLE(52))<0.00001)
    checks+=4;pads++
  }
  assert.equal(p,data.length)
  assert.equal(hash(bytes),before)
  assert.equal(hash(fs.readFileSync(file)),before)
  files++
}
assert.ok(files&&pads,'请提供含 106 字节焊盘记录的 DXP 板图')
console.log('DXP verification',JSON.stringify({files,pads,checks}))
