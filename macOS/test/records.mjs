import {streams} from '../compat/compound.js'
import {Binary} from '../compat/common.js'
import fs from 'fs'
import crypto from 'node:crypto'
// Cross-check document counts using the original CFB streams. This does not
// validate all geometry, editing, manufacturing data or Altium DRC results.
import vm from 'node:vm'
if(process.argv.length<3)throw Error('请指定原理图或 PCB 文件')
globalThis.self=globalThis
globalThis.__POWERTEST_CAD_WORKER__=true
for(const n of ['vendor/altium-parser.min','vendor/cfb.min','eda','cad-core']){
 vm.runInThisContext(fs.readFileSync('app/web/'+n+'.js','utf8'),{filename:n})
}
const lines=[],hashes=new Set()
for(const file of process.argv.slice(2)){
 const b=fs.readFileSync(file),hash=crypto.createHash('sha256').update(b).digest('hex')
 if(hashes.has(hash))continue
 hashes.add(hash)
 const row={file,hash,expected:{},verified:[],mismatch:[]}
 lines.push(row)
 try{
  const model=await PowerTestCad.parse(b,file,{offThread:false})
  row.actual=model.counts
  row.kind=model.kind;row.format=model.format;row.preview=model.compatReadOnly===true
  row.svg=model.svg.length
  if(!model.contentBounds||model.svg.length<400)row.blank=true
  if(b[0]===208&&b[1]===207){
   const m=streams(b)
   if(model.kind==='pcb'){
    for(const key of 'Nets Components Tracks Pads Vias Arcs Texts Fills Polygons Regions'.split(' ')){
      const header=m.get(key+'6/Header')||m.get(key+'5/Header')||m.get(key+'/Header')
      if(!header||header.length!==4)continue
      const count=header.readUInt32LE(0)
      row.expected[key.toLowerCase()]=count
    }
    const v=m.get('FileVersionInfo/Data')?.toString('latin1')||''
    row.versionTags=Array.from(v.matchAll(/\|VER\d+=([\d,]+)/g),match=>match[1].split(',').slice(0,30).map(n=>String.fromCharCode(+n)).join('')).slice(-1)
   }else{
    const fh=m.get('FileHeader'),r=new Binary(fh),counts={components:0,wires:0}
    while(r.left){
     const field=r.u32(),len=field&0xffffff,tag=field>>>24
     const raw=r.take(len)
     if(tag!==0)continue
     const a=raw.toString('latin1')
     if(/\|RECORD=1(?:\||\x00|$)/i.test(a))counts.components++
     if(/\|RECORD=27(?:\||\x00|$)/i.test(a))counts.wires++
    }
    row.expected=counts
    row.minor=fh.subarray(0,255).toString('latin1').match(/MinorVersion=(\d+)/i)?.[1]||'-'
   }
   const diff=row.mismatch
   for(const [k,n] of Object.entries(row.expected)){
     if(n!==model.counts[k])diff.push([k,n,model.counts[k]])
     else row.verified.push(k)
   }
   if(diff.length)console.log('DIFF',file,JSON.stringify(diff).slice(0,180))
   if(row.blank)console.log('BLANK',file)
  }
  PowerTestCad.dispose(model)
 }catch(e){console.log('ERR',file,e.message.slice(0,150));row.error=e.message}
}
const failed=lines.filter(f=>f.error||f.blank||f.mismatch.length)
console.log(JSON.stringify({files:lines.length,compared:lines.filter(r=>r.verified.length).length,
  matchedCounts:lines.reduce((n,r)=>n+r.verified.length,0),failed:failed.length}))
if(failed.length)process.exitCode=1
