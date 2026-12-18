// Scope check for PCB files with pads: a nonempty SVG can still show
// only a misplaced board outline. Test the initial camera in SVG space.
import assert from 'node:assert/strict'
import fs from 'node:fs'
import vm from 'node:vm'
import crypto from 'node:crypto'
globalThis.self=globalThis
globalThis.__POWERTEST_CAD_WORKER__=true
for(const f of ['vendor/altium-parser.min','vendor/cfb.min','eda','cad-core'])
 vm.runInThisContext(fs.readFileSync('app/web/'+f+'.js','utf8'),{filename:f})
const seen=new Set()
let pads=0,boardsWithPads=0,centered=0,visible=0
for(const file of process.argv.slice(2)){
 const b=fs.readFileSync(file),hash=crypto.createHash('sha256').update(b).digest('hex')
 if(seen.has(hash))continue
 seen.add(hash)
 const m=await PowerTestCad.parse(b,file,{offThread:false})
 try{
  assert.equal(m.kind,'pcb')
  const view=PowerTestCad.fitBounds(m,{fit:'board'}),src=m.sourceViewBox
  assert.ok(view&&view.width>0&&view.height>0)
  const z=await PowerTestCad.get3DBoardSource(m)
  if(!z.pads.length)continue
  boardsWithPads++
  let inside=0
  for(const p of z.pads){
   const x=parseFloat(p.fields.X)-src.x,y=src.y+src.height-parseFloat(p.fields.Y)
   if(x>=view.x&&x<=view.x+view.width&&y>=view.y&&y<=view.y+view.height)inside++
  }
  pads+=z.pads.length;visible+=inside
  assert.ok(inside>0,'没有焊盘中心落在初始视野内 '+hash.slice(0,8))
  if(m.detachedOutline){
   centered++
   assert.equal(inside,z.pads.length)
   assert.equal(z.outline.length,0)
   assert.equal(m.boardBounds,null)
   assert.equal(m.coverage.supports3d,false)
   assert.ok(m.warnings.some(w=>w.includes('板框与电路分离')))
  }
 }finally{PowerTestCad.dispose(m)}
}
assert.ok(seen.size)
console.log('PCB viewport',JSON.stringify({boards:seen.size,boardsWithPads,centered,pads,visible}))
