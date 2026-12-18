// Run from the project root with node test/release.cjs. Uses its own temporary library.
const { _electron } = require('playwright-core')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const cp = require('node:child_process')
const exe = path.resolve(process.env.BUNDLE||'dist/图纸.app','Contents/MacOS/Drawings')
async function run(){
 const app=await _electron.launch({executablePath:exe,env:{...process.env,POWERTEST_DRAWINGS_QA:'fresh'}})
 const win=await app.firstWindow()
 const errors=[]
 win.on('pageerror',e=>errors.push(e.message))
 win.setDefaultTimeout(7000)
 const wait=n=>win.waitForTimeout(n)
 const snap=async name=>{
  if(!process.env.PREVIEW)return
  await wait(650)
  const id=await app.evaluate(()=>global.drawingsWindowNumber)
  cp.execFileSync('/usr/sbin/screencapture',['-x','-o','-l',String(id),path.resolve(process.env.PREVIEW,name+'.png')])
 }
 const cmd=async keyCode=>{
  await app.evaluate(({BrowserWindow},keyCode)=>{
   const wc=BrowserWindow.getAllWindows()[0].webContents
   for(const type of ['keyDown','keyUp'])wc.sendInputEvent({type,keyCode,modifiers:['meta']})
  },keyCode)
  await wait(260)
 }
 const appInfo=await app.evaluate(({app})=>[app.getName(),app.getVersion(),app.getPath('userData')])
 assert.equal(await app.evaluate(({app})=>app.isPackaged),true)
 assert.ok(path.basename(appInfo[2]).startsWith('drawings-review-'))
 try{
  await win.waitForSelector('#mac-zero:visible')
  await win.bringToFront()
  await win.evaluate(()=>window.mac.theme('light'))
  await snap('首页')
  await win.locator('#mac-settings').click()
  await win.waitForFunction(()=>document.querySelectorAll('.mac-handler').length===4)
  const handlers=await win.evaluate(()=>window.mac.handlers())
  assert.deepEqual(Object.keys(handlers),['sch','pcb','cad','model'])
  assert.ok(Object.values(handlers).every(g=>g.available===false))
  assert.ok(!Object.values(handlers).flatMap(g=>g.types).some(x=>['pdf','xlsx','xls','zip','csv','ptwave'].includes(x)))
  await win.locator('.mac-theme.dark').click()
  await win.waitForSelector('html.dark-theme')
  await win.keyboard.press('Escape')
  await snap('深色外观')
  await win.evaluate(()=>window.mac.theme('system'))
  const csv=path.join(appInfo[2],'示例.csv')
  fs.writeFileSync(csv,'Name,Value\nC100,10uF\nR12,10K')
  await app.evaluate(({app},p)=>app.emit('open-file',{preventDefault(){}},p),csv)
  await win.waitForSelector('.document-cell')
  assert.match(await win.locator('#document-sheet-grid').innerText(),/C100/)
  await win.locator('#document-back').click()
  await win.waitForSelector('.mac-file')
  await win.locator('.mac-file').click()
  await cmd('D');assert.equal(await win.locator('[data-group=star] small').textContent(),'1')
  await cmd('2');assert.equal(await win.locator('#mac-table').getAttribute('data-layout'),'list')
  await cmd('F');assert.equal(await win.evaluate(()=>document.activeElement.id),'mac-query')
  await win.keyboard.type('xyz')
  assert.equal(await win.locator('#mac-zero-title').textContent(),'未找到匹配的文件')
  await win.keyboard.press('Escape')
  const sizes=[[720,500],[760,552],[860,640],[1000,680],[1240,800]]
  for(const [width,height] of sizes){
   await app.evaluate(({BrowserWindow},s)=>BrowserWindow.getAllWindows()[0].setSize(...s),[width,height])
   await wait(180)
   const overflow=await win.evaluate(()=>[...document.querySelectorAll('#mac-home button,#mac-query,#mac-toggle')].some(el=>{
    if(!el.offsetWidth)return false
    const r=el.getBoundingClientRect()
    return r.left<0||r.right>innerWidth+1||r.bottom>innerHeight+1
   }))
   assert.equal(overflow,false,'bounds '+width)
  }
  await cmd('1')
  const again=app.waitForEvent('window',{timeout:6000})
  await app.evaluate(({BrowserWindow,app})=>{BrowserWindow.getAllWindows()[0].close();setTimeout(()=>app.emit('activate'),200)})
  const second=await again
  second.setDefaultTimeout(8000)
  await second.waitForSelector('.mac-file',{timeout:6000})
  assert.equal(await second.locator('[data-group=star] small').textContent(),'1')
  const board=path.join(appInfo[2],'微型板.PCB')
  fs.writeFileSync(board,'PCB FILE 4\nFT\n100 100 500 100 12 1 0\nFT\n500 100 500 230 12 1 0\nENDPCB\n')
  const openBoard=async()=>{
   await app.evaluate(({app},p)=>app.emit('open-file',{preventDefault(){}},p),board)
   await second.waitForFunction(()=>document.title==='微型板.PCB'&&window.CadUI.getPerformanceStats().kind==='pcb'&&document.querySelector('#cad-svg')?.shadowRoot?.querySelector('svg'))
   assert.match(await second.innerText('body'),/只读/)
   await second.locator('.cad-back').first().click()
   await second.waitForSelector('.mac-file:visible')
  }
  await openBoard()
  await openBoard()
  assert.equal(await second.locator('.mac-file').count(),2)
  assert.deepEqual(errors,[])
  console.log('PASS',appInfo.slice(0,2),'library, appearance, keyboard, sizing, reopen, file groups, read-only legacy and dedup')
 }finally{
  await app.close()
  if(path.basename(appInfo[2]).startsWith('drawings-review-'))fs.rmSync(appInfo[2],{recursive:true,force:true})
 }
}
run().catch(e=>{console.error(e);process.exit(1)})
