import {$,qs,root,node,b,icon,kinds,describe,inTypes,bytes,fileIcon,dates,get,set,at} from './common.js'
const categories=[
 ['all','全部文件','square.stack'],['recent','最近打开','clock'],['star','收藏','star'],
 ['sch','原理图',kinds.sch[1],['sch']],['pcb','PCB',kinds.pcb[1],['pcb']],['cad','CAD 图纸','pencil.and.ruler',['dwg','dxf']],
 ['models','三维模型','cube',['model3d']],['docs','文档与表格','doc.text',['pdf','sheet']],
 ['waves','示波器波形','waveform.path.ecg',['waveform']],['zip','压缩包','doc.zipper',['archive']]
]
const collator=new Intl.Collator('zh-CN',{numeric:true,sensitivity:'base'})
const norm=s=>String(s).normalize('NFKC').toLocaleLowerCase()
export function collection(ctx){
 const list=$('mac-files'), query=$('mac-query'), nav=$('mac-groups')
 let category='all',selection=null,layout=get('layout','grid'),order=get('order','created'),desc=get('desc',true)
 let current=[],prevSignature=null,prevSide='',lastList=null
 let sortBeforeRecent
 const all=()=>ctx.state.documents.filter(f=>!f.archive_parent)
 const selected=()=>current.find(f=>f.id===selection)
 const getFile=id=>ctx.state.documents.find(f=>f.id===id)
 const folded=(title,items)=>{
  const block=node('section','mac-nav-group')
  block.append(node('h2','',title))
  for(const [id,label,glyph] of items){
   const btn=b(label,glyph,()=>navigate(id),'mac-nav-item')
   btn.dataset.group=id
   btn.append(node('span','',label),node('small'))
   block.append(btn)
  }
  nav.append(block)
 }
 folded('图纸库',categories.slice(0,3))
 folded('文件类型',categories.slice(3))
 function clear(){
  selection=null
  query.value=''
  query.blur()
  list.scrollTop=0
 }
 function navigate(id){
  if(category!=='recent'&&id==='recent'){sortBeforeRecent=[order,desc];order='opened';desc=true}
  if(category==='recent'&&id!=='recent'&&sortBeforeRecent)[order,desc]=sortBeforeRecent
  category=id;clear()
  if(ctx.viewer)window.CadUI.library()
  render(true)
 }
 function updateSidebar(docs){
  const open=ctx.file?.id||''
  const sig=[ctx.serial,category,open,ctx.viewer].join(':')
  if(sig===prevSide)return
  prevSide=sig
  const recent=docs.filter(d=>ctx.recent[d.id]).sort((a,b)=>ctx.recent[b.id]-ctx.recent[a.id])
  for(const [id,,,types] of categories){
   const btn=nav.querySelector('[data-group="'+id+'"]')
   btn.setAttribute('aria-current',String(!ctx.viewer&&id===category))
   const n=types?docs.filter(d=>inTypes(types,d)).length:id==='star'?docs.filter(d=>ctx.favorites.has(d.id)).length:id==='recent'?recent.length:docs.length
   btn.querySelector('small').textContent=n||''
  }
  const rail=$('mac-recent')
  rail.replaceChildren()
  if(ctx.viewer&&recent.length){
   rail.append(node('h2','','最近文件'))
   for(const file of recent.slice(0,8)){
    const button=b(file.name,describe(file)[1],()=>{if(file.id!==open)openFile(file)},'mac-nav-item mac-rail-file')
    button.setAttribute('aria-current',String(open===file.id))
    button.append(node('span','',file.name))
    button.oncontextmenu=e=>{e.preventDefault();menu(file,{x:e.clientX,y:e.clientY},true)}
    rail.append(button)
   }
  }
 }
 function compare(a,b){
  const diff=order==='name'?collator.compare(a.name,b.name):
   order==='kind'?collator.compare(describe(a)[0],describe(b)[0]):
   order==='opened'?(ctx.recent[a.id]||0)-(ctx.recent[b.id]||0):
   order==='size'?a.size-b.size:a.created_at-b.created_at
  return (desc?-diff:diff)||collator.compare(a.name,b.name)||a.id.localeCompare(b.id)
 }
 function setOrder(next){
  if(next==='asc'||next==='desc')desc=next==='desc'
  else if(next===order)desc=!desc
  else {order=next;desc=!['name','kind'].includes(order)}
  if(category!=='recent'){set('order',order);set('desc',desc)}
  render(true);reveal()
 }
 function setLayout(view){
  layout=view;set('layout',view)
  render(true);reveal()
 }
 function reveal(){
  const target=list.querySelector('[aria-selected="true"]')
  if(target)target.scrollIntoView({block:'nearest'})
 }
 function status(){
  const target=selected()
  $('mac-status').textContent=target?'已选 1 项（共 '+current.length+' 项）  ·  '+bytes(target.size):current.length+' 个项目  ·  '+bytes(current.reduce((s,d)=>s+d.size,0))
 }
 function select(id,focus=true){
  const prev=list.querySelector('[aria-selected="true"]')
  if(prev)prev.setAttribute('aria-selected','false')
  selection=id
  const row=id&&$('mac-file-'+id)
  if(row){
   row.setAttribute('aria-selected','true')
   list.setAttribute('aria-activedescendant',row.id)
  }else list.removeAttribute('aria-activedescendant')
  if(focus)list.focus({preventScroll:true})
  status();ctx.actions()
 }
 function openFile(file){
  if(!file)return
  if(!ctx.viewer)select(file.id,false)
  window.CadUI.open(file.id).catch(ctx.fail)
 }
 async function menu(file,pos,view=false){
  const action=await window.mac.menu(view?'viewer':'file',{favorite:ctx.favorites.has(file.id),member:!!file.archive_parent,preview:!!file.preview,...pos})
  if(!action)return
  if(action==='open')openFile(file)
  else if(action==='favorite')ctx.favorite(file)
  else if(action==='info')ctx.panel('info',file)
  else if(action==='export')ctx.exportFile(file)
  else if(action==='remove')remove(file)
  else if(action==='copy'){
   try{await navigator.clipboard.writeText(file.name);ctx.toast('已复制文件名')}catch{ctx.toast('复制失败，请稍后再试')}
  }else if(action==='pick')window.mac.pick(false)
  else if(action==='library')window.CadUI.library()
 }
 async function remove(file){
  if(!file||ctx.viewer)return
  const descendants=new Set([file.id])
  for(let n=0;n<descendants.size;){
   n=descendants.size
   for(const f of ctx.state.documents)if(descendants.has(f.archive_parent))descendants.add(f.id)
  }
  if(!await window.mac.remove(file.name,descendants.size-1))return
  selection=null
  for(const id of descendants){
   ctx.favorites.delete(id);delete ctx.recent[id]
   ctx.previews.remove(id)
  }
  set('favorites',[...ctx.favorites]);set('recent',ctx.recent)
  ctx.send('cad.remove',{id:file.id})
 }
 function item(file){
  const row=node('div','mac-file mac-cols')
  row.id='mac-file-'+file.id;row.dataset.id=file.id
  row.setAttribute('role','option')
  row.setAttribute('aria-selected',String(selection===file.id))
  row.setAttribute('aria-label',file.name+'，'+describe(file)[0]+'，'+bytes(file.size))
  const large=layout==='grid'
  const name=node('span','mac-file-name',file.name)
  name.title=file.name
  const face=node('span','mac-face')
  face.append(fileIcon(file,large))
  const title=node('div','mac-file-primary')
  title.append(face,name)
  const favorite=ctx.favorites.has(file.id)
  if(favorite)title.append(icon('star.fill'))
  const more=b('更多操作','ellipsis.circle',e=>{e.stopPropagation();select(file.id);menu(file,at(more))},'mac-more')
  more.tabIndex=-1
  more.setAttribute('aria-haspopup','menu')
  const k=node('span','mac-kind',describe(file)[0])
  const time=node('span','mac-time',dates(file.created_at))
  if(order==='opened')time.textContent=dates(ctx.recent[file.id])
  row.append(title,k,time,node('span','mac-size',bytes(file.size)),more)
  if(large)ctx.previews.attach(face,file.id)
  return row
 }
 function zero(docs,label,glyph){
  const q=query.value.trim()
  const empty=!docs.length&&category==='all'&&!q
  $('mac-welcome').hidden=!empty
  const sym=$('mac-zero-symbol')
  sym.hidden=empty
  sym.replaceChildren(icon(q?'magnifyingglass':glyph))
  $('mac-zero-title').textContent=q?'未找到匹配的文件':empty?'将图纸拖到这里':category==='star'?'还没有收藏':category==='recent'?'最近没有打开的文件':'还没有'+label
  $('mac-zero-caption').textContent=q?'试试其他文件名、扩展名或文件类型。':empty?'支持原理图、PCB、CAD、三维模型和文档':category==='star'?'选择文件后按 ⌘D，或在右键菜单中选择“添加到收藏”。':category==='recent'?'打开过的图纸和文档会显示在这里。':'将文件拖入窗口，或从访达中选择文件。'
  $('mac-formats').hidden=!empty
  const start=$('mac-start')
  start.replaceChildren(icon(q?'xmark':category==='star'?'square.stack':'folder'),node('span','',q?'清除搜索':category==='star'?'浏览全部文件':category==='waves'?'导入波形…':'打开文件…'))
  if(!q&&category!=='star'&&category!=='waves')start.append(node('kbd','','⌘O'))
  start.onclick=()=>{if(q){query.value='';render();query.focus()}else if(category==='star')navigate('all');else window.mac.pick(category==='waves')}
 }
 function render(force=false){
  if(ctx.state.documents!==lastList){lastList=ctx.state.documents;ctx.serial++}
  const docs=all()
  updateSidebar(docs)
  if(ctx.viewer)return
  const words=norm(query.value.trim()).split(/\s+/).filter(Boolean)
  const sig=[ctx.serial,category,layout,order,desc,query.value,ctx.state.busy].join(':')
  if(!force&&sig===prevSignature)return
  prevSignature=sig
  const [,label,glyph,types]=categories.find(d=>d[0]===category)
  $('mac-location').textContent=label
  $('mac-clear').hidden=!query.value
  current=docs.filter(f=>{
   if(!inTypes(types,f)||category==='star'&&!ctx.favorites.has(f.id)||category==='recent'&&!ctx.recent[f.id])return false
   const haystack=norm(f.name+' '+describe(f)[0]+' '+f.kind)
   return words.every(word=>haystack.includes(word))
  }).sort(compare)
  if(!selected())selection=null
  const table=$('mac-table')
  table.dataset.layout=layout
  for(const id of ['grid','list'])$('mac-'+id).setAttribute('aria-pressed',String(layout===id))
  const none=!current.length
  table.hidden=none;$('mac-status').hidden=none;$('mac-zero').hidden=!none
  const header=$('mac-columns')
  header.hidden=layout==='grid'
  for(const el of header.children){
   el.querySelector('i')?.remove()
   if(el.dataset.order==='created'||el.dataset.order==='opened'){
    el.dataset.order=order==='opened'?'opened':'created'
    el.textContent=order==='opened'?'上次打开日期':'添加日期'
   }
   if(el.dataset.order===order)el.append(icon(desc?'chevron.down':'chevron.up'))
  }
  ctx.previews.reset()
  const frag=document.createDocumentFragment()
  if(none)zero(docs,label,glyph)
  else current.forEach(f=>frag.append(item(f)))
  list.replaceChildren(frag)
  if(selection)list.setAttribute('aria-activedescendant','mac-file-'+selection)
  else list.removeAttribute('aria-activedescendant')
  status()
  ctx.actions()
 }
 function move(key){
  if(!current.length)return
  const i=current.findIndex(d=>d.id===selection)
  const cols=layout==='list'?1:getComputedStyle(list).gridTemplateColumns.split(' ').length
  const dir={ArrowDown:cols,ArrowUp:-cols,ArrowLeft:-1,ArrowRight:1}
  const n=key==='Home'?0:key==='End'?current.length-1:i===-1?0:Math.max(0,Math.min(current.length-1,i+dir[key]))
  select(current[n].id);reveal()
 }
 list.onclick=e=>{
  const file=getFile(e.target.closest('.mac-file')?.dataset.id)
  select(file?.id||null)
  if(file&&get('click','double')==='single')openFile(file)
 }
 list.ondblclick=e=>{
  if(get('click','double')==='double'&&!e.target.closest('button'))openFile(getFile(e.target.closest('.mac-file')?.dataset.id))
 }
 list.oncontextmenu=e=>{
  e.preventDefault()
  const file=getFile(e.target.closest('.mac-file')?.dataset.id)
  if(file){select(file.id);menu(file,{x:e.clientX,y:e.clientY})}
 }
 list.onkeydown=e=>{
  if(e.metaKey||e.altKey||e.ctrlKey)return
  const key=e.key
  if(['ArrowLeft','ArrowRight','ArrowUp','ArrowDown','Home','End'].includes(key))move(key)
  else if(key==='Enter'||key===' ')openFile(selected())
  else if(key==='Escape')select(null)
  else if(key==='ContextMenu'&&selected())menu(selected(),at($('mac-file-'+selection)))
  else return
  e.preventDefault()
 }
 query.oninput=()=>{selection=null;list.scrollTop=0;render()}
 query.onkeydown=e=>{
  if(e.isComposing)return
  if(e.key==='Escape'){query.value='';query.blur();render()}
  else if(e.key==='Enter')openFile(current[0])
  else if(e.key==='ArrowDown')move('Home')
  else return
  e.preventDefault()
 }
 $('mac-clear').onclick=e=>{e.preventDefault();query.value='';render();query.focus()}
 $('mac-open').onclick=()=>window.mac.pick(false)
 $('mac-formats').onclick=()=>ctx.panel('help')
 $('mac-grid').onclick=()=>setLayout('grid')
 $('mac-list').onclick=()=>setLayout('list')
 $('mac-columns').onclick=e=>{const next=e.target.closest('[data-order]')?.dataset.order;if(next)setOrder(next)}
 $('mac-sort').onclick=async()=>{
  const choice=await window.mac.menu('sort',{sort:order,desc,...at($('mac-sort'))})
  if(choice&&choice!==order)setOrder(choice)
 }
 const prepareImport=file=>{
  if(query.value||category==='star'||(categories.find(c=>c[0]===category)?.[3]&&!inTypes(categories.find(c=>c[0]===category)[3],file))){
   category='all';clear()
  }
 }
 return {prepareImport,render,move,select,selected,setLayout,navigate,menu,remove,openFile,asGrid:()=>layout==='grid',focus:()=>{query.focus();query.select()}}
}
