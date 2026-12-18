/* Inert DrawingML shape/connector preview. No macros, links or source SVG are executed. */
(function (root) {
  'use strict';
  const NS = 'http://www.w3.org/2000/svg', EMU = 9525, ID = [1, 0, 0, 1, 0, 0];
  const THEME = ['FFFFFF', '000000', 'E7E6E6', '44546A', '4472C4', 'ED7D31', 'A5A5A5', 'FFC000', '5B9BD5', '70AD47', '0563C1', '954F72'];
  const SCHEME = ['lt1', 'dk1', 'lt2', 'dk2', 'accent1', 'accent2', 'accent3', 'accent4', 'accent5', 'accent6', 'hlink', 'folHlink'];
  const cachedThemes = new WeakMap();
  function attr(n, k) { if (!n || !n.attrs) return undefined; if (Object.prototype.hasOwnProperty.call(n.attrs, k)) return n.attrs[k]; const a = Object.keys(n.attrs).find(x => x.split(':').pop() === k); return a === undefined ? undefined : n.attrs[a]; }
  function child(n, k) { return n && (n.children || []).find(x => x.name === k); }
  function children(n, k) { return n ? (n.children || []).filter(x => x.name === k) : []; }
  function first(n, k) { if (!n) return undefined; for (const c of n.children || []) { if (c.name === k) return c; const f = first(c, k); if (f) return f; } }
  function num(v, fallback) { if (v === '' || v === undefined || v === null) return fallback; const n = Number(v); return Number.isFinite(n) ? n : fallback; }
  function clamp(v, lo, hi, fallback) { return Math.min(hi, Math.max(lo, num(v, fallback))); }
  function yes(v) { return v === '1' || v === 'true'; }
  function warn(ctx, message) { const s = (ctx.sheetName ? ctx.sheetName + '：' : '') + message; if (typeof ctx.warn === 'function') ctx.warn(message); else if (ctx.warnings && !ctx.warnings.includes(s)) ctx.warnings.push(s); }
  function mul(a, b) { return [a[0]*b[0]+a[2]*b[1], a[1]*b[0]+a[3]*b[1], a[0]*b[2]+a[2]*b[3], a[1]*b[2]+a[3]*b[3], a[0]*b[4]+a[2]*b[5]+a[4], a[1]*b[4]+a[3]*b[5]+a[5]]; }
  function point(m, x, y) { return { x: m[0]*x+m[2]*y+m[4], y: m[1]*x+m[3]*y+m[5] }; }
  function translate(x, y) { return [1, 0, 0, 1, x, y]; }
  function transform(xf, w, h) {
    const angle = num(attr(xf, 'rot'), 0) / 60000 * Math.PI / 180, c = Math.cos(angle), s = Math.sin(angle);
    return mul(translate(w/2, h/2), mul([c, s, -s, c, 0, 0], mul([yes(attr(xf, 'flipH')) ? -1 : 1, 0, 0, yes(attr(xf, 'flipV')) ? -1 : 1, 0, 0], translate(-w/2, -h/2))));
  }
  function safeNumber(n) { return Number.isFinite(n) && Math.abs(n) <= 10000000; }
  function hsl(rgb) {
    const [r,g,b]=rgb.map(c=>clamp(c/255,0,1,0)),max=Math.max(r,g,b),min=Math.min(r,g,b),d=max-min,l=(max+min)/2;
    let h=0,s=0;if(d){s=d/(1-Math.abs(2*l-1));h=max===r?((g-b)/d)%6:max===g?(b-r)/d+2:(r-g)/d+4;h=((h*60)%360+360)%360;}return[h,s,l];
  }
  function fromHsl(value) { const h=((value[0]%360)+360)%360,s=clamp(value[1],0,1,0),l=clamp(value[2],0,1,0),c=(1-Math.abs(2*l-1))*s,x=c*(1-Math.abs((h/60)%2-1)),m=l-c/2;const p=h<60?[c,x,0]:h<120?[x,c,0]:h<180?[0,c,x]:h<240?[0,x,c]:h<300?[x,0,c]:[c,0,x];return p.map(v=>(v+m)*255); }
  function themeTree(ctx) {
    if (ctx.themeTree) return ctx.themeTree;
    if (!ctx.wb || typeof ctx.wb !== 'object' || !ctx.xml || !ctx.fileText) return null;
    if (cachedThemes.has(ctx.wb)) return cachedThemes.get(ctx.wb);
    let tree = null;
    try { const raw = ctx.fileText(ctx.wb, 'xl/theme/theme1.xml'); if (raw) tree = ctx.xml(raw); } catch (_) { warn(ctx, '主题样式读取失败，Office 形状使用内置主题颜色'); }
    cachedThemes.set(ctx.wb, tree); return tree;
  }
  function drawingColor(container, ctx, fallback) {
    if (!container) return fallback;
    const colorNode = /^(srgbClr|schemeClr|sysClr|scrgbClr|prstClr)$/.test(container.name) ? container : (container.children || []).find(c => /^(srgbClr|schemeClr|sysClr|scrgbClr|prstClr)$/.test(c.name));
    if (!colorNode) return fallback;
    let hex, opacity = 1;
    const kind = colorNode.name, value = attr(colorNode, 'val');
    if (kind === 'srgbClr') hex = value;
    else if (kind === 'sysClr') hex = attr(colorNode, 'lastClr');
    else if (kind === 'schemeClr') {
      const key = ({ tx1:'dk1', tx2:'dk2', bg1:'lt1', bg2:'lt2' })[value] || value;
      hex = ctx.themeScheme && ctx.themeScheme[key];
      if (!hex) { const index = SCHEME.indexOf(key); hex = index >= 0 ? (ctx.theme && ctx.theme[index]) || THEME[index] : undefined; }
      if (key === 'phClr' && fallback) { hex=fallback.color;opacity=fallback.opacity; }
    } else if (kind === 'scrgbClr') hex = ['r','g','b'].map(k => Math.round(clamp(attr(colorNode,k),0,100000,0)*255/100000).toString(16).padStart(2,'0')).join('');
    else hex = ({ black:'000000', white:'FFFFFF', red:'FF0000', blue:'0000FF', green:'008000', yellow:'FFFF00', gray:'808080', ltGray:'D3D3D3', dkGray:'A9A9A9', orange:'FFA500', transparent:'000000' })[value];
    hex = String(hex || '').replace(/^#/, ''); if (!/^[a-f\d]{6}$/i.test(hex)) { warn(ctx, 'Office 形状包含暂不支持的颜色类型'); return fallback; }
    let rgb = [0,2,4].map(i => parseInt(hex.slice(i,i+2),16));
    for (const mod of colorNode.children || []) {
      const v = num(attr(mod,'val'),0)/100000;
      if (mod.name === 'alpha') opacity = clamp(v,0,1,1);
      else if (mod.name === 'alphaMod') opacity *= clamp(v,0,1,1);
      else if (mod.name === 'alphaOff') opacity += v;
      else if (mod.name === 'tint') rgb = rgb.map(c => c*clamp(v,0,1,0)+255*(1-clamp(v,0,1,0)));
      else if (mod.name === 'shade') rgb = rgb.map(c => c*v);
      else if (/^(lum|sat|hue)(Mod|Off)?$/.test(mod.name)) { const a=hsl(rgb),key=mod.name.startsWith('lum')?2:mod.name.startsWith('sat')?1:0,amount=key===0?num(attr(mod,'val'),0)/60000:v;if(mod.name.endsWith('Mod'))a[key]*=v;else if(mod.name.endsWith('Off'))a[key]+=amount;else a[key]=amount;rgb=fromHsl(a); }
      else if (/^(red|green|blue)(Mod|Off)?$/.test(mod.name)) { const k=mod.name.startsWith('red')?0:mod.name.startsWith('green')?1:2;rgb[k]=mod.name.endsWith('Mod')?rgb[k]*v:mod.name.endsWith('Off')?rgb[k]+255*v:255*v; }
      else if (mod.name === 'inv') rgb = rgb.map(c => 255-c);
      else if (mod.name === 'gray') { const g = rgb[0]*0.299+rgb[1]*0.587+rgb[2]*0.114; rgb = [g,g,g]; }
      else warn(ctx, 'Office 形状包含暂不支持的颜色变换 ' + mod.name);
    }
    return { color: '#' + rgb.map(c => Math.round(clamp(c,0,255,0)).toString(16).padStart(2,'0')).join('').toUpperCase(), opacity: clamp(opacity,0,1,1) };
  }
  function paint(parent, ctx, fallback) {
    if (!parent) return fallback;
    if (child(parent,'noFill')) return null;
    const solid = child(parent,'solidFill'); if (solid) return drawingColor(solid,ctx,fallback);
    for (const k of ['gradFill','pattFill','blipFill','grpFill']) if (child(parent,k)) { warn(ctx, 'Office 形状的渐变、图案或图片填充暂不显示'); return null; }
    return fallback;
  }
  function style(node, props, ctx) {
    const refs = child(node,'style'), lnRef = child(refs,'lnRef'), fillRef = child(refs,'fillRef'), fontRef = child(refs,'fontRef'),effectRef=child(refs,'effectRef');
    let themeLn = null, themeFill = null;
    const tree = themeTree(ctx), fmt = first(tree,'fmtScheme');
    if (fmt) { const i = num(attr(lnRef,'idx'),0); themeLn = children(child(fmt,'lnStyleLst'),'ln')[i-1]; const j = num(attr(fillRef,'idx'),0); const fills = child(fmt,j>=1001?'bgFillStyleLst':'fillStyleLst'); themeFill = fills && fills.children[j>=1001?j-1001:j-1]; }
    const effect=children(child(fmt,'effectStyleLst'),'effectStyle')[num(attr(effectRef,'idx'),0)-1];if(effect&&(first(effect,'effectLst')&&first(effect,'effectLst').children.length||first(effect,'scene3d')||first(effect,'sp3d')))warn(ctx,'Office 形状的主题阴影或三维效果暂不显示');
    const defaultLineColor = drawingColor(lnRef,ctx,{color:'#000000',opacity:1});
    const defaultFillColor = drawingColor(fillRef,ctx,{color:'#FFFFFF',opacity:1});
    let fill = num(attr(fillRef,'idx'),-1) === 0 ? null : defaultFillColor;
    if (themeFill && themeFill.name !== 'solidFill') { warn(ctx,'Office 形状的主题渐变或图案填充暂不显示'); fill = null; }
    if (themeFill && themeFill.name === 'solidFill') fill = drawingColor(themeFill,ctx,defaultFillColor);
    fill = paint(props,ctx,fill);
    const ln = child(props,'ln'), lineBase = themeLn || ln;
    let stroke = num(attr(lnRef,'idx'),-1) === 0 ? null : defaultLineColor;
    if (themeLn) stroke = paint(themeLn,ctx,stroke);
    stroke = paint(ln,ctx,stroke);
    const width = clamp(num(attr(ln,'w'),num(attr(lineBase,'w'),9525))/EMU,0,256,1);
    if (width === 0) stroke = null;
    const dashNode = child(ln,'prstDash') || child(lineBase,'prstDash'), dashName = attr(dashNode,'val') || 'solid';
    const dash = ({ solid:[], dot:[1,3], sysDot:[1,1], dash:[4,3], sysDash:[3,1], lgDash:[8,3], dashDot:[4,3,1,3], sysDashDot:[3,1,1,1], lgDashDot:[8,3,1,3], lgDashDotDot:[8,3,1,3,1,3], sysDashDotDot:[3,1,1,1,1,1] })[dashName];
    if (!dash) warn(ctx,'Office 连接线包含暂不支持的虚线样式');
    const customDash = child(ln,'custDash'); let dashes = dash || [];
    if (customDash) dashes = children(customDash,'ds').slice(0,64).flatMap(d => [clamp(attr(d,'d'),0,10000000,100000)/100000,clamp(attr(d,'sp'),0,10000000,100000)/100000]);
    const cap = attr(ln,'cap') || attr(lineBase,'cap'), join = child(ln,'round') ? 'round' : child(ln,'bevel') ? 'bevel' : 'miter';
    const arrow = k => { const a = child(ln,k) || child(lineBase,k), t = attr(a,'type') || 'none'; if (!['none','triangle','arrow','stealth','diamond','oval'].includes(t)) { warn(ctx,'Office 连接线包含暂不支持的箭头 ' + t); return null; } return t === 'none' ? null : {type:t,width:attr(a,'w') || 'med',length:attr(a,'len') || 'med'}; };
    if (ln && attr(ln,'cmpd') && attr(ln,'cmpd') !== 'sng') warn(ctx,'Office 连接线的复合描边按单线预览');
    return {fill,stroke,width,dash:dashes.map(d=>d*width),cap:cap==='rnd'?'round':cap==='sq'?'square':'butt',join,head:arrow('headEnd'),tail:arrow('tailEnd'),font:drawingColor(fontRef,ctx,{color:'#000000',opacity:1})};
  }
  function adjustments(geom) { const out = Object.create(null); for (const gd of children(child(geom,'avLst'),'gd')) { const m = /^val\s+(-?[\d.]+)$/.exec(attr(gd,'fmla') || ''); if (m) out[attr(gd,'name')] = Number(m[1]); } return out; }
  function preset(name, w, h, geom, ctx) {
    const adj = adjustments(geom), q = (key, def, lo, hi) => clamp(adj[key],lo,hi,def)/100000;
    const polygon = pts => [['M',...pts[0]],...pts.slice(1).map(p=>['L',...p]),['Z']];
    let path, open = false;
    if (name === 'rect') path = polygon([[0,0],[w,0],[w,h],[0,h]]);
    else if (name === 'roundRect') { const r = Math.min(w,h)*q('adj',16667,0,50000); path = [['M',r,0],['L',w-r,0],['Q',w,0,w,r],['L',w,h-r],['Q',w,h,w-r,h],['L',r,h],['Q',0,h,0,h-r],['L',0,r],['Q',0,0,r,0],['Z']]; }
    else if (name === 'ellipse') path = [['M',w,h/2],['A',w/2,h/2,0,1,1,0,h/2],['A',w/2,h/2,0,1,1,w,h/2],['Z']];
    else if (name === 'triangle') path = polygon([[w*q('adj',50000,0,100000),0],[w,h],[0,h]]);
    else if (name === 'rtTriangle') path = polygon([[0,0],[w,h],[0,h]]);
    else if (name === 'diamond') path = polygon([[w/2,0],[w,h/2],[w/2,h],[0,h/2]]);
    else if (name === 'parallelogram') { const d = Math.min(w,h)*q('adj',25000,0,50000); path = polygon([[d,0],[w,0],[w-d,h],[0,h]]); }
    else if (name === 'trapezoid') { const d = Math.min(w,h)*q('adj',25000,0,50000); path = polygon([[d,0],[w-d,0],[w,h],[0,h]]); }
    else if (name === 'hexagon') { const d = Math.min(w,h)*q('adj',25000,0,50000); path = polygon([[d,0],[w-d,0],[w,h/2],[w-d,h],[d,h],[0,h/2]]); }
    else if (name === 'pentagon') path = polygon([[w/2,0],[w,h*0.382],[w*0.809,h],[w*0.191,h],[0,h*0.382]]);
    else if (name === 'line' || name === 'straightConnector1') { path = [['M',0,0],['L',w,h]]; open = true; }
    else if (/^bentConnector[2-5]$/.test(name)) {
      const n = Number(name.slice(-1)), x = w*q('adj1',50000,-200000,300000), y = h*q('adj2',50000,-200000,300000), x2=w*q('adj3',75000,-200000,300000);
      path = n===2 ? [['M',0,0],['L',w,0],['L',w,h]] : n===3 ? [['M',0,0],['L',x,0],['L',x,h],['L',w,h]] : n===4 ? [['M',0,0],['L',x,0],['L',x,y],['L',w,y],['L',w,h]] : [['M',0,0],['L',x,0],['L',x,y],['L',x2,y],['L',x2,h],['L',w,h]]; open = true;
    } else if (name === 'curvedConnector2') { path=[['M',0,0],['Q',w,0,w,h]];open=true; }
    else if (name === 'curvedConnector3') { const x=w*q('adj1',50000,-200000,300000);path=[['M',0,0],['C',x,0,x,h,w,h]];open=true; }
    else if (['rightArrow','leftArrow','upArrow','downArrow','leftRightArrow','upDownArrow'].includes(name)) {
      const vertical = name==='upArrow'||name==='downArrow'||name==='upDownArrow', a=vertical?h:w, b=vertical?w:h;
      const shaft=q('adj1',50000,0,100000), head=Math.min(a/2,Math.min(a,b)*q('adj2',50000,0,100000)), t=b*(1-shaft)/2;
      let p = name==='leftRightArrow'||name==='upDownArrow' ? [[0,b/2],[head,0],[head,t],[a-head,t],[a-head,0],[a,b/2],[a-head,b],[a-head,b-t],[head,b-t],[head,b]] : [[0,t],[a-head,t],[a-head,0],[a,b/2],[a-head,b],[a-head,b-t],[0,b-t]];
      if (name==='leftArrow') p=p.map(v=>[a-v[0],v[1]]);
      if (vertical) p=p.map(v=>[v[1],name==='upArrow'?a-v[0]:v[0]]);
      path=polygon(p);
    } else if (name === 'chevron') { const d=Math.min(w,h)*q('adj',50000,0,100000);path=polygon([[0,0],[w-d,0],[w,h/2],[w-d,h],[0,h],[d,h/2]]); }
    else { warn(ctx,'Office 形状预设 ' + (name || '未指定') + ' 暂不支持，未替换为其他图形'); return null; }
    return [{commands:path,fill:!open,stroke:true}];
  }
  function custom(geom,w,h,ctx) {
    const values=Object.assign(Object.create(null),{w,h,l:0,t:0,r:w,b:h,hc:w/2,vc:h/2,wd2:w/2,hd2:h/2,ss:Math.min(w,h),ls:Math.max(w,h),cd2:10800000,cd4:5400000,cd8:2700000});
    const val = x => Object.prototype.hasOwnProperty.call(values,x) ? values[x] : num(x,NaN);
    for (const list of ['avLst','gdLst']) for (const gd of children(child(geom,list),'gd')) {
      const f=(attr(gd,'fmla') || '').trim().split(/\s+/), a=val(f[1]), b=val(f[2]), c=val(f[3]); let v;
      if(f[0]==='val')v=a;else if(f[0]==='+-')v=a+b-c;else if(f[0]==='*/'&&c)v=a*b/c;else if(f[0]==='+/'&&c)v=(a+b)/c;else if(f[0]==='?:')v=a>0?b:c;else if(f[0]==='abs')v=Math.abs(a);else if(f[0]==='min')v=Math.min(a,b);else if(f[0]==='max')v=Math.max(a,b);else if(f[0]==='pin')v=Math.max(a,Math.min(b,c));else if(f[0]==='sqrt')v=Math.sqrt(a);else if(f[0]==='mod')v=Math.hypot(a,b,c);else if(f[0]==='sin')v=a*Math.sin(b/60000*Math.PI/180);else if(f[0]==='cos')v=a*Math.cos(b/60000*Math.PI/180);else if(f[0]==='tan')v=a*Math.tan(b/60000*Math.PI/180);else if(f[0]==='at2')v=Math.atan2(b,a)*180/Math.PI*60000;
      if(!safeNumber(v)) { warn(ctx,'Office 自定义形状包含暂不支持的几何公式');return null; } values[attr(gd,'name')]=v;
    }
    const paths=children(child(geom,'pathLst'),'path');if(!paths.length||paths.length>128){warn(ctx,'Office 自定义形状路径为空或过多');return null;}
    const out=[];let count=0;
    for(const p of paths){const pw=num(attr(p,'w'),w),ph=num(attr(p,'h'),h);if(pw<=0||ph<=0){warn(ctx,'Office 自定义形状路径尺寸无效');return null;}const sx=w/pw,sy=h/ph,commands=[];let x=0,y=0;
      const pt=n=>{const px=val(attr(n,'x'))*sx,py=val(attr(n,'y'))*sy;if(!safeNumber(px)||!safeNumber(py))throw new Error('point');return[px,py];};
      try{for(const c of p.children||[]){if(++count>5000)throw new Error('limit');const pts=children(c,'pt');if(c.name==='moveTo'||c.name==='lnTo'){if(pts.length!==1)throw new Error('points');const v=pt(pts[0]);commands.push([c.name==='moveTo'?'M':'L',...v]);[x,y]=v;}
        else if(c.name==='cubicBezTo'||c.name==='quadBezTo'){if(pts.length!==(c.name==='cubicBezTo'?3:2))throw new Error('points');const a=pts.map(pt);commands.push([c.name==='cubicBezTo'?'C':'Q',...a.flat()]);[x,y]=a[a.length-1];}
        else if(c.name==='close')commands.push(['Z']);
        else if(c.name==='arcTo'){const rx=val(attr(c,'wR'))*sx,ry=val(attr(c,'hR'))*sy,start=val(attr(c,'stAng'))/60000*Math.PI/180,sweep=val(attr(c,'swAng'))/60000*Math.PI/180;if(![rx,ry,start,sweep].every(safeNumber)||rx<=0||ry<=0||Math.abs(sweep)>Math.PI*2+1e-8)throw new Error('arc');const angle=t=>Math.atan2(rx*Math.sin(t),ry*Math.cos(t));const s=angle(start),cx=x-rx*Math.cos(s),cy=y-ry*Math.sin(s);const pieces=Math.max(1,Math.ceil(Math.abs(sweep)/Math.PI));for(let i=1;i<=pieces;i++){const theta=angle(start+sweep*i/pieces),ex=cx+rx*Math.cos(theta),ey=cy+ry*Math.sin(theta);commands.push(['A',rx,ry,0,0,sweep>=0?1:0,ex,ey]);x=ex;y=ey;}}
        else throw new Error('command');}
      }catch(_){warn(ctx,'Office 自定义形状包含无效或暂不支持的路径命令');return null;}
      if(!commands.length||commands[0][0]!=='M'){warn(ctx,'Office 自定义形状缺少起点');return null;}const fill=attr(p,'fill')||'norm';if(!['none','norm'].includes(fill))warn(ctx,'Office 自定义形状的填充亮度效果按基础颜色预览');out.push({commands,fill:fill!=='none',stroke:attr(p,'stroke')!=='0'});
    }return out;
  }
  function text(node,w,h,ctx,defaultColor){
    const body=child(node,'txBody');if(!body)return null;const bp=child(body,'bodyPr'),vertical=attr(bp,'vert');
    if(vertical&&vertical!=='horz'){warn(ctx,'Office 形状的竖排文字暂不显示');return null;}
    if(child(bp,'prstTxWarp')&&attr(child(bp,'prstTxWarp'),'prst')!=='textNoShape')warn(ctx,'Office 艺术字变形按普通文字预览');
    const inset=(k,def)=>clamp(num(attr(bp,k),def)/EMU,0,100000,def/EMU),auto=child(bp,'normAutofit'),scale=clamp(attr(auto,'fontScale'),1000,100000,100000)/100000;
    const result={left:inset('lIns',91440),right:inset('rIns',91440),top:inset('tIns',45720),bottom:inset('bIns',45720),anchor:attr(bp,'anchor')||'t',wrap:attr(bp,'wrap')!=='none',rotation:num(attr(bp,'rot'),0)/60000,paragraphs:[]};
    let length=0;const list=child(body,'lstStyle');
    for(const p of children(body,'p').slice(0,200)){const pp=child(p,'pPr'),lvl=clamp(attr(pp,'lvl'),0,8,0),lp=child(list,'lvl'+(lvl+1)+'pPr'),base=child(pp,'defRPr')||child(lp,'defRPr')||child(p,'endParaRPr');
      const props=rp=>{const a=(k,def)=>attr(rp,k)===undefined?attr(base,k)===undefined?def:attr(base,k):attr(rp,k);const size=clamp(a('sz',1100),100,30000,1100)*4/300*scale;const fill=paint(rp,ctx,paint(base,ctx,defaultColor));const latin=child(rp,'latin')||child(base,'latin');return{size,bold:yes(a('b','0')),italic:yes(a('i','0')),underline:a('u','none')!=='none',baseline:clamp(a('baseline',0),-100000,100000,0)/100000,color:fill||defaultColor,font:String(attr(latin,'typeface')||'sans-serif').replace(/[\u0000-\u001f]/g,'').slice(0,100)};};
      const paragraph={align:attr(pp,'algn')||attr(lp,'algn')||'l',runs:[],spacing:1.2,after:0};const spacing=child(pp,'lnSpc')||child(lp,'lnSpc');if(spacing){const pct=child(spacing,'spcPct'),pts=child(spacing,'spcPts');if(pct)paragraph.spacing=clamp(attr(pct,'val'),10000,500000,120000)/100000;else if(pts)paragraph.lineHeight=clamp(attr(pts,'val'),100,50000,1200)*4/300;}
      const after=child(pp,'spcAft');if(child(after,'spcPts'))paragraph.after=clamp(attr(child(after,'spcPts'),'val'),0,50000,0)*4/300;
      const bullet=child(pp,'buChar')||child(lp,'buChar');if(bullet)paragraph.runs.push({text:String(attr(bullet,'char')||'•')+' ',...props(base)});
      if(child(pp,'buAutoNum'))warn(ctx,'Office 形状自动编号暂不显示');
      for(const r of p.children||[]){if(r.name==='br')paragraph.runs.push({text:'\n',...props(child(r,'rPr'))});else if(r.name==='r'||r.name==='fld'){const t=child(r,'t'),value=String(t&&t.text||'');length+=value.length;if(length>50000){warn(ctx,'Office 形状文字超出预览长度上限');break;}paragraph.runs.push({text:value,...props(child(r,'rPr'))});}}
      if(!paragraph.runs.length)paragraph.runs.push({text:'',...props(base)});result.paragraphs.push(paragraph);
    }if(children(body,'p').length>200)warn(ctx,'Office 形状段落超出预览上限');return result;
  }
  function geometryBounds(paths,w,h){let minX=0,minY=0,maxX=w,maxY=h;const add=(x,y)=>{minX=Math.min(minX,x);maxX=Math.max(maxX,x);minY=Math.min(minY,y);maxY=Math.max(maxY,y);};for(const p of paths){let current=[0,0],start=[0,0];for(const c of p.commands){if(c[0]==='A'){
      // SVG endpoint-to-center conversion; enclosing ellipse is conservative without a many-times oversized canvas.
      let rx=Math.abs(c[1]),ry=Math.abs(c[2]);const phi=c[3]*Math.PI/180,cs=Math.cos(phi),sn=Math.sin(phi),dx=(current[0]-c[6])/2,dy=(current[1]-c[7])/2,xp=cs*dx+sn*dy,yp=-sn*dx+cs*dy;
      if(rx&&ry&&(dx||dy)){const factor=xp*xp/(rx*rx)+yp*yp/(ry*ry);if(factor>1){const s=Math.sqrt(factor);rx*=s;ry*=s;}const den=rx*rx*yp*yp+ry*ry*xp*xp,k=(c[4]===c[5]?-1:1)*Math.sqrt(Math.max(0,(rx*rx*ry*ry-den)/(den||1))),cxp=k*rx*yp/ry,cyp=-k*ry*xp/rx,cx=cs*cxp-sn*cyp+(current[0]+c[6])/2,cy=sn*cxp+cs*cyp+(current[1]+c[7])/2,ex=Math.hypot(rx*cs,ry*sn),ey=Math.hypot(rx*sn,ry*cs);add(cx-ex,cy-ey);add(cx+ex,cy+ey);}else add(c[6],c[7]);current=[c[6],c[7]];
      }else if(c[0]==='Z'){current=start.slice();}else{for(let i=1;i+1<c.length;i+=2)add(c[i],c[i+1]);current=[c[c.length-2],c[c.length-1]];if(c[0]==='M')start=current.slice();}}}return{x:minX,y:minY,width:maxX-minX,height:maxY-minY};}
  function transformedBounds(b,m,pad){const points=[[b.x,b.y],[b.x+b.width,b.y],[b.x,b.y+b.height],[b.x+b.width,b.y+b.height]].map(p=>point(m,p[0],p[1]));const xs=points.map(p=>p.x),ys=points.map(p=>p.y);const px=pad*(Math.abs(m[0])+Math.abs(m[2])),py=pad*(Math.abs(m[1])+Math.abs(m[3]));return{x:Math.min(...xs)-px,y:Math.min(...ys)-py,width:Math.max(...xs)-Math.min(...xs)+2*px,height:Math.max(...ys)-Math.min(...ys)+2*py};}
  function parse(node,ctx){ctx=ctx||{};if(!node||!['sp','cxnSp','grpSp'].includes(node.name))return null;const frame=ctx.frame||{},topProps=child(node,node.name==='grpSp'?'grpSpPr':'spPr'),topXf=child(topProps,'xfrm'),topExt=child(topXf,'ext');const width=num(frame.width,num(attr(topExt,'cx'),0)/EMU),height=num(frame.height,num(attr(topExt,'cy'),0)/EMU);
    if(!safeNumber(width)||!safeNumber(height)||width<0||height<0){warn(ctx,'Office 形状尺寸无效，未显示');return null;}
    if(width===0&&height===0){warn(ctx,'已跳过零尺寸 Office 形状残留');return null;}
    const scene={width,height,bounds:{x:0,y:0,width,height},items:[],kind:'office-shapes'};let objectCount=0;
    function visit(n,w,h,m,depth){const nv=child(n,n.name==='grpSp'?'nvGrpSpPr':n.name==='cxnSp'?'nvCxnSpPr':'nvSpPr');if(yes(attr(child(nv,'cNvPr'),'hidden')))return;if(++objectCount>500||depth>12){warn(ctx,'Office 组合形状超出预览复杂度上限');return;}const props=child(n,n.name==='grpSp'?'grpSpPr':'spPr'),xf=child(props,'xfrm');const matrix=mul(m,transform(xf,w,h));if(!matrix.every(safeNumber)){warn(ctx,'Office 形状变换无效');return;}
      if(n.name==='grpSp'){const co=child(xf,'chOff'),ce=child(xf,'chExt'),cw=num(attr(ce,'cx'),0)/EMU,ch=num(attr(ce,'cy'),0)/EMU;if(!(cw>0&&ch>0)){warn(ctx,'Office 组合形状缺少有效子坐标范围');return;}const sx=w/cw,sy=h/ch;const local=mul(matrix,[sx,0,0,sy,-num(attr(co,'x'),0)/EMU*sx,-num(attr(co,'y'),0)/EMU*sy]);for(const c of n.children||[]){if(['sp','cxnSp','grpSp'].includes(c.name)){const cp=child(c,c.name==='grpSp'?'grpSpPr':'spPr'),cx=child(cp,'xfrm'),off=child(cx,'off'),ext=child(cx,'ext');const x=num(attr(off,'x'),0)/EMU,y=num(attr(off,'y'),0)/EMU,cw2=num(attr(ext,'cx'),0)/EMU,ch2=num(attr(ext,'cy'),0)/EMU;if([x,y,cw2,ch2].every(safeNumber)&&cw2>=0&&ch2>=0&&(cw2||ch2))visit(c,cw2,ch2,mul(local,translate(x,y)),depth+1);else warn(ctx,'Office 组合中无效或零尺寸形状未显示');}else if(!['nvGrpSpPr','grpSpPr','extLst'].includes(c.name))warn(ctx,'Office 组合中的 '+c.name+' 对象暂不显示');}return;}
      if(!props){warn(ctx,'Office 形状缺少几何属性');return;}const geom=child(props,'prstGeom'),cust=child(props,'custGeom'),paths=geom?preset(attr(geom,'prst'),w,h,geom,ctx):cust?custom(cust,w,h,ctx):null;if(!paths){if(!geom&&!cust)warn(ctx,'Office 形状缺少支持的几何定义');return;}
      if(child(props,'scene3d')||child(props,'sp3d'))warn(ctx,'Office 形状的三维效果暂不显示');if(child(props,'effectLst')&&(child(props,'effectLst').children||[]).length||child(props,'effectDag'))warn(ctx,'Office 形状的阴影、发光等效果暂不显示');
      const s=style(n,props,ctx),t=text(n,w,h,ctx,s.font);if(paths.every(p=>!p.fill)&&!s.stroke&&!t)return;
      const item={width:w,height:h,matrix,paths,style:s,text:t};const pad=s.stroke?Math.max(s.width/2,(s.head||s.tail)?s.width*7:0):0;item.bounds=transformedBounds(geometryBounds(paths,w,h),matrix,pad);scene.items.push(item);
    }
    visit(node,width,height,ID,0);if(!scene.items.length)return null;const b=scene.items.map(i=>i.bounds),x=Math.min(0,...b.map(v=>v.x)),y=Math.min(0,...b.map(v=>v.y));scene.bounds={x,y,width:Math.max(width,...b.map(v=>v.x+v.width))-x,height:Math.max(height,...b.map(v=>v.y+v.height))-y};return scene;
  }
  function element(doc,name,attrs){const n=doc.createElementNS(NS,name);for(const k of Object.keys(attrs||{}))if(attrs[k]!==undefined&&attrs[k]!==null)n.setAttribute(k,String(attrs[k]));return n;}
  function pathData(commands){return commands.map(c=>c[0]+(c.length>1?c.slice(1).map(v=>Number(v.toFixed(5))).join(' '):'')).join(' ');}
  function arrowGeometry(type,x,y,angle,width,size){const len=width*({sm:3,med:5,lg:7}[size.length]||5),spread=width*({sm:2,med:3,lg:5}[size.width]||3)/2;let pts=type==='triangle'?[[0,0],[-len,-spread],[-len,spread]]:type==='stealth'?[[0,0],[-len,-spread],[-len*0.7,0],[-len,spread]]:type==='diamond'?[[0,0],[-len/2,-spread],[-len,0],[-len/2,spread]]:type==='arrow'?[[ -len,-spread],[0,0],[-len,spread]]:[];const c=Math.cos(angle),s=Math.sin(angle);pts=pts.map(p=>[x+c*p[0]-s*p[1],y+s*p[0]+c*p[1]]);return{pts,len,spread,angle,x,y};}
  function endpoints(commands){let start=null,end=null,firstDir=null,lastDir=null,current=null;for(const c of commands){if(c[0]==='M'){current=[c[1],c[2]];if(!start)start=current.slice();}else if(c[0]==='L'||c[0]==='C'||c[0]==='Q'||c[0]==='A'){const next=c[0]==='A'?[c[6],c[7]]:[c[c.length-2],c[c.length-1]];const tangent=c[0]==='C'?[c[3],c[4]]:c[0]==='Q'?[c[1],c[2]]:current;const from=c[0]==='C'||c[0]==='Q'?[c[1],c[2]]:next;if(!firstDir&&current&&(from[0]!==current[0]||from[1]!==current[1]))firstDir=[from[0]-current[0],from[1]-current[1]];if(tangent)lastDir=[next[0]-tangent[0],next[1]-tangent[1]];current=next;end=next;}}return start&&end?{start,end,first:firstDir||[end[0]-start[0],end[1]-start[1]],last:lastDir||[end[0]-start[0],end[1]-start[1]]}:null;}
  function appendArrow(doc,parent,a,p,direction,stroke,width){if(!a)return;const ang=Math.atan2(direction[1],direction[0]),g=arrowGeometry(a.type,p[0],p[1],ang,width,a),attrs={fill:a.type==='arrow'?'none':stroke.color,'fill-opacity':stroke.opacity,stroke:stroke.color,'stroke-opacity':stroke.opacity,'stroke-width':width,'stroke-linejoin':'round'};if(a.type==='oval'){const node=element(doc,'ellipse',{...attrs,cx:p[0]-Math.cos(ang)*g.len/2,cy:p[1]-Math.sin(ang)*g.len/2,rx:g.len/2,ry:g.spread,transform:'rotate('+(ang*180/Math.PI)+' '+(p[0]-Math.cos(ang)*g.len/2)+' '+(p[1]-Math.sin(ang)*g.len/2)+')'});parent.appendChild(node);}else parent.appendChild(element(doc,a.type==='arrow'?'polyline':'polygon',{...attrs,points:g.pts.map(v=>v.map(n=>Number(n.toFixed(5))).join(',')).join(' ')}));}
  function charWidth(ch,size){return (/\s/.test(ch)?0.3:/[\u2e80-\uffef]/.test(ch)?1:/[ilI.,'!|:;]/.test(ch)?0.28:/[MW@%]/.test(ch)?0.85:0.56)*size;}
  function textLines(item){const t=item.text;if(!t)return[];const available=Math.max(1,item.width-t.left-t.right),lines=[];for(const p of t.paragraphs){const baseSize=p.runs[0]?p.runs[0].size:44/3;let line={runs:[],width:0,size:baseSize,align:p.align,spacing:p.spacing,lineHeight:p.lineHeight,after:0};const push=()=>{lines.push(line);line={runs:[],width:0,size:baseSize,align:p.align,spacing:p.spacing,lineHeight:p.lineHeight,after:0};};for(const r of p.runs){let segment='';const add=()=>{if(segment){line.runs.push({...r,text:segment});segment='';}};for(const ch of r.text){if(ch==='\n'){add();push();continue;}const cw=charWidth(ch,r.size);if(t.wrap&&line.width+cw>available&&line.width>0){add();push();}segment+=ch;line.width+=cw;line.size=Math.max(line.size,r.size);}add();}line.size=line.size||baseSize;line.after=p.after;push();}return lines;}
  function appendText(doc,parent,item){const t=item.text;if(!t)return;const lines=textLines(item),height=lines.reduce((s,l)=>s+(l.lineHeight||l.size*l.spacing)+l.after,0),space=Math.max(0,item.height-t.top-t.bottom);let y=t.top+(t.anchor==='ctr'?(space-height)/2:t.anchor==='b'?space-height:0);const g=element(doc,'g',t.rotation?{transform:'rotate('+t.rotation+' '+item.width/2+' '+item.height/2+')'}:{});for(const l of lines){const lineHeight=l.lineHeight||l.size*l.spacing;y+=l.size;let x=t.left;const align=l.align==='ctr'?'middle':l.align==='r'?'end':'start';if(align==='middle')x=(t.left+item.width-t.right)/2;else if(align==='end')x=item.width-t.right;const line=element(doc,'text',{x,y,'text-anchor':align,'xml:space':'preserve'});for(const r of l.runs){const span=element(doc,'tspan',{'font-size':r.size,'font-family':r.font,'font-weight':r.bold?'700':'400','font-style':r.italic?'italic':'normal','text-decoration':r.underline?'underline':undefined,fill:r.color.color,'fill-opacity':r.color.opacity,'baseline-shift':r.baseline?r.baseline*100+'%':undefined});span.textContent=r.text;line.appendChild(span);}g.appendChild(line);y+=lineHeight-l.size+l.after;}parent.appendChild(g);}
  function render(scene,doc){if(!scene||!doc||!Array.isArray(scene.items))return null;const svg=element(doc,'svg',{viewBox:'0 0 '+Math.max(1,scene.width)+' '+Math.max(1,scene.height),width:Math.max(1,scene.width),height:Math.max(1,scene.height),overflow:'visible',role:'img','aria-label':'Office 形状与连接线'});for(const item of scene.items){const g=element(doc,'g',{transform:'matrix('+item.matrix.join(' ')+')'}),s=item.style;for(const p of item.paths){const attrs={d:pathData(p.commands),fill:p.fill&&s.fill?s.fill.color:'none','fill-opacity':s.fill?s.fill.opacity:1,stroke:p.stroke&&s.stroke?s.stroke.color:'none','stroke-opacity':s.stroke?s.stroke.opacity:1,'stroke-width':s.width,'stroke-linecap':s.cap,'stroke-linejoin':s.join,'stroke-dasharray':s.dash.length?s.dash.join(' '):undefined};g.appendChild(element(doc,'path',attrs));if(p.stroke&&s.stroke&&(s.head||s.tail)){const e=endpoints(p.commands);if(e){appendArrow(doc,g,s.head,e.start,[-e.first[0],-e.first[1]],s.stroke,s.width);appendArrow(doc,g,s.tail,e.end,e.last,s.stroke,s.width);}}}appendText(doc,g,item);svg.appendChild(g);}return svg;}
  root.PowerTestSheetShapes=Object.freeze({parse,render});
})(typeof self!=='undefined'?self:globalThis);
