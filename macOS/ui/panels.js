import {$,root,node,b,bytes,describe,fileIcon,dates,icon,get,set} from './common.js'
export function panels(ctx){
 const panel=$('mac-panel'),body=$('mac-panel-body')
 $('mac-panel-close').onclick=()=>panel.close()
 panel.onclick=e=>{if(e.target===panel){const r=panel.getBoundingClientRect();if(e.clientX<r.x||e.clientX>r.right||e.clientY<r.y||e.clientY>r.bottom)panel.close()}}
 const title=s=>body.append(node('h3','',s))
 function rows(pairs,extra=''){
  const block=node('div','mac-panel-rows '+extra)
  for(const [term,data] of pairs){
   const row=node('div','mac-panel-row')
   row.append(node('span','',term),typeof data==='string'?node('span','',data):data)
   block.append(row)
  }
  body.append(block)
 }
 function option(items,selected,fn){
  const el=node('select')
  for(const [v,name] of items)el.append(new Option(name,v))
  el.value=selected
  el.onchange=()=>fn(el.value)
  return el
 }
 return function show(mode,file){
  if(panel.open)panel.close()
  panel.dataset.kind=mode
  body.replaceChildren()
  $('mac-panel-name').textContent={settings:'设置',help:'图纸帮助',info:'显示简介'}[mode]
  if(mode==='settings'){
   const appearance=node('div','mac-appearance')
   for(const [id,label] of [['system','跟随系统'],['light','浅色'],['dark','深色']]){
    const button=node('button','')
    const sample=node('span','mac-theme '+id)
    sample.append(node('i'),node('i'),node('i'))
    button.append(sample,node('span','',label))
    button.setAttribute('aria-pressed',String(id===ctx.prefs.theme))
    button.onclick=()=>{
     for(const other of appearance.children)other.setAttribute('aria-pressed',String(button===other))
     window.mac.theme(id)
    }
    appearance.append(button)
   }
   title('外观')
   body.append(appearance)
   title('浏览')
   rows([['图标大小',option([['small','小'],['medium','中'],['large','大']],get('size','medium'),v=>{set('size',v);root.dataset.size=v})],
    ['打开文件',option([['double','连按两次'],['single','点按一次']],get('click','double'),v=>set('click',v))],
    ['二维图纸滚动',option([['auto','自动区分触控板与鼠标'],['pan','平移'],['zoom','缩放']],get('scroll','auto'),v=>{set('scroll',v);root.dataset.scroll=v})]])
   body.querySelectorAll('select').forEach(s=>s.setAttribute('aria-label',s.previousSibling.textContent))
   title('访达中的默认打开方式')
   const groups=[['sch','原理图'],['pcb','PCB'],['cad','CAD 图纸'],['model','三维模型']]
   const note=node('p','mac-note','仅关联以上四类图纸。电子表格和压缩包沿用原来的打开方式。')
   const buttons=groups.map(([key,name])=>{
    const button=node('button','mac-handler','正在检查…')
    button.disabled=true
    button.onclick=async()=>{
     buttons.forEach(b=>b.disabled=true)
     button.textContent='正在设置…'
     note.textContent='正在更改“'+name+'”的默认打开方式。'
     const reason=await window.mac.setHandlers(key)
     note.textContent=reason||'“'+name+'”已设为使用图纸打开。'
     await refresh()
    }
    return button
   })
   async function refresh(){
    const stats=await window.mac.handlers()
    for(const [i,[key,name]] of groups.entries()){
     const item=stats[key]
     if(!item)continue
     const {types,missing,available}=item,button=buttons[i]
     button.title=(missing.length?'未关联  ':'已关联  ')+(missing.length?missing:types).map(x=>'.'+x).join('、')
     button.disabled=!missing.length||!available
     button.replaceChildren()
     if(!missing.length)button.append(icon('checkmark.circle'))
     button.append(node('span','',!missing.length?'已设为默认':available?'设为默认…':'未设置'))
     button.setAttribute('aria-label',name+' '+button.textContent+' '+button.title)
    }
   }
   rows(groups.map(([,name],i)=>[name,buttons[i]]))
   body.append(note)
   refresh()
   title('本机文件')
   const files=ctx.state.documents
   rows([['图纸库',files.filter(d=>!d.archive_parent).length+' 个项目，'+bytes(files.reduce((s,d)=>s+d.size,0))]])
   body.append(node('p','mac-note','文件以副本形式保存在这台 Mac 上。移除库中的副本不会删除原始文件。'))
  }else if(mode==='help'){
   title('支持的格式')
   rows([['Altium','SchDoc、PcbDoc、SchDot、PcbDot'],['Protel','SCH、PCB、PRJ、DDB'],['工程与元件库','PrjPcb、PrjSch、LibPkg、SchLib、PcbLib、IntLib、Lib'],['CAD 图纸','DWG、DXF'],['三维模型','STEP、STP、IGES、IGS、STL'],['文档与表格','PDF、XLSX、XLSM、XLS、CSV、TSV'],['波形与压缩包','PTWave、波形 JSON、ZIP']])
   body.append(node('p','mac-note','单个文件最大 256 MB，CAD 图纸上限 128 MB，独立模型上限 64 MB。旧版 Protel 和库内预览只读。部分 Altium 文件支持编辑属性并另存副本。'))
   title('常用操作')
   rows([['打开文件','⌘O'],['查找文件或元件','⌘F'],['切换图标与列表','⌘1  /  ⌘2'],['收藏或取消收藏','⌘D'],['显示简介','⌘I'],['显示或隐藏边栏','⌃⌘S'],['切换 PCB 二维与三维视图','⌘3'],['图层','⌘L'],['放大、缩小和适合窗口','⌘+  /  ⌘−  /  ⌘0'],['编辑属性、保存副本','⌘E  /  ⌘S'],['返回图纸库','⌘['],['退出当前操作','Esc']],'shortcuts')
   body.append(node('p','mac-note','二维图纸中可双指捏合缩放、双指滚动平移，或按住鼠标拖动。三维视图中拖动可旋转模型。'))
  }else if(mode==='info'&&file){
   const head=node('div','mac-file-title')
   head.append(fileIcon(file,true),node('strong','',file.name));body.append(head)
   rows([['种类',describe(file)[0]],['大小',bytes(file.size)],['添加日期',dates(file.created_at)],['上次打开',dates(ctx.recent[file.id])],['位置',file.archive_path||'本机图纸库']])
   const actions=node('div','mac-panel-buttons')
   const save=b('导出原文件副本','square.and.arrow.up',()=>{panel.close();ctx.exportFile(file)})
   save.append(node('span','','导出副本…'));if(!file.preview)actions.append(save)
   if(!file.archive_parent){
    const star=b(ctx.favorites.has(file.id)?'取消收藏':'添加到收藏',ctx.favorites.has(file.id)?'star.fill':'star',()=>{panel.close();ctx.favorite(file)})
    star.append(node('span','',star.title));actions.append(star)
   }
   body.append(actions)
  }
  panel.showModal()
  body.scrollTop=0
 }
}
