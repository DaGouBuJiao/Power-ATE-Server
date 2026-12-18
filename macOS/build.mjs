import {addSheetProjection} from './compat/sheet-adapter.mjs'
import {addSheetBitmaps} from './compat/bitmap-adapter.mjs'
import {addBoardCache} from './compat/board-cache.mjs'
import {addLegacyStack} from './compat/legacy-stack.mjs'
import fs from 'node:fs'
import {addSilkBatches} from './compat/overlay.mjs'
import {addSpheres,addPlaneSupport} from './compat/sphere.mjs'
import {build} from 'esbuild'
import {jetAdapter} from './compat/mdb.mjs'
const read=n=>fs.readFileSync('src/'+n,'utf8')
const root='app/web/'
const copy=(a,b)=>fs.cpSync(a,root+b,{recursive:true})
copy('assets/mobile','')
const parser=await build({metafile:true,entryPoints:['compat/index.js'],outfile:root+'eda.js',bundle:true,format:'iife',globalName:'PowerTestEDA'})
const directory=await build({metafile:true,plugins:[jetAdapter],entryPoints:['compat/container.js'],outfile:root+'container.js',bundle:true,format:'esm',
  inject:['./compat/shim.js'],alias:{stream:'stream-browserify'},legalComments:'eof'})
