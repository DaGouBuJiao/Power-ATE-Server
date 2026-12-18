'use strict'
// Import only the design files explicitly referenced underneath this project.
// A copied project must not cause absolute paths, parent paths, or links to be followed.
const fs=require('node:fs/promises'),path=require('node:path')
const types=require('./eda-types.json')
const allowed=new Set(types.filter(group=>group.kind!=='archive'||group.extensions[0].endsWith('lib')).flatMap(group=>group.extensions))
function text(bytes){
  if(bytes[0]===255&&bytes[1]===254)return bytes.toString('utf16le')
  try{return new TextDecoder('utf-8',{fatal:true}).decode(bytes)}
  catch{return new TextDecoder('gb18030').decode(bytes)}
}
exports.companions=async function companions(filename,bytes){
  if(!/\.(?:prjpcb|prjsch|libpkg)$/i.test(filename)||bytes.length>16*1024*1024)return []
  const parent=await fs.realpath(path.dirname(filename)),seen=new Set(),files=[]
  let remaining=256*1024*1024-bytes.length
  for(const [,raw] of text(bytes).matchAll(/^\s*DocumentPath\s*=\s*([^\r\n]+)$/gim)){
    const name=raw.trim().replace(/^"|"$/g,'').replace(/\\/g,'/').replace(/^(?:\.\/)+/,'')
    const parts=name.split('/'),ext=path.extname(name).slice(1).toLowerCase()
    if(!allowed.has(ext)||!name||name.length>1024||/:|[\0-\x1f]/.test(name)||parts.some(x=>!x||x.startsWith('.'))||seen.has(name.toLowerCase()))continue
    if(seen.size>=1000)break
    seen.add(name.toLowerCase())
    try{
      const input=path.join(parent,...parts)
      const real=await fs.realpath(input)
      if(real!==input&&!real.startsWith(parent+path.sep))continue
      const st=await fs.lstat(input)
      if(!st.isFile()||!st.size||st.size>remaining)continue
      const data=await fs.readFile(real)
      if(data.length!==st.size)continue
      remaining-=data.length
      files.push({name,bytes:data})
    }catch{}
  }
  return files
}
