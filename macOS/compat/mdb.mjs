// Patches are applied in-memory at build time to the pinned browser library.
// Refuse to silently miss a fix after a dependency upgrade.
import fs from 'node:fs'
export function adjustMDB(source,part){
 const update=(a,b)=>{
  if(!source.includes(a))throw Error('Check mdb-reader adapter for '+part)
  source=source.replace(a,b)
 }
 if(part.endsWith('ole.js')){
  // The OLE long value uses two high flag bits, leaving 30 for the size.
  update('const length = buffer.readUIntLE(0, 3);',String.raw`const length=buffer.readUInt32LE(0)&0x3fffffff;
    if(length>256*1024*1024)throw new Error("DDB 内部文件过大");`)
  update('const type = buffer.readUInt8(3);','const type = buffer.readUInt8(3) & 0xc0;')
  update('return result.subarray(0, length);','if(offset<length)throw new Error("DDB 文件链提前结束"); return result.subarray(0, length);')
 }else{
  // Pre-Unicode Jet databases are common on Chinese Protel 99 SE machines.
  update('return decodeWindows1252(buffer);',String.raw`if(buffer.some(n=>n>127)){
            for(const enc of ["utf-8","gb18030"]){
                try{
                    const text=new TextDecoder(enc,{fatal:true}).decode(buffer);
                    if(/[\u3400-\u9fff]/.test(text))return text;
                }catch{}
            }
        }
        return decodeWindows1252(buffer);`)
 }
 return source
}
export const jetAdapter={name:'protel-jet',setup(build){
 build.onLoad({filter:/mdb-reader\/lib\/browser\/(?:data\/ole|unicodeCompression)\.js$/},args=>({
  contents:adjustMDB(fs.readFileSync(args.path,'utf8'),args.path),loader:'js'
 }))
}}

