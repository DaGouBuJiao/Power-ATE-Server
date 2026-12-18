export const $=id=>document.getElementById(id)
export const qs=s=>document.querySelector(s)
export const root=document.documentElement
export function node(tag,cls,text){
 const el=document.createElement(tag)
 if(cls)el.className=cls
 if(text!=null)el.textContent=text
 return el
}
export function icon(name){
 const el=node('i','sf')
 el.dataset.sf=name
 el.style.setProperty('--glyph','var(--sf-'+name.replaceAll('.','-')+')')
 el.setAttribute('aria-hidden','true')
 return el
}
export function setupIcons(){
 document.querySelectorAll('[data-sf]').forEach(e=>e.replaceWith(icon(e.dataset.sf)))
 return window.mac.icons().then(masks=>{
  for(const [key,val] of Object.entries(masks))root.style.setProperty('--sf-'+key.replaceAll('.','-'),'url("'+val+'")')
 })
}
export function b(title,glyph,action,cls=''){
 const el=node('button',cls)
 el.type='button'
 el.title=title
 el.setAttribute('aria-label',title)
 el.append(icon(glyph))
 el.onclick=action
 return el
}
export function bytes(n){
 if(!n)return '0 字节'
 if(n<1024)return n+' 字节'
 const power=Math.min(3,Math.floor(Math.log(n)/Math.log(1024)))
 return (n/(1024**power)).toLocaleString('zh-CN',{maximumFractionDigits:1})+' '+['B','KB','MB','GB'][power]
}
export const kinds={
 pcb:['PCB','cpu','#0ba37e'],sch:['原理图','point.topleft.down.to.point.bottomright.curvepath','#087df8'],
 dwg:['DWG','pencil.and.ruler','#6658d9'],dxf:['DXF','pencil.and.ruler','#6658d9'],model3d:['三维模型','cube','#ee8b12'],
 archive:['压缩包','doc.zipper','#9c7654'],sheet:['表格','tablecells','#19984f'],pdf:['PDF','doc.richtext','#ed4e4e'],waveform:['波形','waveform.path.ecg','#109ac6']
}
const special={
 ddb:['Protel 设计数据库','square.stack','#4266c7'],prjpcb:['PCB 工程','cpu','#0ba37e'],prjsch:['原理图工程','square.stack','#3077d4'],
 schlib:['原理图库','square.stack','#2873d5'],pcblib:['封装库','cpu','#0ba37e'],lib:['Protel 元件库','square.stack','#4266c7'],
 libpkg:['元件库工程','square.stack','#4266c7'],intlib:['集成库','square.stack','#4266c7']
}
export const describe=file=>special[file.format]||kinds[file.kind]
export const inTypes=(types,f)=>!types?true:f.kind==='archive'&&special[f.format]?
 (types.includes('pcb')&&!['prjsch','schlib'].includes(f.format)||types.includes('sch')&&!['prjpcb','pcblib'].includes(f.format)):types.includes(f.kind)
export function fileIcon(file,large=false){
 const [,glyph,color]=describe(file)
 const face=node('span','mac-paper'+(large?' big':''))
 face.style.setProperty('--ink',color)
 face.append(icon(glyph))
 if(large)face.append(node('small','',file.name.split('.').pop().toUpperCase().replace('SCHDOC','SCH').replace('PCBDOC','PCB')))
 return face
}
export const shortDate=new Intl.DateTimeFormat('zh-CN',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})
export const dates=t=>t?shortDate.format(new Date(t)):'尚未打开'
export function get(key,defaultValue){
 try{return JSON.parse(localStorage.getItem('mac.ui.'+key))??defaultValue}catch{return defaultValue}
}
export function set(key,value){
 try{localStorage.setItem('mac.ui.'+key,JSON.stringify(value))}catch{}
}
export function at(el){
 const rect=el.getBoundingClientRect()
 return {x:rect.x,y:rect.bottom+4}
}
export const editing=()=>window.CadUI.getEditorState?.()||{}
export const isInput=el=>el?.matches('input,textarea,select,[contenteditable="true"]')
