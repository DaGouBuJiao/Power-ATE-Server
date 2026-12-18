// Non-destructive optional rendering regression run. Provide paths on the command line.
// Runs only inside a fresh local library. No fixture files are bundled with the app.
const { _electron } = require('playwright-core')
const fs = require('node:fs')
const path = require('node:path')
const crypto = require('node:crypto')
const assert = require('node:assert/strict')
const exe=path.resolve(process.env.BUNDLE||'dist/图纸.app','Contents/MacOS/Drawings')
async function run(){
 const args=process.argv.slice(2)
 assert.ok(args.length,'请提供一份或多份待测试的原理图、PCB 或 CAD 文件')
 const files=new Map()
 for(const f of args){
   const digest=crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex')
   if(!files.has(digest))files.set(digest,path.resolve(f))
 }
 const app=await _electron.launch({executablePath:exe,env:{...process.env,POWERTEST_DRAWINGS_QA:'fresh'}})
 const dir=await app.evaluate(({app})=>app.getPath('userData'))
 assert.ok(path.basename(dir).startsWith('drawings-review-'))
 const errors=[],counts={}
 let success=0,idx=0
 try{
  const win=await app.firstWindow()
  win.on('pageerror',e=>errors.push(e.message))
  win.setDefaultTimeout(18000)
  await win.waitForSelector('#mac-zero:visible')
  for(const [hash,file] of files){
   idx++
   const before=await win.evaluate(()=>{
     window.previousTestDrawing=document.querySelector('#cad-svg')?.shadowRoot?.querySelector('svg')
     return window.CadUI.getPerformanceStats().documentId
   })
   const name=path.basename(file)
   const start=performance.now()
   await app.evaluate(({app},p)=>app.emit('open-file',{preventDefault(){}},p),file)
   try{
    await win.waitForFunction(({before,name})=>{
      const current=window.CadUI.getPerformanceStats()
      if(document.title.normalize()!==name.normalize()||!current.documentId||current.documentId===before)return false
      if(document.querySelector('#cad-error:not([hidden])'))return true
      const svg=document.querySelector('#cad-svg')?.shadowRoot?.querySelector('svg')
      return current.kind&&current.exactSvgVisible&&document.querySelector('#cad-loading').hidden&&svg&&svg!==window.previousTestDrawing&&svg.querySelector('path,text,rect,polygon,line,circle,polyline,ellipse,image,use')
    },{before,name})
    const result=await win.evaluate(()=>{
      const {kind,execution}=window.CadUI.getPerformanceStats()
      const svg=document.querySelector('#cad-svg')?.shadowRoot?.querySelector('svg')
      const n=svg?.querySelectorAll('path,text,rect,polygon,line,circle,polyline,ellipse,image,use').length
      const live=svg?.getBoundingClientRect()
      return {kind,execution,n,width:live?.width,height:live?.height,error:document.querySelector('#cad-error:not([hidden])')?.innerText}
    })
    if(!result.kind||!result.n||!result.width||!result.height||result.error)throw Error(JSON.stringify(result).slice(0,250))
    console.log('OK',idx,hash.slice(0,8),result.kind,result.n,result.execution,Math.round(performance.now()-start)+'ms')
    counts[result.kind]=(counts[result.kind]||0)+1
    success++
   }catch(e){console.log('FAIL',idx,name,e.message.slice(0,200));errors.push(e.message)}
  }
  console.log('Rendered',success,'of',files.size,'unique files',counts,'errors',errors.length)
  assert.equal(errors.length,0)
 }finally{
  await app.close()
  if(path.basename(dir).startsWith('drawings-review-'))fs.rmSync(dir,{recursive:true,force:true})
 }
}
run().catch(e=>{console.error(e.message);process.exit(1)})
