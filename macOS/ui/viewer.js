import {$,qs,root,icon,b,at,node,editing,isInput} from './common.js'
import {directorySearch} from './directory.js'
export function viewer(ctx){
 const cad=$('cad-viewer'),doc=$('document-viewer'),layers=$('cad-layers')
 const bar=qs('.cad-viewer-bar'),docbar=qs('.document-toolbar')
 const editor=qs('.cad-editor-host-toolbar')
 const search=$('cad-search'),input=$('cad-search-input'),results=$('cad-search-results')
 bar.classList.add('mac-titlebar','mac-bar')
 docbar.classList.add('mac-titlebar','mac-bar')
 for(const header of [bar,docbar])header.prepend(node('span','mac-leading'))
 bar.insertBefore(editor,qs('.cad-viewer-actions'))
 const replace=(el,glyph,title,keep=false)=>{
  if(!el)return
  if(keep)el.querySelector('svg')?.replaceWith(icon(glyph))
  else el.replaceChildren(icon(glyph))
  if(title)el.title=title
 }
 for(const target of [qs('.cad-back'),$('document-back')]){
  replace(target,'chevron.left','返回 (Esc)')
  target.classList.add('mac-round')
 }
 const title=qs('.cad-doc-button')
 title.removeAttribute('data-cad-action')
 title.setAttribute('aria-label','文件操作')
 title.setAttribute('aria-haspopup','menu')
 replace(title.querySelector('.cad-doc-chevron'),'chevron.down')
 title.onclick=()=>{if(ctx.file)ctx.collection.menu(ctx.file,at(title),true)}
 const otherTitle=qs('.document-title')
 otherTitle.setAttribute('role','button');otherTitle.tabIndex=0
 otherTitle.setAttribute('aria-label','文件操作');otherTitle.setAttribute('aria-haspopup','menu')
 otherTitle.onclick=()=>{if(ctx.file)ctx.collection.menu(ctx.file,at(otherTitle),true)}
 otherTitle.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){otherTitle.click();e.preventDefault()}}
 const set=[
  ['cad-search-toggle','magnifyingglass','查找元件 (⌘F)'],['cad-fullscreen-search','magnifyingglass','查找元件 (⌘F)'],
  ['cad-layers-toggle','square.3.layers.3d','显示或隐藏图层 (⌘L)'],['cad-fullscreen-layers','square.3.layers.3d','图层 (⌘L)'],
  ['cad-measure-toggle','ruler','测量距离'],['cad-fullscreen-measure','ruler','测量距离'],
  ['cad-fullscreen-toggle','arrow.up.left.and.arrow.down.right','全屏查看'],['cad-fullscreen-exit','arrow.down.right.and.arrow.up.left','退出全屏查看'],
  ['document-fullscreen','arrow.up.left.and.arrow.down.right','全屏查看'],['document-fullscreen-exit','arrow.down.right.and.arrow.up.left','退出全屏查看'],
  ['cad-fit','viewfinder','适合窗口 (⌘0)'],['cad-view-all','scope','查看全部内容'],['document-fit','viewfinder','适合窗口 (⌘0)'],
  ['document-page-previous','chevron.left','上一页 (←)'],['document-page-next','chevron.right','下一页 (→)'],
  ['cad-pcb-flip','flip.horizontal','水平翻转'],['cad-pcb-rotate','rotate.right','顺时针旋转 90°'],['cad-pcb-reset-orientation','arrow.counterclockwise','复位方向']]
 for(const [id,name,hint] of set)replace($(id),name,hint)
 replace(qs('.cad-editor-toggle'),'pencil.line','编辑属性 (⌘E)',true)
 const [undo,redo]=qs('.cad-editor-history').children
 replace(undo,'arrow.uturn.backward','撤销 (⌘Z)')
 replace(redo,'arrow.uturn.forward','重做 (⇧⌘Z)')
 replace(qs('.cad-3d-tools [data-cad-action="view-fit"]'),'viewfinder','复位视角 (⌘0)')
 replace(qs('.cad-details [data-cad-action="details-close"]'),'xmark','关闭详情')
 const closeLayer=qs('#cad-layers [data-close-dialog]')
 replace(closeLayer,'xmark','关闭图层 (Esc)');closeLayer.setAttribute('aria-label','关闭图层')
 layers.removeAttribute('class')
 cad.appendChild(layers)
 layers.classList.add('mac-inspector')
 layers.addEventListener('close',()=>{ctx.sync()})
 $('cad-hint').removeAttribute('aria-label')
 const zoom=qs('.cad-zoom')
 zoom.prepend(b('缩小 (⌘−)','minus.magnifyingglass',()=>act('zoomOut')),b('放大 (⌘+)','plus.magnifyingglass',()=>act('zoomIn')))
 const docZoom=node('div','mac-doc-zoom')
 docZoom.append(b('缩小 (⌘−)','minus.magnifyingglass',()=>act('zoomOut')),b('放大 (⌘+)','plus.magnifyingglass',()=>act('zoomIn')))
 docbar.insertBefore(docZoom,$('document-fit'))
 const directory=directorySearch(docbar)
 const stars=[]
 for(const header of [bar,docbar]){
  const star=b('添加到收藏 (⌘D)','star',()=>ctx.favorite(ctx.file),'mac-star')
  header.insertBefore(star,header===bar?$('cad-mode-switch'):docZoom)
  stars.push(star)
 }
 function update(){
  const isFull=$('app').classList.contains('cad-fullscreen')
  if(wasFull!==isFull){wasFull=isFull;awaken()}
  const block=!!(ctx.viewer&&editing().promptOpen)
  $('mac-sidebar').inert=block
  bar.inert=block
  if(!ctx.viewer||!ctx.file){if(layers.open)layers.close();return}
  const {id,kind,name,archive_parent}=ctx.file
  title.title=otherTitle.title=name
  directory.show(kind==='archive')
  docZoom.hidden=!['pdf','sheet'].includes(kind)
  if(layers.open&&(cad.hidden||$('cad-layers-toggle').hidden||cad.classList.contains('cad-editor-active')))layers.close()
  const active=ctx.favorites.has(id)
  for(const el of stars){
   el.hidden=!!archive_parent
   const on=String(active)
   if(el.getAttribute('aria-pressed')!==on){
    el.setAttribute('aria-pressed',on)
    el.title=(active?'取消收藏':'添加到收藏')+' (⌘D)'
    el.setAttribute('aria-label',el.title)
    el.replaceChildren(icon(active?'star.fill':'star'))
   }
  }
  for(const toggle of [$('cad-layers-toggle'),$('cad-fullscreen-layers')]){
   if(toggle.getAttribute('aria-pressed')!==String(layers.open))toggle.setAttribute('aria-pressed',String(layers.open))
  }
  const guard=editing()
  const locked=!!(guard.active&&guard.visible)
  for(const button of document.querySelectorAll('[data-cad-action="layers"],[data-cad-action="mode-3d"]')){
   if(locked&&!button.disabled){button.dataset.macLocked='true';button.disabled=true}
   if(!locked&&button.dataset.macLocked){delete button.dataset.macLocked;button.disabled=false}
  }
 }
 let hiding=null,wasFull=false
 function awaken(){
  root.classList.remove('quiet-view')
  clearTimeout(hiding)
  if(!$('app').classList.contains('cad-fullscreen'))return
  hiding=setTimeout(()=>{
   if(!qs('#cad-fullscreen-actions:hover,.cad-zoom:hover,.cad-pcb-orientation:hover,.cad-3d-tools:hover,.document-toolbar:hover,.document-bottom-controls:hover,.document-sheet-tabs:hover')&&!editing().active&&search.hidden)
    root.classList.add('quiet-view')
  },2450)
 }
 for(const name of ['pointermove','pointerdown','keydown','focusin'])window.addEventListener(name,()=>{
  if(wasFull)awaken()
 },{passive:true,capture:true})
 let index=-1
 function highlight(n){
  const choices=results.querySelectorAll('button')
  index=Math.min(choices.length-1,Math.max(0,n))
  choices.forEach((el,i)=>{el.classList.toggle('mac-match',i===index);if(i===index)el.scrollIntoView({block:'nearest'})})
 }
 input.addEventListener('input',()=>highlight(0))
 input.addEventListener('keydown',e=>{
  if(e.isComposing)return
  if(e.key==='ArrowDown')highlight(index+1)
  else if(e.key==='ArrowUp')highlight(index-1)
  else if(e.key==='Enter')results.querySelector('.mac-match')?.click()
  else return
  e.preventDefault()
 })
 document.addEventListener('click',e=>{
  if(e.target.closest('.cad-editor-toggle,[data-cad-action="library"],[data-cad-action^="mode-"],[data-cad-action="search"]')&&layers.open)layers.close()
  if(e.target.closest('[data-cad-action="layers"],.cad-editor-toggle')&&!search.hidden)qs('[data-cad-action="search-close"]').click()
 },true)
 function act(action){
  const isCad=!cad.hidden
  const full=$('app').classList.contains('cad-fullscreen')
  const mode3d=!$('cad-3d-stage').hidden
  const zoom=action==='zoomIn'?1.25:1/1.25
  switch(action){
   case 'zoomIn':case 'zoomOut':
    if(!isCad)window.PowerTestDocuments.zoom(zoom)
    else if(!mode3d)window.CadUI.zoom(zoom)
    else {
     const canvas=qs('#cad-3d-viewport canvas')
     if(canvas){
      const rect=canvas.getBoundingClientRect()
      canvas.dispatchEvent(new WheelEvent('wheel',{deltaY:zoom>1?-100:100,bubbles:true,cancelable:true,clientX:rect.x+rect.width/2,clientY:rect.y+rect.height/2}))
     }
    }
    break
   case 'fit':if(isCad){if(mode3d)qs('[data-cad-action="view-fit"]').click();else $('cad-fit').click()}else $('document-fit').click();break
   case 'find':if(ctx.file?.kind==='archive')directory.focus();else if(search.hidden)$(full?'cad-fullscreen-search':'cad-search-toggle').click();else {input.focus();input.select()}break
   case 'layers':$(full?'cad-fullscreen-layers':'cad-layers-toggle').click();break
   case 'mode':qs(mode3d?'#cad-mode-switch [data-cad-action="mode-2d"]':'#cad-mode-switch [data-cad-action="mode-3d"]').click();break
   case 'toggleEdit':qs('.cad-editor-toggle').click();break
   case 'undo':undo.click();break
   case 'redo':redo.click();break
   case 'save':qs('.cad-editor-toolbar .cad-editor-save').click();break
  }
 }
 function keys(e){
  if(e.isComposing||editing().promptOpen)return false
  if(ctx.file?.kind==='archive'&&directory.keys(e))return true
  if(e.key==='Escape'&&layers.open){layers.close();return true}
  if(e.key==='Escape'&&!search.hidden){qs('[data-cad-action="search-close"]').click();return true}
  if(e.key==='Escape'&&!$('cad-measure-panel').hidden&&!cad.hidden){qs('[data-cad-action="measure-close"]').click();return true}
  if(isInput(e.target)||e.altKey||e.ctrlKey||e.metaKey)return false
  if(!doc.hidden&&ctx.file?.kind==='pdf'){
   if(['ArrowRight','PageDown'].includes(e.key)){$('document-page-next').click();return true}
   if(['ArrowLeft','PageUp'].includes(e.key)){$('document-page-previous').click();return true}
  }
  return false
 }
 return {update,keys,act}
}
