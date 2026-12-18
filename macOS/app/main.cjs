'use strict'
const {app,BrowserWindow,Menu,protocol,net,dialog,ipcMain,session,screen,nativeTheme,systemPreferences}=require('electron')
const path=require('node:path'),fs=require('node:fs'),{pathToFileURL}=require('node:url')
const native=require('./drawings.node')
const origin='https://drawings.localhost'
const root=path.join(__dirname,'web')
app.setName('图纸')
const freshTest=process.env.POWERTEST_DRAWINGS_QA==='fresh'
const testing=freshTest||process.defaultApp===true||process.env.POWERTEST_DRAWINGS_QA==='1'
app.setPath('userData',freshTest?fs.mkdtempSync(path.join(app.getPath('temp'),'drawings-review-')):path.join(app.getPath('appData'),testing?'PowerTestDrawings-QA':'PowerTestDrawings'))
const settingsFile=path.join(app.getPath('userData'),'mac-window.json')
let settings={}
try{settings=JSON.parse(fs.readFileSync(settingsFile,'utf8'))}catch{}
const themes=['system','light','dark']
if(!themes.includes(settings.theme))settings.theme='system'
nativeTheme.themeSource=settings.theme
const designTypes=require('./eda-types.json')
const {companions}=require('./project.cjs')
const eda=designTypes.filter(t=>!['dwg','dxf','model3d'].includes(t.kind)).flatMap(t=>t.extensions)
const ext=[...designTypes.flatMap(t=>t.extensions),...'zip pdf xlsx xlsm xls csv tsv ptwave json'.split(' ')]
let win,ready=false,queue=[],loading=false,picking=false,saveTimer,toolbarWidth=0
let actions={},symbolMasks=null
const active=e=>e.sender===win?.webContents && e.senderFrame===e.sender.mainFrame
function save(){
 if(win&&!win.isDestroyed()&&!win.isFullScreen()&&!win.isMinimized()&&!win.isMaximized())settings.bounds=win.getBounds()
 try{fs.writeFileSync(settingsFile,JSON.stringify(settings))}catch{}
}
function scheduleSave(){clearTimeout(saveTimer);saveTimer=setTimeout(save,400)}
function appearance(){
 return {...JSON.parse(native.prefs()),theme:settings.theme,dark:nativeTheme.shouldUseDarkColors,
   fullscreen:!!win?.isFullScreen(),focused:!!win?.isFocused(),glass:Number(process.getSystemVersion().split('.')[0])>=26}
}
function surface(width) {
 if(!win || win.isDestroyed())return
 const prefs=appearance()
 const id=native.sidebar(win.getNativeWindowHandle(),prefs.opaque?0:width)
 if(testing)global.drawingsWindowNumber=id
}
function appearanceChanged(){
 if(!ready || !win || win.isDestroyed())return
 surface(toolbarWidth)
 win.webContents.send('appearance',appearance())
}
function command(action,payload){
 if(!win){show();win.webContents.once('did-finish-load',()=>{if(win)command(action,payload)});return}
 if(win.isMinimized())win.restore()
 if(!win.isVisible())win.show()
 win.webContents.send('command',action,payload)
}
async function flush(){
 if(!ready||loading||!queue.length)return
 loading=true
 try{
  const files=[]
  for(const f of queue.splice(0)){
   try{
    const stat=await fs.promises.stat(f)
    if(!stat.isFile()||stat.size>256*1024*1024)throw Error('请选择不超过 256 MB 的文件')
    const bytes=await fs.promises.readFile(f)
    files.push({name:path.basename(f),bytes,companions:await companions(f,bytes)})
   }catch(e){dialog.showErrorBox('无法打开 '+path.basename(f),e.message)}
  }
  if(files.length&&ready)win.webContents.send('files',files)
 }finally{loading=false;flush()}
}
async function pick(wave=false){
 if(picking||actions.modal)return
 show();picking=true
 try{
  const result=await dialog.showOpenDialog(win,{title:wave?'导入波形':'打开图纸与文档',properties:['openFile','multiSelections'],
    filters:wave?[{name:'示波器波形',extensions:['ptwave','json']}]:[{name:'支持的文件',extensions:ext},{name:'EDA 图纸',extensions:eda},{name:'CAD 与三维模型',extensions:['dwg','dxf','step','stp','stl','igs','iges']},{name:'文档与压缩包',extensions:['pdf','zip','xlsx','xls','xlsm','csv','tsv']}]})
  if(!result.canceled){queue.push(...result.filePaths);flush()}
 }finally{picking=false}
}
app.on('open-file',(e,f)=>{e.preventDefault();queue.push(f);if(app.isReady()){show();flush()}})
ipcMain.on('ready',e=>{if(active(e)){ready=true;appearanceChanged();flush()}})
ipcMain.on('drop-project',(e,paths)=>{
 if(!active(e)||!Array.isArray(paths)||!paths.length||paths.length>2000)return
 if(!paths.every(f=>typeof f==='string'&&path.isAbsolute(f))||!paths.some(f=>/\.(?:prjpcb|prjsch|libpkg)$/i.test(f)))return
 queue.push(...paths);flush()
})
ipcMain.on('pick',(e,wave)=>{if(active(e))pick(wave===true)})
ipcMain.on('sidebar',(e,w)=>{if(active(e)&&Number.isFinite(w)){toolbarWidth=Math.max(0,Math.min(360,Math.round(w)));surface(toolbarWidth)}})
ipcMain.on('theme',(e,theme)=>{if(active(e)&&themes.includes(theme)){nativeTheme.themeSource=settings.theme=theme;save();appearanceChanged()}})
ipcMain.on('wheel-precision',e=>{e.returnValue=active(e)?native.precision():-1})
// A tightly scoped list shared between the picker, bundle declarations and Settings.
const associations=Object.fromEntries(['sch','pcb','cad','model'].map(key=>[key,[]]))
for(const item of designTypes){
 const key=item.kind==='model3d'?'model':['dxf','dwg'].includes(item.kind)?'cad':item.kind
 for(const x of item.extensions){
  const section=key==='archive'?(['prjsch','schlib','lib'].includes(x)?'sch':'pcb'):key
  associations[section].push(x)
 }
}
let assigning=false
ipcMain.handle('handlers',e=>{
 if(!active(e))return {}
 return Object.fromEntries(Object.entries(associations).map(([key,types])=>[key,{
  types,missing:types.filter(x=>native.handler(x,false)!=='owned'),available:app.isPackaged&&!testing
 }]))
})
ipcMain.handle('set-handlers',async(e,group)=>{
 if(!active(e)||assigning||!Object.hasOwn(associations,group)||testing||!app.isPackaged)return ''
 assigning=true
 try{
  for(const x of associations[group]){
   if(!active(e))return ''
   let status=native.handler(x,true),retries=0
   while((status==='pending'||status==='other')&&retries++<600){
    await new Promise(done=>setTimeout(done,150))
    status=native.handler(x,false)
    if(status==='other'&&retries>12)break
   }
   if(status!=='owned')return '未更改 .'+x+' 的打开方式。'+(status.startsWith('error ')?status.slice(6):'可在访达中选择文件，按 ⌘I 设置打开方式。')
  }
  return ''
 }finally{assigning=false}
})
ipcMain.handle('settings',e=>active(e)?appearance():{})
ipcMain.handle('icons',e=>{
 if(!active(e))return {}
 if(!symbolMasks){
  symbolMasks={}
  for(const name of ('sidebar.left square.grid.2x2 list.bullet list.bullet.indent arrow.up.arrow.down magnifyingglass xmark.circle.fill xmark folder folder.badge.plus plus plus.circle clock clock.arrow.circlepath star star.fill tray tray.full doc.on.doc doc.text doc.richtext doc.text.magnifyingglass doc.zipper tablecells cpu memorychip waveform.path.ecg waveform cube cube.transparent square.3.layers.3d square.stack.3d.up pencil.and.ruler ruler pencil.line pencil.and.outline pencil.tip.crop.circle pencil.and.scribble scribble.variable circle.grid.cross chart.xyaxis.line chart.bar.doc.horizontal gearshape gearshape.fill info.circle ellipsis ellipsis.circle square.and.arrow.up arrow.down.doc checkmark chevron.down chevron.up chevron.left chevron.right chevron.forward chevron.backward arrow.counterclockwise arrow.clockwise arrow.uturn.backward arrow.uturn.forward arrow.up.left.and.arrow.down.right arrow.down.right.and.arrow.up.left arrow.up.left.and.down.right.and.arrow.up.right.and.down.left arrow.left.and.right.righttriangle.left.righttriangle.right rectangle.compress.vertical arrowtriangle.left.and.line.vertical.and.arrowtriangle.right viewfinder viewfinder.circle scope rotate.right flip.horizontal eye eye.slash macbook externaldrive internaldrive lock.shield questionmark.circle sun.max moon display laptopcomputer rectangle.grid.1x2 square.stack square.and.pencil arrow.triangle.branch point.topleft.down.to.point.bottomright.curvepath checkmark.circle minus.magnifyingglass plus.magnifyingglass minus magnifyingglass.circle trash tag shippingbox square.on.square folder.fill photo.on.rectangle.angled rectangle.3.group.bubble.left').split(' ')){
    const alias={'folder.badge.plus':'folder','point.topleft.down.to.point.bottomright.curvepath':'arrow.triangle.branch','pencil.line':'pencil','waveform.path.ecg':'waveform','square.stack':'doc.on.doc','doc.richtext':'doc.text','square.3.layers.3d':'square.stack.3d.up','scope':'viewfinder','rotate.right':'arrow.clockwise','flip.horizontal':'arrow.left.and.right'}
   const data=native.symbol(name)||native.symbol(alias[name]||'circle')||native.symbol('circle')
    if(data)symbolMasks[name]='data:image/png;base64,'+data
  }
 }
 return symbolMasks
})
ipcMain.handle('remove',async(e,name,count)=>{
 if(!active(e)||typeof name!=='string')return false
 const result=await dialog.showMessageBox(win,{message:'要从图纸库移除“'+name.slice(0,180)+'”吗？',
 detail:'只移除图纸库中的副本，原文件会保留。'+(count>0?'同时移除从此文件打开的 '+Number(count)+' 个项目。':''),
 buttons:['取消','移除'],cancelId:0,defaultId:0,type:'question'})
 return result.response===1
})
const sortOptions=[['created','添加日期'],['opened','上次打开日期'],['name','名称'],['kind','种类'],['size','大小']]
ipcMain.handle('menu',(e,type,p={})=>{
 if(!active(e)||!p||typeof p!=='object')return null
 return new Promise(resolve=>{
 const item=(id,label,extras={})=>({label,click:()=>resolve(id),...extras})
 const sep={type:'separator'}
 const radio=(id,label,on)=>item(id,label,{type:'radio',checked:on})
 let template=[]
 if(type==='file')template=[item('open','打开'),item('favorite',p.favorite?'取消收藏':'添加到收藏'),sep,item('info','显示简介'),item('copy','复制名称'),item('export','导出副本…'),sep,item('remove','从图纸库移除…')]
 if(type==='sort')template=[...sortOptions.map(([id,label])=>radio(id,label,p.sort===id)),sep,radio('asc','升序',!p.desc),radio('desc','降序',!!p.desc)]
 if(type==='viewer')template=[item('favorite',p.favorite?'取消收藏':'添加到收藏',{enabled:!p.member}),item('info','显示简介'),item('copy','复制名称'),item('export','导出原文件副本…',{enabled:!p.preview}),sep,item('pick','打开其他文件…'),item('library','返回图纸库')]
 if(!template.length){resolve(null);return}
 const menu=Menu.buildFromTemplate(template)
 const opts={window:win,callback:()=>resolve(null)}
 if(Number.isFinite(p.x)&&Number.isFinite(p.y)){opts.x=Math.round(p.x);opts.y=Math.round(p.y)}
 menu.popup(opts)
 })
})
function updateActions(){
 const menu=Menu.getApplicationMenu()
 if(!menu)return
 for(const key of ['find','library','grid','list','info','zoomIn','zoomOut','fit','favorite','layers','mode','save','toggleEdit','remove','side','export']){
  const it=menu.getMenuItemById(key)
  if(it)it.enabled=!!actions[key]&&!actions.modal
 }
 for(const [id,val] of [['grid',actions.asGrid],['list',!actions.asGrid]]){
  const it=menu.getMenuItemById(id);if(it)it.checked=!!val
 }
 const toggle=menu.getMenuItemById('side')
 toggle.label=actions.sideOpen?'隐藏边栏':'显示边栏'
 menu.getMenuItemById('favorite').label=actions.starred?'取消收藏':'添加到收藏'
}
ipcMain.on('actions',(e,a)=>{if(active(e)&&a&&typeof a==='object'){actions=a;updateActions()}})
function historyAction(action){
 if(!win)return
 if(actions.editor&&!actions.textEntry&&!actions.modal)command(action)
 else win.webContents[action]()
}
// Handle document shortcuts before Chromium's default page actions. Native
// text fields keep macOS selection, deletion, composing and undo behavior.
function shortcut(event,input){
 if(input.type!=='keyDown'||!input.meta||input.alt||input.isComposing||actions.modal)return
 const key=input.key.toLowerCase()
 if(input.control&&key!=='s')return
 if(key==='z'&&!input.control&&actions.editor&&!actions.textEntry){
   event.preventDefault();historyAction(input.shift?'redo':'undo');return
 }
 if((key==='backspace'||key==='delete')&&actions.textEntry)return
 const plain={f:'find',l:'layers',e:'toggleEdit',i:'info',d:'favorite','1':'grid','2':'list','3':'mode',
  '0':'fit','=':'zoomIn','+':'zoomIn','-':'zoomOut','[':'library',backspace:'remove',s:'save',',':'settings',o:'pick'}
 const id=input.control?'side':input.shift?({s:'export','+':'zoomIn','?':'help','/':'help'})[key]:plain[key]
 if(!id||actions[id]===false)return
 event.preventDefault()
 if(input.isAutoRepeat&&!['zoomIn','zoomOut'].includes(id))return
 if(id==='pick')pick();else command(id)
}
function menus(){
 const sep={type:'separator'}
 const action=(id,label,accelerator,extra={})=>({id,label,accelerator,click:()=>{command(id);if(extra.type)updateActions()},...extra})
 Menu.setApplicationMenu(Menu.buildFromTemplate([
 {label:'图纸',submenu:[{role:'about',label:'关于图纸'},sep,action('settings','设置…','Cmd+,'),sep,{role:'services',label:'服务'},sep,{role:'hide',label:'隐藏图纸'},{role:'hideOthers',label:'隐藏其他'},{role:'unhide',label:'全部显示'},sep,{role:'quit',label:'退出图纸'}]},
 {label:'文件',submenu:[{label:'打开…',accelerator:'Cmd+O',click:()=>pick()},{label:'导入波形…',click:()=>pick(true)},sep,action('library','返回图纸库','Cmd+['),action('favorite','添加到收藏','Cmd+D'),action('info','显示简介','Cmd+I'),sep,action('save','保存编辑副本…','Cmd+S'),action('export','导出原文件副本…','Cmd+Shift+S'),action('remove','从图纸库移除…','Cmd+Backspace'),sep,{role:'close',label:'关闭窗口'}]},
 {label:'编辑',submenu:[{label:'撤销',accelerator:'Cmd+Z',click:()=>historyAction('undo')},{label:'重做',accelerator:'Cmd+Shift+Z',click:()=>historyAction('redo')},sep,{role:'cut',label:'剪切'},{role:'copy',label:'复制'},{role:'paste',label:'粘贴'},{role:'selectAll',label:'全选'},sep,action('find','查找…','Cmd+F'),action('toggleEdit','编辑属性','Cmd+E')]},
 {label:'显示',submenu:[action('grid','显示为图标','Cmd+1',{type:'checkbox'}),action('list','显示为列表','Cmd+2',{type:'checkbox'}),action('side','显示边栏','Cmd+Ctrl+S'),sep,action('zoomIn','放大','Cmd+='),action('zoomOut','缩小','Cmd+-'),action('fit','适合窗口','Cmd+0'),action('mode','切换 2D / 3D','Cmd+3'),action('layers','图层','Cmd+L'),sep,{role:'togglefullscreen',label:'进入全屏幕',accelerator:'Ctrl+Cmd+F'}]},
 {role:'windowMenu',label:'窗口',submenu:[{role:'minimize',label:'最小化'},{role:'zoom',label:'缩放'},sep,{role:'front',label:'前置全部窗口'}]},
 {role:'help',label:'帮助',submenu:[action('help','图纸使用帮助','Cmd+Shift+/')]}
 ]))
 updateActions()
}
function bounds(){
 const b=settings.bounds
 if(b&&[b.x,b.y,b.width,b.height].every(Number.isInteger)&&b.width>=720&&b.height>=500){
  const display=screen.getDisplayMatching(b).workArea
  if(b.y>=display.y&&b.y<display.y+display.height-80&&b.x+b.width>display.x+200&&b.x<display.x+display.width-200)
    return {...b,width:Math.min(b.width,display.width),height:Math.min(b.height,display.height)}
 }
 const area=screen.getPrimaryDisplay().workArea
 return {width:Math.min(1280,Math.round(area.width*.88)),height:Math.min(820,Math.round(area.height*.88))}
}
// A viewer opened from a native full-screen window returns to that same Space.
let immersive=false,restoreWindow=false,entering=false
ipcMain.on('immersive',(e,on)=>{
 if(!active(e)||immersive===on)return
 immersive=on===true
 if(immersive){
  restoreWindow=!win.isFullScreen()
  if(restoreWindow){entering=true;win.setFullScreen(true)}
 }else if(restoreWindow&&!entering){
  win.setFullScreen(false)
  restoreWindow=false
 }
})
function show(){
 if(win){if(win.isMinimized())win.restore();win.show();win.focus();return}
 const w=win=new BrowserWindow({...bounds(),minWidth:720,minHeight:500,show:false,title:'图纸',
  titleBarStyle:'hiddenInset',trafficLightPosition:{x:22,y:21},vibrancy:'sidebar',visualEffectState:'followWindow',
  backgroundColor:'#00000000',acceptFirstMouse:true,
  webPreferences:{preload:path.join(__dirname,'preload.cjs'),sandbox:true,contextIsolation:true,nodeIntegration:false,spellcheck:false}})
 w.once('ready-to-show',()=>{if(!w.isDestroyed())w.show()})
 w.on('close',save)
 w.on('enter-full-screen',()=>{
  entering=false
  if(!immersive&&restoreWindow){restoreWindow=false;w.setFullScreen(false)}
 })
 w.on('leave-full-screen',()=>{
  if(immersive)w.webContents.send('exit-view')
  immersive=false;restoreWindow=false;entering=false
 })
 w.on('closed',()=>{immersive=false;restoreWindow=false;entering=false;ready=false;win=null;actions={};updateActions()})
 for(const evt of ['move','resize'])w.on(evt,scheduleSave)
 for(const evt of ['focus','blur','enter-full-screen','leave-full-screen','enter-html-full-screen','leave-html-full-screen'])w.on(evt,appearanceChanged)
 w.webContents.on('before-input-event',shortcut)
 w.webContents.setWindowOpenHandler(()=>({action:'deny'}))
 w.webContents.on('will-navigate',e=>e.preventDefault())
 w.webContents.on('will-prevent-unload',e=>{
  if(dialog.showMessageBoxSync(w,{message:'还有未保存的编辑',buttons:['继续编辑','放弃并关闭'],cancelId:0})===1)e.preventDefault()
 })
 w.webContents.on('context-menu',(e,p)=>{
  if(p.isEditable)Menu.buildFromTemplate([{role:'cut',label:'剪切'},{role:'copy',label:'复制'},{role:'paste',label:'粘贴'},{type:'separator'},{role:'selectAll',label:'全选'}]).popup({window:w})
 })
 w.loadURL(origin+'/index.html')
}
app.whenReady().then(()=>{
 protocol.handle('https',req=>{
  const u=new URL(req.url)
  const file=path.resolve(root,'.'+decodeURIComponent(u.pathname))
  if(u.origin!==origin||!file.startsWith(root+path.sep))return new Response('',{status:403})
  return net.fetch(pathToFileURL(file).href)
 })
 session.defaultSession.setPermissionRequestHandler((wc,p,cb)=>cb(false))
 session.defaultSession.webRequest.onBeforeRequest((d,cb)=>cb({cancel:/^(https?|wss?|ftp):/.test(d.url)&&!d.url.startsWith(origin+'/')}))
 session.defaultSession.on('will-download',(e,item,source)=>{
  item.setSaveDialogOptions({title:'保存副本',defaultPath:path.join(app.getPath('downloads'),path.basename(item.getFilename()))})
  item.once('done',(_,state)=>{
   if(!source.isDestroyed())source.send('command','delivery',state)
  })
 })
 nativeTheme.on('updated',appearanceChanged)
 systemPreferences.on('accent-color-changed',appearanceChanged)
 app.on('accessibility-support-changed',appearanceChanged)
 menus();show()
 app.on('activate',show)
})

// Keep the Dock and menu bar available after the last window closes.
app.on('window-all-closed',()=>{})
