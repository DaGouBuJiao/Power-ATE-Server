const fs=require('fs'),vm=require('vm')
const crypto=require('node:crypto')
globalThis.self=globalThis
globalThis.__POWERTEST_CAD_WORKER__=true
for(const n of ['vendor/altium-parser.min','vendor/cfb.min','eda','cad-core'])
 vm.runInThisContext(fs.readFileSync('app/web/'+n+'.js','utf8'),{filename:n})
// Generate board meshes without opening a WebGL context. External STEP
// geometry is tested in the running UI and is not included in these totals.
vm.runInThisContext(fs.readFileSync('app/web/cad-3d.js','utf8'),{filename:'cad3d.js'})
;(async()=>{
 const rows=[],seen=new Set()
 if(process.argv.length<3)throw Error('请传入待检查的 PCB 图纸')
 for(const file of process.argv.slice(2)){
  const hash=crypto.createHash('sha256').update(fs.readFileSync(file)).digest('hex')
  if(!seen.has(hash)){rows.push({file,hash});seen.add(hash)}
 }
 let passed=0,errors=0,empty=0,mo=0,sp=0
 for(let {file,hash} of rows){
   try{
    console.log('start',hash.slice(0,8),file.split('/').pop()); const start=performance.now();const m=await PowerTestCad.parse(fs.readFileSync(file),file,{offThread:false})
    const s=await PowerTestCad.get3DBoardSource(m)
    PowerTestCad.dispose(m)
    if(s.outline?.length<3){empty++;console.log('NO-OUTLINE',hash.slice(0,8),file.split('/').pop(),s.outline?.length);continue}
    const b=PowerTestCad3D.computeBoard(s)
    const sphereCount=s.bodies.filter(k=>k.fields['MODEL.MODELTYPE']==='3').length
    if((b.stats.sphereBodies||0)!==sphereCount)throw Error('spheres expected '+sphereCount+' vs '+b.stats.sphereBodies)
    console.log('3D',hash.slice(0,8),b.meshes.length,'meshes',b.stats.nativeBodies,'native',b.stats.sphereBodies||0,'spheres',Math.round(performance.now()-start)+'ms',JSON.stringify(b.stats.silkBatches||{}))
    if(!b.meshes.length||b.meshes.some(m=>m.boundingBox.min.concat(m.boundingBox.max).some(v=>!Number.isFinite(v))))throw Error('no valid meshes')

    passed++;mo+=b.stats.nativeBodies;sp+=b.stats.sphereBodies||0
   }catch(e){console.log('ERR',hash.slice(0,8),file.split('/').pop(),e.stack.slice(0,181).replace(/\n/g,' '));errors++}
 }
 console.log('TOTAL',rows.length,'3D ok',passed,'no outline',empty,'fail',errors,'bodies',mo,'sphere',sp)
 if(errors)process.exitCode=1
})().catch(e=>{console.log(e.message);process.exit(1)})
