import {$,qs,root,setupIcons,get,set,editing,isInput} from './common.js'
import {collection} from './library.js'
import {panels} from './panels.js'
import {viewer} from './viewer.js'
import {previews} from './previews.js'

export function setupDesktop(api){
 const ctx={...api,serial:0,file:null,viewer:false,prefs:{theme:'system'},favorites:new Set(get('favorites',[])),recent:get('recent',{})}
 const mac=window.mac,cad=$('cad-viewer'),doc=$('document-viewer'),toggle=$('mac-toggle'),split=$('mac-splitter')
 let width=get('width',224),side=0,lastSend='',sideLocked=null,frame=0,resizeFrame=0
 let prevId=null,prevView=null,actions={}
 root.dataset.scroll=get('scroll','auto');root.dataset.size=get('size','medium')
 setupIcons()
 ctx.exportFile=async file=>{
  if(!file)return
  if(file.preview){ctx.toast('这是库内预览。要导出原文件，请返回并选择元件库。');return}
  try{ctx.deliverDownload(await ctx.library.getBlob(file.id),file.name)}
  catch(e){ctx.toast(e.message)}
 }
 ctx.favorite=file=>{
  if(!file||file.archive_parent)return
  if(ctx.favorites.has(file.id))ctx.favorites.delete(file.id);else ctx.favorites.add(file.id)
  set('favorites',[...ctx.favorites]);ctx.serial++;sync()
 }
 function appearance(data){
  if(ctx.prefs.dark!==data.dark)window.CadUI.appearance(data.dark)
  ctx.prefs=data
  root.classList.toggle('dark-theme',data.dark)
  root.classList.toggle('window-blur',!data.focused)
  root.classList.toggle('window-full',data.fullscreen)
  root.classList.toggle('mac-opaque',data.opaque||!data.glass)
  root.classList.toggle('mac-motionless',data.motion)
  root.classList.toggle('mac-contrast',data.contrast)
  root.style.setProperty('--accent',data.accent)
  if(data.accent==='#007aff')root.style.setProperty('--accent',data.dark?'#0a84ff':'#007aff')
  const rgb=data.accent.slice(1).match(/../g).map(s=>parseInt(s,16)/255)
  const light=rgb.reduce((l,v,i)=>l+v*[.2126,.7152,.0722][i],0)
  root.style.setProperty('--on-accent',light>.66?'#171719':'#fff')
 }
 mac.settings().then(appearance);mac.appearance(appearance)
 function sidebar(){
  const full=$('app').classList.contains('cad-fullscreen')
  const visible=!full&&(sideLocked??get(ctx.viewer?'sideViewer':'sideLibrary',!ctx.viewer))
  const w=visible?Math.min(width,Math.max(184,innerWidth-(ctx.viewer?536:516))):0
  const dest=visible?$('mac-sidebar-tool'):(ctx.viewer?qs(!cad.hidden?'.cad-viewer-bar .mac-leading':'.document-toolbar .mac-leading'):qs('#mac-home .mac-leading'))
  if(dest&&toggle.parentElement!==dest)dest.append(toggle)
  if(side!==w){
   side=w;root.style.setProperty('--rail',w+'px')
   mac.sidebar(w)
   split.setAttribute('aria-valuenow',String(w))
  }
  $('mac-sidebar').hidden=!visible
  root.classList.toggle('with-sidebar',visible)
  root.classList.toggle('compact',innerWidth-side<760)
  root.classList.toggle('narrow',innerWidth-side<640)
  toggle.setAttribute('aria-expanded',String(visible))
  toggle.setAttribute('aria-label',visible?'隐藏边栏':'显示边栏')
 }
 function toggleSide(){
  if($('app').classList.contains('cad-fullscreen'))return
  sideLocked=!side
  set(ctx.viewer?'sideViewer':'sideLibrary',sideLocked)
  sidebar();updateActions()
 }
 function changeWidth(w){
  width=Math.max(184,Math.min(320,w))
  if(!resizeFrame)resizeFrame=requestAnimationFrame(()=>{resizeFrame=0;sidebar()})
 }
 toggle.onclick=toggleSide
 split.onpointerdown=e=>{if(e.button===0){split.setPointerCapture(e.pointerId);root.classList.add('mac-resizing')}}
 split.onpointermove=e=>{if(split.hasPointerCapture(e.pointerId))changeWidth(e.clientX)}
 split.onlostpointercapture=()=>{root.classList.remove('mac-resizing');set('width',width)}
 split.ondblclick=()=>{changeWidth(224);set('width',width)}
 split.onkeydown=e=>{if(e.key==='ArrowLeft'||e.key==='ArrowRight'){changeWidth(width+(e.key==='ArrowLeft'?-8:8));set('width',width);e.preventDefault()}}
 window.addEventListener('resize',sidebar)
 ctx.panel=panels(ctx)
 ctx.previews=previews(ctx)
 ctx.actions=updateActions
 ctx.sync=sync
 ctx.collection=collection(ctx)
 const lib=ctx.collection
 const view=viewer(ctx)
 function updateActions(){
  if(!ctx.collection)return
  const file=ctx.viewer?ctx.file:lib.selected(),home=!ctx.viewer
  const inCAD=!cad.hidden,is3d=inCAD&&!$('cad-3d-stage').hidden
  const enabled=(id)=>!$(id).hidden&&!$(id).disabled
  const ableZoom=ctx.viewer&&(inCAD||['sheet','pdf'].includes(file?.kind))
  const save=qs('.cad-editor-toolbar .cad-editor-save')
  const full=$('app').classList.contains('cad-fullscreen')
  actions={editor:!!(ctx.viewer&&window.CadUI.isEditing()),textEntry:!!isInput(document.activeElement),modal:$('mac-panel').open||!!editing().promptOpen,library:!home,grid:home,list:home,asGrid:lib.asGrid(),side:!full,sideOpen:side>0,
   info:!!file,export:!!file&&!file.preview,favorite:!!file&&!file.archive_parent,starred:ctx.favorites.has(file?.id),remove:home&&!!file,
   find:home||file?.kind==='archive'||inCAD&&enabled('cad-search-toggle'),zoomIn:ableZoom,zoomOut:ableZoom,fit:ableZoom,
   layers:inCAD&&enabled('cad-layers-toggle'),mode:inCAD&&!$('cad-mode-switch').hidden&&!window.CadUI.isEditing(),
   toggleEdit:inCAD&&!is3d&&!qs('.cad-editor-host-toolbar').hidden&&!qs('.cad-editor-toolbar').hidden,
   save:inCAD&&!is3d&&!save.hidden&&!save.disabled&&!qs('.cad-editor-host-toolbar').hidden}
  const key=JSON.stringify(actions)
  if(key!==lastSend){mac.actions(actions);lastSend=key}
 }
 function sync(){
  ctx.viewer=!cad.hidden||!doc.hidden
  const id=ctx.viewer?window.CadUI.getPerformanceStats()?.documentId:null
  ctx.file=ctx.state.documents.find(d=>d.id===id)||null
  if(prevView!==ctx.viewer||id!==prevId){
   sideLocked=null
   if($('cad-layers').open)$('cad-layers').close()
   if(id&&ctx.file){
    ctx.recent[id]=Date.now();set('recent',ctx.recent);ctx.serial++
   }
   if(prevView&&!ctx.viewer){
    const prev=prevId
    requestAnimationFrame(()=>{if(ctx.viewer)return;const row=$('mac-file-'+prev);if(row){lib.select(prev,true);row.scrollIntoView({block:'nearest'})}})
   }
   prevView=ctx.viewer;prevId=id
   if(id)document.title=(ctx.file?.name||'图纸')
   else document.title='图纸'
  }
  $('mac-home').hidden=ctx.viewer
  $('page-drawings').classList.toggle('mac-library-mode',!ctx.viewer)
  const error=$('cad-page-error')
  if(!ctx.viewer) {
   if(error.parentElement!==$('mac-home'))qs('#mac-home header').after(error)
  }else if(error.parentElement!==qs('.drawings-content'))qs('.drawings-content').prepend(error)
  root.classList.toggle('mac-busy',ctx.state.busy)
  sidebar();lib.render();view.update();updateActions()
 }
 const schedule=()=>{if(!frame)frame=requestAnimationFrame(()=>{frame=0;sync()})}
 const obs=new MutationObserver(schedule)
 for(const el of [cad,doc,$('app'),$('mac-panel'),$('cad-layers'),$('cad-3d-stage'),$('cad-mode-switch'),$('cad-layers-toggle'),$('cad-search-toggle'),qs('.cad-editor-host-toolbar'),qs('.cad-editor-toolbar'),qs('.cad-editor-toolbar .cad-editor-save'),qs('.cad-editor-dialog-backdrop')]){
  obs.observe(el,{attributes:true,attributeFilter:['open','hidden','class','disabled']})
 }
 $('mac-settings').onclick=()=>ctx.panel('settings')
 $('mac-help').onclick=()=>ctx.panel('help')
 for(const type of ['focusin','focusout'])document.addEventListener(type,schedule)
 function command(action,payload){
  if(action==='delivery'){
   if(payload==='completed')ctx.toast('副本已导出')
   if(payload==='interrupted')ctx.toast('导出中断，请检查目标文件夹后重试')
   return
  }
  if(action==='remove'&&isInput(document.activeElement))return
  if($('mac-panel').open||editing().promptOpen||actions[action]===false)return
  const file=ctx.viewer?ctx.file:lib.selected()
  switch(action){
   case 'settings':case 'help':ctx.panel(action);break
   case 'side':toggleSide();break
   case 'info':if(file)ctx.panel('info',file);break
   case 'favorite':ctx.favorite(file);break
   case 'export':ctx.exportFile(file);break
   case 'remove':lib.remove(file);break
   case 'library':window.CadUI.library();break
   case 'grid':case 'list':lib.setLayout(action);break
   case 'find':if(!ctx.viewer)lib.focus();else view.act(action);break
   default:if(ctx.viewer)view.act(action)
  }
 }
 mac.command(command)
 document.addEventListener('keydown',e=>{
  if(e.isComposing||$('mac-panel').open||editing().promptOpen)return
  let handled=false
  if(ctx.viewer)handled=view.keys(e)
  else if(!e.altKey&&!e.ctrlKey&&!e.metaKey&&!isInput(e.target)&&e.target!==split){
   if(['ArrowDown','ArrowUp','ArrowLeft','ArrowRight','Home','End'].includes(e.key)&&e.target!==$('mac-files')){
    lib.move(e.key);handled=true
   }
  }
  if(!handled&&e.metaKey&&!e.ctrlKey&&!e.altKey&&!isInput(e.target)&&e.key==='+'){command('zoomIn');handled=true}
  if(handled){e.preventDefault();e.stopImmediatePropagation()}
 },true)
 const inbox=[]
 let draining=false
 async function deliver(){
  if(draining||!inbox.length)return
  if(ctx.state.busy||editing().busy||editing().saving||editing().promptOpen||$('mac-panel').open){
   setTimeout(deliver,150);return
  }
  draining=true
  const files=inbox.shift()
  try{await ctx.importFiles(files.map(f=>{
   const file=new File([f.bytes],f.name)
   if(f.companions?.length)file.companions=f.companions.map(item=>({name:item.name,blob:new Blob([item.bytes])}))
   return file
  }))}finally{draining=false;if(inbox.length)setTimeout(deliver,60)}
 }
 mac.receive(files=>{
  if(!files.length)return
  inbox.push(files)
  if($('mac-panel').open)$('mac-panel').close()
  deliver()
 })
 sync()
 return {sync,resetFilter:()=>lib.navigate('all'),prepareImport:lib.prepareImport}
}
