import {$,icon,node,b} from './common.js'

// Search the open folder, including library members. Keep the original
// archive paths unchanged for navigation, even when showing a simpler name.
export function directorySearch(bar){
 const list=$('document-entries')
 const search=node('div','mac-search mac-directory-search')
 const query=node('input')
 query.id='mac-directory-query'
 query.type='search';query.placeholder='搜索此目录';query.spellcheck=false
 query.autocomplete='off';query.setAttribute('aria-label','搜索此目录')
 const button=b('清除搜索','xmark.circle.fill',()=>{clear();query.focus()})
 search.append(icon('magnifyingglass'),query,button)
 search.hidden=button.hidden=true
 bar.insertBefore(search,$('document-fullscreen'))
 const empty=node('p','document-empty mac-directory-empty','未找到匹配项')
 empty.setAttribute('role','status')
 let rows=[],meta='',selected=-1,filtered=[]
 const normalize=s=>s.normalize('NFKC').toLocaleLowerCase()
 const reset=()=>{selected=-1;rows.forEach(r=>r.el.classList.remove('mac-current'))}
 function filter(){
  const q=normalize(query.value.trim()),tokens=q.split(/\s+/)
  button.hidden=!query.value
  reset()
  filtered=rows.filter(({el,key})=>{
   el.hidden=!!q&&!tokens.every(s=>key.includes(s))
   return !el.hidden
  })
  if(!filtered.length&&q)list.append(empty);else empty.remove()
  $('document-meta').textContent=q?filtered.length+' 项匹配 · 共 '+rows.length+' 项':meta
  $('document-archive').scrollTop=0
 }
 function clear(){query.value='';filter()}
 list.addEventListener('directory-ready',()=>{
  empty.remove()
  rows=Array.from(list.querySelectorAll('.document-entry'),el=>({
   el,key:normalize(el.dataset.path+' '+el.querySelector('.document-entry-kind').textContent)
  }))
  filtered=rows;meta=$('document-meta').textContent;selected=-1
  query.value='';button.hidden=true
 })
 query.oninput=filter
 function keys(e){
  if(search.hidden||e.isComposing||e.altKey||e.metaKey||e.ctrlKey)return false
  if(e.key==='Escape'&&(query.value||search.contains(e.target))){
   if(query.value)clear();else query.blur()
   return true
  }
  if(!search.contains(e.target)&&!list.contains(e.target)&&!['ArrowDown','ArrowUp'].includes(e.key))return false
  if(e.key==='Enter'&&e.target===query&&filtered.length){
   filtered[Math.max(selected,0)].el.click()
   return true
  }
  if(!['ArrowDown','ArrowUp'].includes(e.key)||!filtered.length)return false
  const fromQuery=e.target===query
  if(selected>=0)filtered[selected].el.classList.remove('mac-current')
  else selected=filtered.findIndex(r=>r.el===e.target)
  selected=selected<0?(e.key==='ArrowDown'?0:filtered.length-1):Math.max(0,Math.min(filtered.length-1,selected+(e.key==='ArrowDown'?1:-1)))
  const row=filtered[selected].el
  if(fromQuery)row.classList.add('mac-current')
  else row.focus({preventScroll:true})
  row.scrollIntoView({block:'nearest'})
  return true
 }
 query.onblur=reset
 return {keys,show:visible=>{search.hidden=!visible},focus:()=>{query.focus();query.select()}}
}