const dependencies=new Set([parser,directory].flatMap(result=>Object.keys(result.metafile.inputs)).map(key=>key.match(/^(.*node_modules\/(?:@[^/]+\/)?[^/]+)\//)?.[1]).filter(Boolean))
const licenses=[]
for(const folder of [...dependencies].sort()){
 const info=JSON.parse(fs.readFileSync(folder+'/package.json','utf8'))
 const name=fs.readdirSync(folder).find(f=>/^licen[cs]e(?:[.-]|$)/i.test(f))
 const license=name?fs.readFileSync(folder+'/'+name,'utf8'):
   info.name==='isarray'?fs.readFileSync(folder+'/README.md','utf8').split('## License').at(-1):
   info.name==='@nodable/entities'?fs.readFileSync('assets/mobile/vendor/NODABLE-LICENSE.txt','utf8'):''
 if(!license)throw new Error('License not found for '+folder)
 licenses.push([info.name+' '+info.version,'https://www.npmjs.com/package/'+info.name,license].join('\n'))
}
fs.writeFileSync(root+'vendor/EDA-LICENSES.txt',licenses.join('\n\n-----------------------------------------\n\n'))
// The upstream ANSI reader assumes CP1252. Preserve its explicit Unicode
// fields and annotate only records where the compatibility decoder intervenes.
const parserPath=root+'vendor/altium-parser.min.js'
const binary=addSheetProjection(addSheetBitmaps(fs.readFileSync(parserPath,'utf8')))
const decodePoint='let o=i.map(df),a=gf(o,"RECORD");'
// DXP's 43-byte text properties already contain the two visibility
// roles at 40 and 41, but do not have the later font or box fields.
const rolePoint='return e.byteLength>=137&&s.push(b("COMMENT",Ae(i.getUint8(40)!==0)),b("DESIGNATOR",Ae(i.getUint8(41)!==0)),b("FONTTYPE",'
const olderRoles='if(e.byteLength===43&&i.getUint8(40)<=1&&i.getUint8(41)<=1)s.push(b("COMMENT",Ae(i.getUint8(40)!==0)),b("DESIGNATOR",Ae(i.getUint8(41)!==0)));'
if(binary.split(rolePoint).length!==2)throw Error('Review DXP role fields')
const markPoint='originalBinaryPayload:e,sourceLocation:n});for(let[l,v]of o.entries())'
if(!binary.includes(decodePoint)||!binary.includes(markPoint))throw Error('Check binary property adapter')
fs.writeFileSync(parserPath,binary
 .replace(rolePoint,()=>olderRoles+rolePoint)
 .replace(decodePoint,()=> 'let o=i.map(df),macANSI=globalThis.PowerTestEDA?.correctANSI(i,o,_e),a=gf(o,"RECORD");')
 .replace(markPoint,()=> 'originalBinaryPayload:e,sourceLocation:n});if(macANSI)globalThis.PowerTestEDA.markANSI(c);for(let[l,v]of o.entries())'))
// Preserve the existing renderer and add the native type-3 body adapter.
const three=fs.readFileSync(root+'cad-3d.js','utf8')
if(!three.includes('x.background=new ie("#e9eaed")')||!three.includes('setLayerFocus(st){'))throw Error('CAD 3D adapter needs review')
fs.writeFileSync(root+'cad-3d.js',addBoardCache(addLegacyStack(addSilkBatches(addPlaneSupport(addSpheres(three)))))
 .replace('x.background=new ie("#e9eaed")','x.background=new ie(document.documentElement.classList.contains("dark-theme")?"#292b31":"#e9eaed")')
 .replace('setLayerFocus(st){',()=> 'macCanvas(){if(u||!r)return null;f.render(x,S);return f.domElement},setMacAppearance(dark){if(x&&x.background){x.background.set(dark?"#292b31":"#e9eaed");$()}},setLayerFocus(st){'))
copy('ui/welcome.svg','welcome.svg')
for(const f of ['cmaps','standard_fonts','wasm','iccs','LICENSE','legacy/build/pdf.worker.mjs'])copy('node_modules/pdfjs-dist/'+f,'pdfjs/'+f)
copy('node_modules/fflate/LICENSE','fflate-LICENSE')
const plugin=read('drawingsPlugin.js')
const scripts=Array.from(plugin.split('const scripts = [')[1].split(']')[0].matchAll(/'([^']+)'/g),m=>m[1])
scripts.unshift('eda.js')
const base=read('index.html')
const section=base.slice(base.indexOf('<section id="page-drawings"'),base.indexOf('<section id="page-settings"')).trim().replace('class="page drawings-page"', 'class="page drawings-page active"')
const dialogs=['cad-layers','cad-remove-dialog'].map(id=>{const i=base.indexOf('<dialog id="'+id+'"');return base.slice(i,base.indexOf('</dialog>',i)+9)})
if(!section||scripts.length<10||dialogs.some(s=>!s))throw Error('PowerTest template mismatch')
const html=read('drawings-viewer.html').replace('<!-- DRAWINGS_WORKSPACE -->',()=>fs.readFileSync('ui/shell.html','utf8')+section+dialogs.join('\n'))
.replace('<!-- DRAWINGS_STYLES -->',['styles','cad-ui','document-ui','cad-editor-ui','browser'].map(n=>'<link rel="stylesheet" href="'+n+'.css">').join(''))
.replace('<!-- DRAWINGS_SCRIPTS -->',scripts.map(n=>'<script src="'+n+'"></script>').join(''))
.replace('/src/features/drawings/browser.js','browser.js')
.replace('本地图纸查看器 · PowerTest','图纸').replace('松开以导入文件','松开以添加到图纸库')
.replace(/<script>document\.documentElement.*?<\/script>/,'')
fs.writeFileSync(root+'index.html',html)
await build({entryPoints:['src/browser.js','src/archive-worker.js'],bundle:true,format:'esm',outdir:root})
for(const name of ['mac','viewer'])fs.appendFileSync(root+'browser.css',fs.readFileSync('ui/'+name+'.css'))
copy('ui/wave.css','waveform/mac.css')
copy('ui/wave.js','waveform/mac.js')
const waveform=root+'waveform/waveform-viewer.html'
fs.writeFileSync(waveform,fs.readFileSync(waveform,'utf8')
 .replace('</head>','<link rel="stylesheet" href="./mac.css"></head>')
 .replace('</body>','<script type="module" src="./mac.js"></script></body>'))
