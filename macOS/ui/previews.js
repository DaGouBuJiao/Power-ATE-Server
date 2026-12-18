import {$} from './common.js'
// Derived thumbnails use already-rendered artwork only. Never capture the screen,
// toolbar, file paths, edited fields or any other window.
export function previews(ctx){
 let db,work,token=0
 const seen=new Set(),urls=new Map()
 const opening=new Promise(resolve=>{
  try{
   const req=indexedDB.open('powertest.mac.thumbnails.v1',1)
   req.onupgradeneeded=()=>req.result.createObjectStore('preview')
   req.onerror=()=>resolve(null)
   req.onsuccess=()=>{db=req.result;db.onversionchange=()=>db.close();resolve(db)}
  }catch{resolve(null)}
 })
 const read=async id=>{
  const bank=await opening
  if(!bank)return null
  return new Promise(resolve=>{
   const task=bank.transaction('preview').objectStore('preview').get(id)
   task.onsuccess=()=>resolve(task.result)
   task.onerror=()=>resolve(null)
  })
 }
 async function paint(el){
  const id=el.dataset.file
  if(!id||el.querySelector('img'))return
  let url=urls.get(id)
  if(!url){
   const blob=await read(id)
   if(!blob||!el.isConnected||el.dataset.file!==id)return
   url=URL.createObjectURL(blob);urls.set(id,url);seen.add(id)
  }
  const img=new Image()
  img.alt='';img.draggable=false;img.className='mac-thumb'
  img.onload=()=>{if(el.isConnected)el.replaceChildren(img)}
  img.src=url
 }
 const observer=new IntersectionObserver(entries=>{
  for(const e of entries)if(e.isIntersecting)paint(e.target).catch(()=>{})
 },{rootMargin:'150px'})
 function reset(){
  observer.disconnect()
  for(const url of urls.values())URL.revokeObjectURL(url)
  urls.clear()
 }
 async function draw(id,pdf,rev){
  const bank=await opening
  if(!bank||rev!==token||seen.has(id)||ctx.file?.id!==id||ctx.file.archive_parent)return
  if(await read(id)){seen.add(id);return}
  const canvas=document.createElement('canvas')
  const bg=pdf?'white':getComputedStyle($('cad-stage')).backgroundColor
  let image,src
  try{
   if(pdf){
    image=$('document-pdf-image')
    if(!image.complete||$('document-page-input').value!=='1')return
   }else if(ctx.file?.kind==='model3d'){
    image=window.CadUI.thumbnailSource()
    if(!image)return
   }else{
    const svg=$('cad-svg').shadowRoot?.querySelector('.cad-svg-mount>svg')
    if(!svg||svg.childElementCount>15000||$('cad-stage').hidden)return
    const source=new XMLSerializer().serializeToString(svg)
    if(source.length>12500000)return
    src=URL.createObjectURL(new Blob([source],{type:'image/svg+xml'}))
    image=new Image();image.src=src
    await image.decode()
   }
   const width=image.naturalWidth??image.width,height=image.naturalHeight??image.height
   if(!width||!height||rev!==token)return
   const scale=Math.min(412/width,276/height)
   canvas.width=Math.ceil(width*scale)
   canvas.height=Math.ceil(height*scale)
   const g=canvas.getContext('2d')
   g.fillStyle=bg;g.fillRect(0,0,canvas.width,canvas.height)
   g.drawImage(image,0,0,canvas.width,canvas.height)
   const thumb=await new Promise(resolve=>canvas.toBlob(resolve,'image/webp',.92))
   if(!thumb||!ctx.state.documents.some(f=>f.id===id)||rev!==token)return
   const tx=bank.transaction('preview','readwrite')
   tx.objectStore('preview').put(thumb,id)
   tx.oncomplete=()=>{
    seen.add(id)
    const target=$('mac-file-'+id)?.querySelector('.mac-face[data-file]')
    if(target)paint(target).catch(()=>{})
   }
  }finally{if(src)URL.revokeObjectURL(src)}
 }
 function capture(id,pdf){
  if(!id||seen.has(id))return
  const rev=++token
  clearTimeout(work)
  work=setTimeout(()=>draw(id,pdf,rev).catch(()=>{}),250)
 }
 window.addEventListener('drawing-rendered',e=>capture(e.detail,false))
 $('document-pdf-image').addEventListener('load',()=>capture(ctx.file?.id,true))
 return {
  reset,
  attach(el,id){el.dataset.file=id;observer.observe(el)},
  remove(id){seen.delete(id);if(db)db.transaction('preview','readwrite').objectStore('preview').delete(id)}
 }
}
