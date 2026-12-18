// Optional real-file check. Read only. The source archive carries no input drawings.
// node test/sheets.mjs path/to/sample.SchDoc [path/to/another.SchDot ...]
import fs from 'node:fs'
import vm from 'node:vm'
import crypto from 'node:crypto'
import assert from 'node:assert/strict'
globalThis.self=globalThis
globalThis.__POWERTEST_CAD_WORKER__=true
for(const f of ['vendor/altium-parser.min','vendor/cfb.min','eda','cad-core'])
 vm.runInThisContext(fs.readFileSync('app/web/'+f+'.js','utf8'),{filename:f})
const seen=new Set()
const stats={sheets:0,components:0,anchors:0,visibleAnchors:0,locatable:0,images:0,visibleImages:0,linked:0,extended:0,stacked:0}
const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex')
const inside=(frame,x,y)=>x>=frame.x-.01&&x<=frame.x+frame.width+.01&&y>=frame.y-.01&&y<=frame.y+frame.height+.01
const box=tag=>Object.fromEntries([...tag.matchAll(/\b(x|y|width|height)="(-?[0-9.]+)"/g)].map(([,k,v])=>[k,Number(v)]))
assert.ok(process.argv.length>2,'请传入原理图路径')
for(const file of process.argv.slice(2)){
 const bytes=fs.readFileSync(file),digest=sha(bytes)
 if(seen.has(digest))continue
 seen.add(digest)
 const m=await PowerTestCad.parse(bytes,file,{offThread:false})
 try{
  assert.equal(m.kind,'sch')
  const source=m.sourceViewBox,clip=box(m.svg.match(/<clipPath id="altium-sheet-paper"><rect[^>]+>/)?.[0]||'')
  assert.ok(Math.abs(source.width-clip.width)<.001&&Math.abs(source.height-clip.height)<.001)
  stats.sheets++;stats.components+=m.components.length
  if(m.sheetFrame?.note)stats.extended++
  const counts=new Map()
  for(const tag of m.svg.matchAll(/<text data-record="41"[^>]*transform="translate\(([^)]+)\)/g)){
   const key=tag[1]
   counts.set(key,1+(counts.get(key)||0))
  }
  if([...counts.values()].some(n=>n>=4))stats.stacked++
  for(const c of m.components){
   const p=c.position
   if(p&&Number.isFinite(p.x)&&Number.isFinite(p.y)){
    stats.anchors++
    if(inside(source,p.x,p.y)&&inside(clip,clip.x+p.x-source.x,clip.y+source.y+source.height-p.y))stats.visibleAnchors++
    else console.log('outside anchor',digest.slice(0,8),c.id)
   }
   if(c.bounds){
     const b=PowerTestCad.locate(m,{componentId:c.id})
     if(b.width>0&&b.height>0&&[b.x,b.y,b.width,b.height].every(Number.isFinite)&&
       b.x+b.width>=clip.x&&b.y+b.height>=clip.y&&b.x<=clip.x+clip.width&&b.y<=clip.y+clip.height)stats.locatable++
     else console.log('outside focus box',digest.slice(0,8),c.id)
   }else console.log('missing focus',digest.slice(0,8),c.id)
  }
  let images=0
  for(const img of m.svg.matchAll(/<image\b[^>]+>/g)){
   const a=box(img[0])
   if(!(a.width>0&&a.height>0))continue
   images++
   assert.match(img[0],/href="data:image\//)
   if(inside(clip,a.x,a.y)&&inside(clip,a.x+a.width,a.y+a.height))stats.visibleImages++
   else console.log('outside image',digest.slice(0,8))
  }
  stats.images+=m.counts.embeddedImages||0
  if(images!==m.counts.embeddedImages)console.log('image count differs',digest.slice(0,8),images,m.counts.embeddedImages)
  if(m.warnings.some(s=>s.includes('外部图片')))stats.linked++
  assert.equal(sha(bytes),digest)
  assert.equal(sha(fs.readFileSync(file)),digest)
 }finally{PowerTestCad.dispose(m)}
}
console.log('Sheet viewport',JSON.stringify(stats))
assert.equal(stats.anchors,stats.visibleAnchors)
assert.equal(stats.locatable,stats.components)
assert.equal(stats.visibleImages,stats.images)
