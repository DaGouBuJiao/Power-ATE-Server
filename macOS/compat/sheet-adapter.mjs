export function addSheetProjection(code){
  const sheet='[o,a]=Zd(i),s={minX:0,minY:0,maxX:o,maxY:a},c=t.viewBox?'
  const visible='function So(e,t){let n=e.getNumber("OWNERPARTID")'
  if(code.split(sheet).length!==2||code.split(visible).length!==2||!code.includes('o=jd[Number(r)]')||
     !code.includes('function xo(e,t){if(t.document)return t.document.getParent(e)'))throw Error('Review Altium sheet frame adapter')
  // Reuse the parser's own table of standard sheets, activation of
  // component units and visible display modes.
  return code.replace(sheet,()=> '[o,a,s]=globalThis.PowerTestEDA.sheetFrame(e,i,r,jd),c=t.viewBox?')
    .replace(visible,()=> 'function So(e,t){if(e.recordKind==="41"&&globalThis.PowerTestEDA.modelProperty(e,xo(e,t)))return false;let n=e.getNumber("OWNERPARTID")')
}
