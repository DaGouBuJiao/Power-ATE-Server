/* PowerTest offline DWG/DXF adapter. Files stay in the caller's CAD worker. */
(function (root) {
  'use strict';
  var states = new WeakMap(), MAX_INPUT = 128 * 1024 * 1024, MAX_OUTPUT = 96 * 1024 * 1024;
  var MAX_PRIMITIVES = 250000, TAU = Math.PI * 2, IDENTITY = [1, 0, 0, 1, 0, 0];
  var moduleBase = typeof document === 'object' && document.currentScript ? document.currentScript.src : root.location && root.location.href;
  var wasmReady = null;
  function fail(message, code) { var e = new Error(message); e.code = code || 'DRAWING_INVALID'; return e; }
  function cancelled(signal) { if (signal && signal.aborted) { var e = fail('图纸操作已取消', 'CAD_ABORTED'); e.name = 'AbortError'; throw e; } }
  function escape(value) { return String(value == null ? '' : value).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&apos;' }[c]; }); }
  // SVG accepts scientific notation. Keep every finite source coordinate rather
  // than collapsing valid sub-1e-7 drawing-unit edges with fixed rounding.
  function n(value) { return Number.isFinite(value) ? String(value===0?0:value) : '0'; }
  function point(p) { return p && Number.isFinite(p.x) && Number.isFinite(p.y); }
  function matrix(a, b) { return [a[0]*b[0]+a[2]*b[1], a[1]*b[0]+a[3]*b[1], a[0]*b[2]+a[2]*b[3], a[1]*b[2]+a[3]*b[3], a[0]*b[4]+a[2]*b[5]+a[4], a[1]*b[4]+a[3]*b[5]+a[5]]; }
  function transform(p, m) { return { x: m[0]*p.x+m[2]*p.y+m[4], y: m[1]*p.x+m[3]*p.y+m[5] }; }
  function box(points) { var b = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity }; points.forEach(function (p) { if (point(p)) { b.minX=Math.min(b.minX,p.x); b.minY=Math.min(b.minY,p.y); b.maxX=Math.max(b.maxX,p.x); b.maxY=Math.max(b.maxY,p.y); } }); return b.minX === Infinity ? null : b; }
  function merge(a, b) { if (!a) return b; if (!b) return a; return { minX: Math.min(a.minX,b.minX), minY: Math.min(a.minY,b.minY), maxX: Math.max(a.maxX,b.maxX), maxY: Math.max(a.maxY,b.maxY) }; }
  function svgBox(b, pad) { var w=b.maxX-b.minX,h=b.maxY-b.minY,p=Math.max(w,h,1)*(pad||0); return { x:b.minX-p,y:-b.maxY-p,width:Math.max(w+2*p,1e-4),height:Math.max(h+2*p,1e-4) }; }
  function color(value) { return '#' + (Number(value) >>> 0 & 0xffffff).toString(16).padStart(6,'0'); }
  function decodeCif(value){return String(value||'').replace(/\\U\+([0-9a-f]{4})/gi,function(_,h){return String.fromCharCode(parseInt(h,16));});}
  function textValue(text) {
    var literals=[];return decodeCif(String(text || '').replace(/\\([\\{}])/g,function(_,c){return '\u0000'+(literals.push(c)-1)+'\u0000';}))
      .replace(/%%[dD]/g,'°').replace(/%%[pP]/g,'±').replace(/%%[cC]/g,'⌀')
      .replace(/\\P/gi,'\n').replace(/\\~/g,' ').replace(/\\[LlOoKk]/g,'').replace(/\\[ACFHQTW][^;]*;/gi,'')
      .replace(/\\S([^;]*);/gi,function (_,s) { return s.replace(/[\^#]/g,'/'); }).replace(/[{}]/g,'').replace(/\u0000(\d+)\u0000/g,function(_,i){return literals[Number(i)];});
  }
  // Font codes are formatting scopes, not a document-wide encoding override.
  // Keep their source spelling for export while visiting only unescaped text.
  function visitMtext(value, visit) {
    var source=String(value||''),font={name:'',charset:null},stack=[],parts=[],start=0,i=0;
    function emit(type,end){if(end>start)parts.push(visit(type,source.slice(start,end),font));start=end;}
    while(i<source.length){var c=source[i];
      if(c==='{'||c==='}'){emit('plain',i);emit('scope',i+1);if(c==='{'){stack.push(font);font={name:font.name,charset:font.charset};}else if(stack.length)font=stack.pop();i++;continue;}
      if(c!=='\\'){i++;continue;}
      emit('plain',i);var next=source[i+1],end=i+2,type='command';
      if(next==='\\'||next==='{'||next==='}'){type='literal';}
      else if((next==='U'||next==='u')&&/^\+[0-9a-f]{4}/i.test(source.slice(i+2))){end=i+7;type='literal';}
      else if(/[ACFHQTWSfacfhqtws]/.test(next||'')&&source.indexOf(';',i+2)>=0){end=source.indexOf(';',i+2)+1;if(next==='f'||next==='F')type='font';}
      end=Math.min(end,source.length);var token=source.slice(i,end);emit(type,end);
      if(type==='font'){var name=decodeCif(token.slice(2,-1).split('|')[0]),charset=token.match(/\|c(\d+)(?:\||;)/i);font={name:name,charset:charset?Number(charset[1]):null};}
      i=end;
    }
    emit('plain',source.length);return parts.join('');
  }
  function legacyGbBytes(value) {
    var bytes=[],special='\u20ac\u0081\u201a\u0192\u201e\u2026\u2020\u2021\u02c6\u2030\u0160\u2039\u0152\u008d\u017d\u008f\u0090\u2018\u2019\u201c\u201d\u2022\u2013\u2014\u02dc\u2122\u0161\u203a\u0153\u009d\u017e\u0178';
    for(var i=0;i<value.length;i++){var code=value.charCodeAt(i),index=special.indexOf(value[i]);if(code<=0x7f||code>=0xa0&&code<=0xff)bytes.push(code);else if(index>=0)bytes.push(0x80+index);else return null;}
    return new Uint8Array(bytes);
  }
  function recoverLegacyMtext(value) {
    var recovered=0,text=visitMtext(value,function(type,part,font){
      if(type!=='plain'||font.charset!==134||!/[\u0080-\uffff]/.test(part))return part;
      var bytes=legacyGbBytes(part);if(!bytes)return part;
      try{var decoded=new TextDecoder('gbk',{fatal:true}).decode(bytes);if(decoded!==part&&/[\u3400-\u9fff]/.test(decoded)){recovered++;return decoded;}}catch(error){}
      return part;
    });return {text:text,recoveredRuns:recovered};
  }
  function cif(value){return value.replace(/[^\x00-\x7f]/g,function(c){return '\\U+'+c.charCodeAt(0).toString(16).toUpperCase().padStart(4,'0');});}
  function splitMtext(value){var tokens=value.match(/\\U\+[0-9a-f]{4}|\\[\\{}]|[\s\S]/gi)||[],chunks=[],chunk='';tokens.forEach(function(token){if(chunk.length+token.length>250){chunks.push(chunk);chunk='';}chunk+=token;});chunks.push(chunk);return chunks;}
  function normalizeConvertedDxf(bytes,version) {
    // This WASM writer emits UTF-8 even when its preserved header says AC1018 /
    // ANSI_1252. Provenance is known here; never guess UTF-8 for a native DXF.
    var source=new TextDecoder('utf-8',{fatal:true}).decode(bytes),runs=0,records=0;
    if(Number(version.slice(2))>=1021)return {bytes:bytes,text:source,recoveredRuns:0,recoveredRecords:0,cif:false};
    source=source.replace(/(^[ \t]*0[ \t]*\r?\n[ \t]*MTEXT[ \t]*\r?\n)([\s\S]*?)(?=^[ \t]*0[ \t]*\r?\n[ \t]*[A-Z][A-Z0-9_]*[ \t]*(?:\r?\n|$)|(?![\s\S]))/gm,function(_,head,body){
      var lines=body.split(/\r?\n/),tags=[],text='';for(var i=0;i+1<lines.length;i+=2){var code=Number(lines[i].trim()),pair={code:code,raw:lines[i],value:lines[i+1]};tags.push(pair);if(code===1||code===3)text+=pair.value;}
      if(!tags.some(function(t){return t.code===1||t.code===3;}))return head+body;
      var recovered=recoverLegacyMtext(text),chunks=splitMtext(cif(recovered.text)),written=false,out=[];runs+=recovered.recoveredRuns;if(recovered.recoveredRuns)records++;
      tags.forEach(function(tag){if(tag.code===1||tag.code===3){if(written)return;written=true;chunks.forEach(function(chunk,index){out.push(index===chunks.length-1?'  1':'  3',chunk);});}else out.push(tag.raw,tag.value);});return head+out.join('\r\n')+'\r\n';
    });
    // Pre-2007 DXF requires ASCII/CIF, including strings outside TEXT. Preserve
    // every geometric number and the source version instead of relabelling it.
    source=source.replace(/^([ \t]*(\d+)[ \t]*\r?\n)([^\r\n]*)(\r?\n|$)/gm,function(_,head,code,value,end){code=Number(code);var string=code<=9||code===100||code===101||code>=300&&code<=309||code>=410&&code<=419||code>=430&&code<=439||code>=470&&code<=479||code>=999&&code<=1003;return head+(string?cif(value):value)+end;});
    return {bytes:new TextEncoder().encode(source),text:source,recoveredRuns:runs,recoveredRecords:records,cif:true};
  }
  // Independently implemented planar SAT v400 reader; source/test contract is
  // retained in audit/cad-perf-rollback-20261020/region/. No HATCH substitution.
  var regionReader=(function(){
  'use strict';
  const TAU = Math.PI * 2;
  const SUPPORTED = new Set(['body', 'lump', 'shell', 'face', 'loop', 'coedge', 'edge', 'vertex', 'point', 'plane-surface', 'straight-curve', 'ellipse-curve']);
  class RegionError extends Error { constructor(reason) { super(reason); this.name = 'RegionError'; } }
  function check(condition, reason) { if (!condition) throw new RegionError(reason); }
  function number(v) { const n = Number(v); check(v !== '' && Number.isFinite(n), 'invalid numeric SAT field'); return n; }
  function vec(t, i) { return [number(t[i]), number(t[i + 1]), number(t[i + 2])]; }
  function add(a, b) { return a.map((v, i) => v + b[i]); }
  function sub(a, b) { return a.map((v, i) => v - b[i]); }
  function scale(a, k) { return a.map(v => v * k); }
  function dot(a, b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }
  function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function length(a) { return Math.hypot(...a); }
  function distance(a, b) { return length(sub(a, b)); }
  function point(a) { return { x: a[0], y: a[1] }; }
  function pointer(v) { check(/^\$-?\d+$/.test(v || ''), 'invalid SAT pointer'); return Number(v.slice(1)); }
  function sense(v) { check(v === 'forward' || v === 'reversed' || v === '0' || v === '1', 'unsupported SAT sense'); return v === 'reversed' || v === '1'; }
  function approx(a, b, eps) { return distance(a, b) <= eps; }
  function tagPair(tag) { return Array.isArray(tag) ? tag : [tag.code, tag.value]; }

  function decodeSatLines(encryptedLines) {
    return encryptedLines.map(line => {
      let out = '';
      for (let i = 0; i < line.length; i++) {
        const c = line.charCodeAt(i);
        check(c >= 32 && c <= 126, 'non-ASCII encrypted SAT');
        out += c === 32 ? ' ' : String.fromCharCode(159 - c);
        // AutoCAD inserts one protective space after an encoded capital A.
        if (c === 94) { check(line[i + 1] === ' ', 'malformed protected SAT character'); i++; }
      }
      return out;
    }).join('\n');
  }
  function extractRegionSat(tags) {
    const chunks = [];
    let modelerVersion = null;
    for (const tag of tags) {
      const [rawCode, value] = tagPair(tag), code = Number(rawCode);
      if (code === 70 && modelerVersion === null) modelerVersion = Number(value);
      if (code === 1) chunks.push(String(value));
      else if (code === 3) { check(chunks.length > 0, 'orphan SAT continuation'); chunks[chunks.length - 1] += String(value); }
      else if (code === 310) throw new RegionError('binary ACIS/SAB REGION is unsupported');
    }
    check(modelerVersion === null || modelerVersion === 1, 'unsupported modeler format');
    check(chunks.length > 0, 'REGION has no textual ACIS data');
    return decodeSatLines(chunks);
  }

  function parseSat(sat) {
    check(typeof sat === 'string' && sat.length <= 4 * 1024 * 1024, 'SAT payload too large or invalid');
    const rows = sat.trim().split(/\r?\n/);
    check(rows.length >= 4, 'missing SAT header');
    const version = number(rows[0].trim().split(/\s+/)[0]);
    check(version === 400, 'unsupported SAT version ' + version);
    const header = rows[2].trim().split(/\s+/);
    const units = number(header[0]), modelingTolerance = number(header[1]);
    check(units > 0 && modelingTolerance > 0, 'invalid SAT header scale/tolerance');
    const records = new Map(), pieces = rows.slice(3).join('\n').split('#');
    check(pieces.length <= 20001, 'too many SAT records');
    let sequence = 0;
    for (let raw of pieces) {
      raw = raw.trim();
      if (!raw || /^(?:End-of-ACIS-data|End-of-ASM-data)\s*$/.test(raw)) continue;
      const tokens = raw.split(/\s+/);
      let id = sequence;
      if (/^-\d+$/.test(tokens[0])) id = -Number(tokens.shift());
      const type = tokens.shift();
      check(SUPPORTED.has(type), 'unsupported ACIS type ' + type);
      check(!records.has(id), 'duplicate SAT record id');
      check(pointer(tokens[0]) === -1, 'SAT entity attributes are unsupported');
      records.set(id, { id, type, tokens }); sequence++;
    }
    check(records.size > 0, 'empty SAT model');
    // Tolerance is used only for validation. Coordinates stay in the source
    // DXF drawing units; SAT header millimeters-per-unit is not a second scale.
    const eps = Math.max(1e-10, Math.min(modelingTolerance, 1e-5));
    const visited = new Set(), metadata = { satVersion: version, satUnits: units, tolerance: eps, faces: 0, loops: 0, lines: 0, ellipses: 0, records: records.size };
    function record(id, expected, count) {
      const r = records.get(id);
      check(r && r.type === expected, 'broken SAT ' + expected + ' reference');
      if (count != null) check(r.tokens.length === count, 'unsupported SAT ' + expected + ' layout');
      visited.add(id); return r;
    }
    function getPtr(r, i) { return pointer(r.tokens[i]); }
    function nullPtr(r, i, why) { check(getPtr(r, i) === -1, why); }
    function vertex(id) {
      const v = record(id, 'vertex', 3); // owning edge may differ for shared vertices
      const p = record(getPtr(v, 2), 'point', 4);
      return vec(p.tokens, 1);
    }
    function chain(first, type, nextAt, visit) {
      const seen = new Set(); let id = first;
      while (id !== -1) {
        check(!seen.has(id), 'cyclic SAT ' + type + ' chain'); seen.add(id);
        const r = record(id, type); visit(r); id = getPtr(r, nextAt);
      }
      check(seen.size > 0, 'empty SAT ' + type + ' chain');
    }
    function ellipsePoint(c, major, minor, t) { return add(c, add(scale(major, Math.cos(t)), scale(minor, Math.sin(t)))); }
    function ellipseParam(p, c, major, minor, tolerance) {
      const q = sub(p, c), a2 = dot(major, major), b2 = dot(minor, minor);
      const t = Math.atan2(dot(q, minor) / b2, dot(q, major) / a2);
      check(approx(p, ellipsePoint(c, major, minor, t), tolerance), 'ellipse vertex does not lie on curve');
      return t;
    }
    function edgeSegment(co, plane) {
      const e = record(getPtr(co, 4), 'edge', 6);
      const sv = getPtr(e, 1), ev = getPtr(e, 2), start = vertex(sv), end = vertex(ev);
      const reverseCo = sense(co.tokens[5]), reverseEdge = sense(e.tokens[5]);
      const from = reverseCo ? end : start, to = reverseCo ? start : end;
      for (const p of [start, end]) check(Math.abs(dot(sub(p, plane.origin), plane.normal)) <= eps * 4, 'non-planar REGION vertex');
      const curve = records.get(getPtr(e, 4));
      check(curve != null, 'missing SAT edge curve'); visited.add(curve.id);
      if (curve.type === 'straight-curve') {
        check(curve.tokens.length === 9 && curve.tokens[7] === 'I' && curve.tokens[8] === 'I', 'unsupported straight curve bounds');
        const origin = vec(curve.tokens, 1), direction = vec(curve.tokens, 4), magnitude = length(direction);
        // A real edge may be shorter than the modeler's coincidence tolerance.
        // Keep every distinct source endpoint; tolerance must not erase geometry.
        check(magnitude > 0 && distance(start, end) > 0, 'degenerate straight REGION edge');
        check(length(cross(sub(start, origin), direction)) / magnitude <= eps * 4 && length(cross(sub(end, origin), direction)) / magnitude <= eps * 4, 'straight curve endpoints mismatch');
        const parameterDelta = dot(sub(end, start), direction);
        check(reverseEdge ? parameterDelta < 0 : parameterDelta > 0, 'straight curve edge sense mismatch');
        metadata.lines++;
        return { type: 1, start: point(from), end: point(to) };
      }
      check(curve.type === 'ellipse-curve', 'unsupported REGION edge curve ' + curve.type);
      check(curve.tokens.length === 13 && curve.tokens[11] === 'I' && curve.tokens[12] === 'I', 'unsupported ellipse curve bounds');
      const center = vec(curve.tokens, 1), normal = vec(curve.tokens, 4), major = vec(curve.tokens, 7), ratio = number(curve.tokens[10]);
      const normalLength = length(normal), radius = length(major);
      check(Math.abs(normalLength - 1) < 1e-6 && radius > eps && ratio > 0 && ratio <= 1 + 1e-8, 'invalid ellipse axes');
      check(Math.abs(normal[0]) < 1e-8 && Math.abs(normal[1]) < 1e-8 && Math.abs(major[2]) <= eps, 'tilted REGION ellipse is unsupported');
      check(Math.abs(dot(normal, major)) <= radius * 1e-7 && Math.abs(dot(sub(center, plane.origin), plane.normal)) <= eps * 4, 'ellipse is not on REGION plane');
      const minor = scale(cross(normal, major), ratio / normalLength);
      const t0 = ellipseParam(start, center, major, minor, eps * 8), t1 = ellipseParam(end, center, major, minor, eps * 8);
      const paramDirection = reverseEdge ? -1 : 1;
      let sweep = paramDirection > 0 ? ((t1 - t0) % TAU + TAU) % TAU : -(((t0 - t1) % TAU + TAU) % TAU);
      const full = sv === ev;
      if (full) sweep = paramDirection * TAU;
      else check(Math.abs(sweep) > 1e-10 && !approx(start, end, eps), 'ambiguous closed ellipse edge');
      const begin = reverseCo ? t0 + sweep : t0, delta = reverseCo ? -sweep : sweep;
      metadata.ellipses++;
      if (Math.abs(ratio - 1) <= 1e-10) {
        // SAT minor direction follows its normal, SVG/DXF 2D ccw follows +Z.
        const globalBegin = Math.atan2(major[1], major[0]) + (normal[2] > 0 ? begin : -begin);
        const globalSweep = delta * (normal[2] > 0 ? 1 : -1);
        return { type: 2, center: point(center), radius, startAngle: globalBegin, endAngle: globalBegin + globalSweep, ccw: globalSweep > 0, full, start: point(from), end: point(to) };
      }
      // Normalize ellipse basis to a positive-Z minor axis for the common 2D
      // interface, retaining the actual rotated major axis and parametric trim.
      const orientation = normal[2] > 0 ? 1 : -1;
      return { type: 3, center: point(center), majorAxis: point(major), axisRatio: ratio, startAngle: begin * orientation, endAngle: (begin + delta) * orientation, ccw: delta * orientation > 0, full, start: point(from), end: point(to) };
    }
    const paths = [];
    let commonPlane = null;
    function face(r, shellId) {
      check(r.tokens.length === 8 || r.tokens.length === 9, 'unsupported SAT face layout');
      check(getPtr(r, 3) === shellId, 'wrong SAT face owner'); nullPtr(r, 4, 'subshell REGION is unsupported');
      sense(r.tokens[6]); check(r.tokens[7] === 'single' || r.tokens[7] === 'double', 'invalid SAT face sidedness');
      if (r.tokens[7] === 'double') check(r.tokens[8] === 'in' || r.tokens[8] === 'out', 'invalid SAT face containment');
      const surface = record(getPtr(r, 5), 'plane-surface', 15), t = surface.tokens;
      const plane = { origin: vec(t, 1), normal: vec(t, 4) };
      check(Math.abs(length(plane.normal) - 1) < 1e-6 && Math.abs(plane.normal[0]) < 1e-8 && Math.abs(plane.normal[1]) < 1e-8, 'tilted REGION plane is unsupported');
      if (commonPlane) check(Math.abs(dot(sub(plane.origin, commonPlane.origin), commonPlane.normal)) <= eps * 4, 'REGION faces are not coplanar');
      else commonPlane = plane;
      check(t[10] === 'forward_v' || t[10] === 'reverse_v', 'invalid plane parameter sense');
      check(t.slice(11).every(v => v === 'I'), 'bounded REGION plane is unsupported');
      const u = vec(t, 7); check(length(u) > eps && Math.abs(dot(u, plane.normal)) <= length(u) * 1e-7, 'invalid plane u axis');
      metadata.faces++;
      chain(getPtr(r, 2), 'loop', 1, loop => {
        check(loop.tokens.length === 4 && getPtr(loop, 3) === r.id, 'wrong SAT loop owner');
        let id = getPtr(loop, 2), first = id;
        const edges = [], seen = new Set();
        do {
          check(id !== -1 && !seen.has(id), 'open or corrupt SAT coedge loop'); seen.add(id);
          const co = record(id, 'coedge', 8);
          check(getPtr(co, 6) === loop.id, 'wrong SAT coedge owner');
          nullPtr(co, 3, 'partnered REGION coedge is unsupported'); nullPtr(co, 7, 'pcurve REGION is unsupported');
          const next = record(getPtr(co, 1), 'coedge', 8), prev = record(getPtr(co, 2), 'coedge', 8);
          check(getPtr(next, 2) === co.id && getPtr(prev, 1) === co.id, 'nonreciprocal SAT coedge links');
          edges.push(edgeSegment(co, plane)); id = next.id;
        } while (id !== first);
        check(edges.length > 0, 'empty REGION loop');
        for (let i = 0; i < edges.length; i++) {
          const a = edges[i].end, b = edges[(i + 1) % edges.length].start;
          check(Math.hypot(a.x - b.x, a.y - b.y) <= eps * 8, 'REGION boundary gap');
        }
        paths.push({ edges, closed: true, faceId: r.id, loopId: loop.id }); metadata.loops++;
      });
    }
    const bodies = [...records.values()].filter(r => r.type === 'body');
    check(bodies.length === 1, 'REGION must contain one body');
    const body = record(bodies[0].id, 'body', 4);
    nullPtr(body, 2, 'wire REGION body is unsupported'); nullPtr(body, 3, 'transformed REGION body is unsupported');
    chain(getPtr(body, 1), 'lump', 1, lump => {
      check(lump.tokens.length === 4 && getPtr(lump, 3) === body.id, 'wrong SAT lump owner');
      chain(getPtr(lump, 2), 'shell', 1, shell => {
        check(shell.tokens.length === 6 && getPtr(shell, 5) === lump.id, 'wrong SAT shell owner');
        nullPtr(shell, 2, 'subshell REGION is unsupported'); nullPtr(shell, 4, 'wire REGION shell is unsupported');
        chain(getPtr(shell, 3), 'face', 1, r => face(r, shell.id));
      });
    });
    check(visited.size === records.size, 'unreferenced SAT records are unsupported');
    return { ok: true, paths, metadata };
  }
  function parseRegionTags(tags) {
    try { return parseSat(extractRegionSat(tags)); }
    catch (error) { return { ok: false, reason: error.message || String(error), unsupported: true }; }
  }
  function parseRegionSat(sat) {
    try { return parseSat(sat); }
    catch (error) { return { ok: false, reason: error.message || String(error), unsupported: true }; }
  }
  return { decodeSatLines, extractRegionSat, parseRegionTags, parseRegionSat };
  })();
  var oleReader=(function(){
// Independently written, bounded read-only subset of MS-CFB + MS-OLEDS.
// No OLE activation, file extraction, external URI, native code, or arbitrary BM search.
const OLE_BMP_LIMITS = Object.freeze({ inputBytes:128*1024*1024, streamBytes:64*1024*1024, directoryBytes:4*1024*1024, pixels:16*1024*1024, dimension:16384 });
const CFB_MAGIC = [0xd0,0xcf,0x11,0xe0,0xa1,0xb1,0x1a,0xe1];
const END=0xfffffffe, FREE=0xffffffff, FATSECT=0xfffffffd, DIFSECT=0xfffffffc;
function ensure(ok, message){if(!ok)throw new Error(message);}
function signature(b,offset){return offset+8<=b.length&&CFB_MAGIC.every((v,i)=>b[offset+i]===v);}
function pointVector(a,b){return {x:b.x-a.x,y:b.y-a.y,z:b.z-a.z};}
function envelopeGeometry(payload){
  if(payload.length<128||!signature(payload,128))return null;
  const d=new DataView(payload.buffer,payload.byteOffset,payload.byteLength);
  if((d.getUint16(0,true)&0xff00)!==0x5500||d.getUint32(124,true)!==payload.length-128)return null;
  const corners=[];
  for(let i=0;i<4;i++){const p={x:d.getFloat64(2+i*24,true),y:d.getFloat64(10+i*24,true),z:d.getFloat64(18+i*24,true)};if(!Object.values(p).every(v=>Number.isFinite(v)&&Math.abs(v)<=1e12))return null;corners.push(p);}
  const [ul,ur,lr,ll]=corners,u=pointVector(ul,ur),v=pointVector(ul,ll),scale=Math.max(1,Math.hypot(u.x,u.y,u.z),Math.hypot(v.x,v.y,v.z)),tol=scale*1e-7;
  if(Math.hypot(u.x,u.y)<=scale*1e-10||Math.hypot(v.x,v.y)<=scale*1e-10)return null;
  // The current viewer is 2D. Refuse tilted OLE planes instead of flattening them.
  if(Math.abs(u.z)>tol||Math.abs(v.z)>tol||Math.hypot(lr.x-(ur.x+ll.x-ul.x),lr.y-(ur.y+ll.y-ul.y),lr.z-(ur.z+ll.z-ul.z))>tol)return null;
  if(Math.abs(u.x*v.y-u.y*v.x)<=scale*scale*1e-12)return null;
  return {source:'validated-acad-128-byte-geometry',corners,upperLeft:ul,upperRight:ur,lowerRight:lr,lowerLeft:ll};
}
function dxfGeometry(pairs){
  if(!Array.isArray(pairs))return null;
  const value=code=>{const p=pairs.find(p=>Number(p[0])===code);return p===undefined?NaN:Number(p[1]);};
  const zValue=code=>pairs.some(p=>Number(p[0])===code)?value(code):0;
  const ul={x:value(10),y:value(20),z:zValue(30)},lr={x:value(11),y:value(21),z:zValue(31)};
  if(![ul.x,ul.y,ul.z,lr.x,lr.y,lr.z].every(Number.isFinite)||ul.x===lr.x||ul.y===lr.y||Math.abs(ul.z-lr.z)>1e-7*Math.max(1,Math.abs(ul.x-lr.x),Math.abs(ul.y-lr.y)))return null;
  return {source:'dxf-10-11-axis-aligned',corners:[ul,{x:lr.x,y:ul.y,z:ul.z},lr,{x:ul.x,y:lr.y,z:ul.z}],upperLeft:ul,upperRight:{x:lr.x,y:ul.y,z:ul.z},lowerRight:lr,lowerLeft:{x:ul.x,y:lr.y,z:ul.z}};
}
function readCompound(b){
  ensure(b.length>=512&&signature(b,0),'CFB header missing');
  const d=new DataView(b.buffer,b.byteOffset,b.byteLength),u16=o=>d.getUint16(o,true),u32=o=>d.getUint32(o,true);
  const major=u16(26),sectorShift=u16(30);ensure(u16(28)===0xfffe&&((major===3&&sectorShift===9)||(major===4&&sectorShift===12))&&u16(32)===6,'unsupported CFB geometry');
  ensure(major!==3||u32(40)===0,'invalid v3 directory-sector count');
  const ss=2**sectorShift,sectorCount=b.length/ss-1;ensure(Number.isInteger(sectorCount)&&sectorCount>0,'truncated CFB sectors');
  const valid=id=>Number.isInteger(id)&&id>=0&&id<sectorCount;
  const sector=id=>{ensure(valid(id),'CFB sector outside input');return b.subarray((id+1)*ss,(id+2)*ss);};
  const numFat=u32(44),numDifat=u32(72),fatIds=[],difatIds=[],fatSeen=new Set(),difatSeen=new Set();
  ensure(numFat>0&&numFat<=sectorCount&&numDifat<=sectorCount&&u32(56)===4096,'invalid CFB allocation counts');
  const addFat=id=>{if(id===FREE)return;ensure(valid(id)&&!fatSeen.has(id),'invalid or duplicate CFB FAT sector');fatSeen.add(id);fatIds.push(id);};
  for(let o=76;o<512;o+=4)addFat(u32(o));
  let difatId=u32(68);
  for(let i=0;i<numDifat;i++){ensure(valid(difatId)&&!difatSeen.has(difatId)&&!fatSeen.has(difatId),'invalid or cyclic CFB DIFAT');difatSeen.add(difatId);difatIds.push(difatId);const sd=sector(difatId),v=new DataView(sd.buffer,sd.byteOffset,sd.byteLength);for(let o=0;o<ss-4;o+=4)addFat(v.getUint32(o,true));difatId=v.getUint32(ss-4,true);}
  ensure((numDifat?difatId===END:(difatId===END||difatId===FREE))&&fatIds.length===numFat,'CFB DIFAT length mismatch');
  const fat=new Uint32Array(numFat*(ss/4));for(let i=0;i<fatIds.length;i++){const sd=sector(fatIds[i]),v=new DataView(sd.buffer,sd.byteOffset,sd.byteLength);for(let o=0;o<ss;o+=4)fat[i*ss/4+o/4]=v.getUint32(o,true);}
  ensure(fat.length>=sectorCount,'CFB FAT does not cover input');
  ensure(fatIds.every(id=>fat[id]===FATSECT)&&difatIds.every(id=>fat[id]===DIFSECT),'CFB allocation sector markers mismatch');
  function chainIds(start,maxBytes,expectedBytes){
    const ids=[],seen=new Set();let id=start;
    while(id!==END){ensure(valid(id)&&!seen.has(id)&&!fatSeen.has(id)&&!difatSeen.has(id),'invalid/cyclic CFB stream chain');seen.add(id);ids.push(id);ensure(ids.length*ss<=maxBytes+ss-1,'CFB chain too long');id=fat[id];}
    if(expectedBytes!==undefined)ensure(ids.length===Math.ceil(expectedBytes/ss),'CFB declared stream length mismatch');return ids;
  }
  function regular(start,size){ensure(Number.isSafeInteger(size)&&size>=0&&size<=OLE_BMP_LIMITS.streamBytes,'CFB stream too large');if(size===0){ensure(start===END||start===FREE,'invalid empty CFB stream');return new Uint8Array();}const ids=chainIds(start,size,size),out=new Uint8Array(size);for(let i=0;i<ids.length;i++)out.set(sector(ids[i]).subarray(0,Math.min(ss,size-i*ss)),i*ss);return out;}
  const dirIds=chainIds(u32(48),OLE_BMP_LIMITS.directoryBytes),dir=new Uint8Array(dirIds.length*ss);dirIds.forEach((id,i)=>dir.set(sector(id),i*ss));
  ensure(dir.length>=128,'missing CFB root directory');
  const dv=new DataView(dir.buffer),entries=[];
  for(let o=0;o<dir.length;o+=128){const nameBytes=dv.getUint16(o+64,true),type=dir[o+66];if(type===0){entries.push(null);continue;}ensure([1,2,5].includes(type)&&nameBytes>=2&&nameBytes<=64&&nameBytes%2===0&&dv.getUint16(o+nameBytes-2,true)===0,'invalid CFB directory entry');let name='';for(let n=0;n<nameBytes-2;n+=2)name+=String.fromCharCode(dv.getUint16(o+n,true));const low=dv.getUint32(o+120,true),high=dv.getUint32(o+124,true);ensure(major!==3||high===0,'v3 stream has high size');const size=high*4294967296+low;ensure(Number.isSafeInteger(size),'CFB stream length exceeds integer bounds');entries.push({name,type,left:dv.getUint32(o+68,true),right:dv.getUint32(o+72,true),child:dv.getUint32(o+76,true),start:dv.getUint32(o+116,true),size});}
  const root=entries[0];ensure(root?.type===5,'invalid CFB root');
  const direct=[],stack=root.child===FREE?[]:[root.child],treeSeen=new Set();
  while(stack.length){const id=stack.pop();ensure(id<entries.length&&!treeSeen.has(id)&&entries[id]&&entries[id].type!==5,'invalid CFB root directory tree');treeSeen.add(id);const e=entries[id];direct.push(e);if(e.left!==FREE)stack.push(e.left);if(e.right!==FREE)stack.push(e.right);}
  let miniFat=null,miniStream=null;
  function stream(e){
    if(e.size>=4096)return regular(e.start,e.size);
    ensure(e.size<=OLE_BMP_LIMITS.streamBytes,'mini stream too large');
    if(miniFat===null){const n=u32(64);ensure(n<=sectorCount,'CFB mini FAT too large');const data=regular(u32(60),n*ss);miniFat=new DataView(data.buffer,data.byteOffset,data.byteLength);miniStream=regular(root.start,root.size);}
    if(e.size===0)return new Uint8Array();const out=new Uint8Array(e.size),seen=new Set();let id=e.start;
    for(let o=0;o<e.size;o+=64){ensure(id*4+4<=miniFat.byteLength&&id*64+64<=miniStream.length&&!seen.has(id),'invalid/cyclic mini stream chain');seen.add(id);out.set(miniStream.subarray(id*64,id*64+Math.min(64,e.size-o)),o);id=miniFat.getUint32(id*4,true);}
    ensure(id===END,'mini stream length mismatch');return out;
  }
  return {major,sectorSize:ss,entries:direct.map(({name,type,size})=>({name,type,size})),named(name){const found=direct.filter(e=>e.type===2&&e.name===name);ensure(found.length<=1,'duplicate root stream name');return found.length?stream(found[0]):null;}};
}
function validateBmp(b){
  ensure(b.length>=54&&b[0]===0x42&&b[1]===0x4d,'native payload is not BMP');const d=new DataView(b.buffer,b.byteOffset,b.byteLength),size=d.getUint32(2,true),offset=d.getUint32(10,true),dib=d.getUint32(14,true);
  ensure(d.getUint16(6,true)===0&&d.getUint16(8,true)===0&&size<=b.length&&size<=OLE_BMP_LIMITS.streamBytes&&[40,108,124].includes(dib)&&14+dib<=size,'invalid BMP file/header lengths');
  const width=d.getInt32(18,true),signedHeight=d.getInt32(22,true),height=Math.abs(signedHeight),planes=d.getUint16(26,true),bits=d.getUint16(28,true),compression=d.getUint32(30,true),sizeImage=d.getUint32(34,true),colors=d.getUint32(46,true);
  ensure(width>0&&height>0&&width<=OLE_BMP_LIMITS.dimension&&height<=OLE_BMP_LIMITS.dimension&&width*height<=OLE_BMP_LIMITS.pixels&&planes===1,'invalid/excessive BMP dimensions');
  ensure([1,4,8,16,24,32].includes(bits)&&(compression===0||(compression===3&&[16,32].includes(bits))),'unsupported BMP compression/depth');
  const palette=bits<=8?(colors||2**bits):colors;ensure(palette<=256||bits>8,'invalid BMP palette');
  const masks=(compression===3&&dib===40)?12:0,minOffset=14+dib+masks+palette*4,stride=Math.ceil(width*bits/32)*4,expected=stride*height;
  ensure(offset>=minOffset&&offset+expected<=size&&(sizeImage===0||sizeImage===expected),'invalid/truncated BMP pixels');
  return {bytes:b.slice(0,size),width,height,signedHeight,topDown:signedHeight<0,bitsPerPixel:bits,compression,stride,pixelOffset:offset,pixelBytes:expected};
}
function extractOleBitmap(payload,pairs){
  try{
    ensure(payload instanceof Uint8Array&&payload.length<=OLE_BMP_LIMITS.inputBytes,'invalid/excessive OLE input');
    let cfbOffset=0,geometry=null;
    if(signature(payload,128)){geometry=envelopeGeometry(payload);ensure(geometry,'unsupported/invalid AutoCAD OLE geometry envelope');cfbOffset=128;}
    else {ensure(signature(payload,0),'unsupported OLE envelope');geometry=dxfGeometry(pairs);}
    ensure(geometry,'missing trustworthy OLE frame geometry');
    const compound=readCompound(payload.subarray(cfbOffset));
    let native=compound.named('\u0001Ole10Native'),image,streamName;
    if(native){ensure(native.length>=4,'short OLE native stream');const size=new DataView(native.buffer,native.byteOffset,native.byteLength).getUint32(0,true);ensure(size===native.length-4,'OLE native size mismatch');image=validateBmp(native.subarray(4));streamName='\u0001Ole10Native';}
    else {native=compound.named('CONTENTS');ensure(native,'no supported embedded bitmap stream');image=validateBmp(native);streamName='CONTENTS';}
    const u=pointVector(geometry.upperLeft,geometry.upperRight),v=pointVector(geometry.upperLeft,geometry.lowerLeft);
    return {ok:true,mime:'image/bmp',bmp:image.bytes,width:image.width,height:image.height,bitsPerPixel:image.bitsPerPixel,topDown:image.topDown,stride:image.stride,pixelOffset:image.pixelOffset,pixelBytes:image.pixelBytes,geometry,pixelToWcs:[u.x/image.width,u.y/image.width,v.x/image.height,v.y/image.height,geometry.upperLeft.x,geometry.upperLeft.y],cfb:{offset:cfbOffset,major:compound.major,sectorSize:compound.sectorSize,streamName,streamBytes:native.length,entries:compound.entries}};
  }catch(error){return {ok:false,reason:String(error?.message||error)};}
}
return {extractOleBitmap:extractOleBitmap,limits:OLE_BMP_LIMITS};

  })();
  function readEntityGroups(scanner) { var groups=[],g=scanner.next();while(!scanner.isEOF()&&g.code!==0){groups.push(g);g=scanner.next();}return groups; }
  function groupValue(groups,code,fallback) { var g=groups.find(function(v){return v.code===code;});return g?g.value:fallback; }
  function commonGroups(parser,groups,type) {
    // Reuse the mature parser's ACI/common-property decoding, not a second palette.
    var keep=new Set([5,6,8,48,60,62,67,210,220,230,330,420]),items=groups.filter(function(g){return keep.has(g.code);}).concat({code:0,value:'ENDSEC'}),i=0;
    var scanner={next:function(){return items[i++];},isEOF:function(){return i>=items.length;},rewind:function(count){i-=count||1;}};
    return parser._entityHandlers.ATTDEF.parseEntity(scanner,{value:type});
  }
  function hexPayload(groups) {
    var chunks=groups.filter(function(g){return g.code===310;}).map(function(g){return String(g.value);}),length=0;
    chunks.forEach(function(s){if(!/^(?:[0-9a-f]{2})*$/i.test(s))throw Error('invalid binary group');length+=s.length/2;});
    if(!length||length>MAX_INPUT)throw Error('binary payload limit');
    var bytes=new Uint8Array(length),offset=0;
    function nibble(c){return c<=57?c-48:(c|32)-87;}
    chunks.forEach(function(s){for(var i=0;i<s.length;i+=2)bytes[offset++]=(nibble(s.charCodeAt(i))<<4)|nibble(s.charCodeAt(i+1));});
    return bytes;
  }
  function base64(bytes) {
    var parts=[];for(var i=0;i<bytes.length;i+=32768)parts.push(String.fromCharCode.apply(null,bytes.subarray(i,Math.min(bytes.length,i+32768))));
    return root.btoa(parts.join(''));
  }
  function hatchHandler(parser) {
    function Hatch(){this.ForEntityName='HATCH';}
    Hatch.prototype.parseEntity=function(scanner){
      var groups=readEntityGroups(scanner),first=groups.findIndex(function(g){return g.code===91;}),e=commonGroups(parser,first<0?groups:groups.slice(0,first),'HATCH');
      e.solid=Number(groupValue(groups,70,0))===1;e.gradient=Number(groupValue(groups,450,0))!==0;e.hatchStyle=Number(groupValue(groups,75,0));e.pattern=String(groupValue(groups,2,''));e.paths=[];
      var i=first+1,count=first<0?0:Number(groups[first].value);
      function take(code){var g=groups[i++];if(!g||g.code!==code||!Number.isFinite(Number(g.value)))throw Error('boundary group '+code);return Number(g.value);}
      function at(code){return i<groups.length&&groups[i].code===code;}
      function xy(code){return {x:take(code),y:take(code+10)};}
      function bounded(value){if(!Number.isInteger(value)||value<0||value>MAX_PRIMITIVES)throw Error('boundary count');return value;}
      try{
        bounded(count);if(!count)throw Error('empty boundary');
        for(var p=0;p<count;p++){
          var flags=take(92),path={flags:flags,edges:[]};
          if(flags&2){take(72);path.closed=take(73)!==0;var vertices=bounded(take(93));path.vertices=[];for(var v=0;v<vertices;v++){var vertex=xy(10);if(at(42))vertex.bulge=take(42);path.vertices.push(vertex);}}
          else {var edges=bounded(take(93));for(var j=0;j<edges;j++){
            var type=take(72),edge={type:type};
            if(type===1){edge.start=xy(10);edge.end=xy(11);}
            else if(type===2){edge.center=xy(10);edge.radius=take(40);edge.startAngle=take(50)*Math.PI/180;edge.endAngle=take(51)*Math.PI/180;edge.ccw=take(73)!==0;if(edge.radius<=0)throw Error('arc radius');}
            else if(type===3){edge.center=xy(10);edge.majorAxis=xy(11);edge.axisRatio=take(40);edge.startAngle=take(50)*Math.PI/180;edge.endAngle=take(51)*Math.PI/180;edge.ccw=take(73)!==0;if(edge.axisRatio<=0||!Math.hypot(edge.majorAxis.x,edge.majorAxis.y))throw Error('ellipse radius');}
            else if(type===4){
              var rational=take(73),periodic=take(74),degree=take(94),nk=bounded(take(95)),nc=bounded(take(96)),knots=[],control=[];
              for(var ki=0;ki<nk;ki++)knots.push(take(40));
              for(var ci=0;ci<nc;ci++){control.push(xy(10));if(rational)take(42);}
              if(degree!==1||periodic||rational||nc!==2||nk!==4||knots[0]!==knots[1]||knots[2]!==knots[3]||knots[1]>=knots[2])throw Error('unsupported spline boundary');
              edge.type=1;edge.start=control[0];edge.end=control[1];
            }
            else throw Error('edge '+type);
            path.edges.push(edge);
          }}
          if(at(97)){var refs=bounded(take(97));for(var ref=0;ref<refs;ref++){if(!at(330))throw Error('boundary reference');i++;}}
          e.paths.push(path);
        }
        if(!e.solid){
          var patternIndex=groups.findIndex(function(g,index){return index>=i&&g.code===78;});
          if(patternIndex<0)throw Error('pattern lines missing');i=patternIndex+1;
          var lines=bounded(Number(groups[patternIndex].value));if(!lines||lines>32)throw Error('pattern line count');e.patternLines=[];
          for(var li=0;li<lines;li++){
            var line={angle:take(53)*Math.PI/180,base:{x:take(43),y:take(44)},offset:{x:take(45),y:take(46)},dashes:[]};
            var nd=bounded(take(79));if(nd>64)throw Error('dash count');for(var di=0;di<nd;di++)line.dashes.push(take(49));e.patternLines.push(line);
          }
        }
      }catch(error){e.hatchError=String(error.message);e.paths=[];}
      return e;
    };return Hatch;
  }
  function loadParser() {
    if (!root.DxfParser) { if (typeof root.importScripts !== 'function') throw fail('CAD 图纸须在离线工作线程中打开','DRAWING_WORKER_REQUIRED'); root.importScripts(new URL('vendor/dxf-parser.min.js',moduleBase).href); }
    var parser=new root.DxfParser();parser._entityHandlers.ATTRIB=parser._entityHandlers.ATTDEF;parser.registerEntityHandler(hatchHandler(parser));
    function Region(){this.ForEntityName='REGION';}
    Region.prototype.parseEntity=function(scanner){var groups=readEntityGroups(scanner),e=commonGroups(parser,groups,'REGION');e.regionTags=groups.filter(function(g){return g.code===1||g.code===3||g.code===70||g.code===310;});return e;};
    parser.registerEntityHandler(Region);
    function Ole(){this.ForEntityName='OLE2FRAME';}
    Ole.prototype.parseEntity=function(scanner){var groups=readEntityGroups(scanner),e=commonGroups(parser,groups,'OLE2FRAME');e.olePairs=groups.filter(function(g){return [10,20,30,11,21,31].indexOf(g.code)>=0;}).map(function(g){return [g.code,g.value];});try{e.olePayload=hexPayload(groups);var declared=Number(groupValue(groups,90,e.olePayload.length));if(declared!==e.olePayload.length)throw Error('binary size mismatch');}catch(error){e.oleError=String(error.message);}return e;};
    parser.registerEntityHandler(Ole);
    function Leader(){this.ForEntityName='LEADER';}
    Leader.prototype.parseEntity=function(scanner){
      var groups=readEntityGroups(scanner),e=commonGroups(parser,groups,'LEADER');
      e.leaderStyle=String(groupValue(groups,3,'STANDARD'));e.leaderArrow=Number(groupValue(groups,71,1))!==0;e.leaderSpline=Number(groupValue(groups,72,0))!==0;
      e.leaderPoints=[];var current=null;groups.forEach(function(g){if(g.code===10){current={x:Number(g.value)};e.leaderPoints.push(current);}else if(g.code===20&&current)current.y=Number(g.value);});return e;
    };parser.registerEntityHandler(Leader);return parser;
  }
  async function initDwg() {
    if (!wasmReady) wasmReady = (async function () {
      if (!root.PowerTestDwg) { if (typeof root.importScripts !== 'function') throw fail('DWG 转换须在离线工作线程中运行','DRAWING_WORKER_REQUIRED'); root.importScripts(new URL('vendor/dwgdxf.js',moduleBase).href); }
      var response=await root.fetch(new URL('vendor/dwgdxf_bg.wasm',moduleBase).href,{credentials:'same-origin'});
      if (!response.ok) throw fail('离线 DWG 转换模块加载失败','DRAWING_WASM_LOAD');
      await root.PowerTestDwg.default({module_or_path:await response.arrayBuffer()}); return root.PowerTestDwg;
    })().catch(function(e) { wasmReady=null; throw e; });
    return wasmReady;
  }
  function decodeDxf(bytes,converterUtf8) {
    var utf8Bom=bytes[0]===0xef&&bytes[1]===0xbb&&bytes[2]===0xbf;if(utf8Bom)bytes=bytes.subarray(3);
    var start = new TextDecoder('windows-1252').decode(bytes.subarray(0,8192));
    if (start.indexOf('AutoCAD Binary DXF') === 0) throw fail('暂不支持二进制 DXF，请另存为 ASCII DXF','DRAWING_BINARY_DXF');
    if (!/(?:^|\r?\n)\s*0\s*\r?\n\s*SECTION\s*(?:\r?\n)/.test(start)) throw fail('文件不是有效的 ASCII DXF','DRAWING_DXF_SIGNATURE');
    var version=(start.match(/\$ACADVER\s*\r?\n\s*1\s*\r?\n\s*(AC\d+)/)||[])[1]||'';
    var cp=(start.match(/\$DWGCODEPAGE\s*\r?\n\s*3\s*\r?\n\s*([^\r\n]+)/)||[])[1]||'';
    var encoding=converterUtf8||utf8Bom||Number(version.slice(2))>=1021?'utf-8': /936|GBK|GB2312/i.test(cp)?'gbk':/950|BIG5/i.test(cp)?'big5':/932/i.test(cp)?'shift_jis':/1251/i.test(cp)?'windows-1251':/1250/i.test(cp)?'windows-1250':'windows-1252';
    return {text:new TextDecoder(encoding).decode(bytes),version:version,encoding:encoding};
  }
  function unsupportedDxfEntities(text,parser) {
    // dxf-parser intentionally skips entity families without a handler. Keep
    // those omissions visible, including skipped entities inside block records.
    var expression=/^[ \t]*0[ \t]*\r?\n[ \t]*([A-Z][A-Z0-9_]*)[ \t]*(?=\r?\n|$)/gm,match=expression.exec(text),section='',result={},nonDrawing={};
    while(match) {
      var start=expression.lastIndex,next=expression.exec(text),raw=text.slice(start,next?next.index:text.length),type=match[1];match=next;
      if(type==='SECTION'){var name=raw.match(/^\r?\n[ \t]*2[ \t]*\r?\n([^\r\n]+)/);section=name?name[1].trim():'';continue;}if(type==='ENDSEC'){section='';continue;}
      if(section!=='ENTITIES'&&section!=='BLOCKS')continue;
      if(type==='BLOCK'||type==='ENDBLK'||type==='SEQEND'||type==='VERTEX')continue;
      // Group 68 <= 0 is an explicitly off/not-active VIEWPORT, not missing
      // model geometry. A visible or unclassified viewport still stays reported.
      if(type==='VIEWPORT'){var status=raw.match(/(?:^|\n)[ \t]*68[ \t]*\r?\n[ \t]*(-?\d+)/);if(status&&Number(status[1])<=0){nonDrawing.inactiveViewports=(nonDrawing.inactiveViewports||0)+1;continue;}}
      if(!parser._entityHandlers[type])result[type]=(result[type]||0)+1;
    }return {unsupported:result,nonDrawing:nonDrawing};
  }
  function restoreDxfProperties(text,doc,parser) {
    // The mature parser omits TrueColor's presence bit and rational SPLINE
    // group-41 weights. Recover those standard groups by immutable DXF handle,
    // without changing or maintaining a private fork of its token parser.
    var expression=/^[ \t]*0[ \t]*\r?\n[ \t]*([A-Z][A-Z0-9_]*)[ \t]*(?=\r?\n|$)/gm,match,previous=null,records=new Map(),unmatchedRationalSplines=0;
    function record(item,end){if(!item||!parser._entityHandlers[item.type])return;var raw=text.slice(item.start,end),handle=(raw.match(/(?:^|\n)[ \t]*5[ \t]*\r?\n[ \t]*([^\r\n]+)/)||[])[1];if(!handle){if(item.type==='SPLINE'&&/(?:^|\n)[ \t]*41[ \t]*\r?\n/.test(raw))unmatchedRationalSplines++;return;}var value={},trueColor=(raw.match(/(?:^|\n)[ \t]*420[ \t]*\r?\n[ \t]*([^\r\n]+)/)||[])[1];if(trueColor!=null&&Number.isFinite(Number(trueColor)))value.trueColor=Number(trueColor);if(item.type==='SPLINE'){var weights=Array.from(raw.matchAll(/(?:^|\n)[ \t]*41[ \t]*\r?\n[ \t]*([^\r\n]+)/g)).map(function(v){return Number(v[1]);});if(weights.length&&weights.every(Number.isFinite))value.weights=weights;}if(item.type==='REGION'){var lines=raw.replace(/^\r?\n/,'').split(/\r?\n/),tags=[];for(var ri=0;ri+1<lines.length;ri+=2){var code=Number(lines[ri].trim());if(code===1||code===3||code===70||code===310)tags.push({code:code,value:lines[ri+1]});}value.regionTags=tags;}if(Object.keys(value).length)records.set(item.type+'\u0000'+handle.trim().toUpperCase(),value);}
    while((match=expression.exec(text))!==null){record(previous,match.index);previous={type:match[1],start:expression.lastIndex};}record(previous,text.length);
    function apply(entities){(entities||[]).forEach(function(e){var value=records.get(e.type+'\u0000'+String(e.handle).toUpperCase());if(value)Object.assign(e,value);});}apply(doc.entities);Object.keys(doc.blocks||{}).forEach(function(k){apply(doc.blocks[k].entities);});return {rationalSplinesWithoutHandles:unmatchedRationalSplines};
  }
  // The DXF parser drops group 210/220/230 on several entity types. Recover
  // the planar negative-Z OCS normal by source handle, including block members.
  // A negative-Z OCS mirrors X; omitting it moves geometry to the wrong side.
  function restorePlanarExtrusions(text,doc) {
    var expression=/^[ \t]*0[ \t]*\r?\n[ \t]*([A-Z][A-Z0-9_]*)[ \t]*(?=\r?\n|$)/gm,match,previous=null,negative=new Set(),negativeEllipses=new Set();
    function record(item,end){
      if(!item)return;
      var raw=text.slice(item.start,end),handle=(raw.match(/(?:^|\n)[ \t]*5[ \t]*\r?\n[ \t]*([^\r\n]+)/)||[])[1];
      function tag(code){var m=raw.match(new RegExp('(?:^|\\n)[ \\t]*'+code+'[ \\t]*\\r?\\n[ \\t]*([^\\r\\n]+)'));return m?Number(m[1]):null;}
      // ELLIPSE, LINE, SPLINE, POINT and 3DFACE use WCS coordinates; their
      // negative normal must not mirror their position as though it were OCS.
      if(handle && /^(CIRCLE|ARC|LWPOLYLINE|TEXT|ATTDEF|ATTRIB|INSERT|SOLID)$/.test(item.type) && tag(210)===0 && tag(220)===0 && tag(230)===-1)negative.add(item.type+'\u0000'+handle.trim().toUpperCase());
      if(handle && item.type==='ELLIPSE' && tag(210)===0 && tag(220)===0 && tag(230)===-1)negativeEllipses.add(handle.trim().toUpperCase());
    }
    while((match=expression.exec(text))!==null){record(previous,match.index);previous={type:match[1],start:expression.lastIndex};}record(previous,text.length);
    function apply(entities){(entities||[]).forEach(function(e){if(negative.has(e.type+'\u0000'+String(e.handle).toUpperCase()))e.extrusionDirectionZ=-1;if(e.type==='ELLIPSE'&&negativeEllipses.has(String(e.handle).toUpperCase()))e.ellipseNormalZ=-1;});}
    apply(doc.entities);Object.keys(doc.blocks||{}).forEach(function(k){apply(doc.blocks[k].entities);});
  }
  function restoreLeaderDimStyles(text,doc) {
    var styles=Object.create(null),blocks=Object.create(null),lines=text.split(/\r?\n/),type='',record=null;
    function flush(){if(!record)return;if(type==='DIMSTYLE'&&record.name)styles[record.name.toUpperCase()]=record;
      else if(type==='BLOCK_RECORD'&&record.handle&&record.name)blocks[record.handle.toUpperCase()]=record.name.toUpperCase();record=null;}
    for(var i=0;i+1<lines.length;i+=2){var c=Number(lines[i].trim()),v=lines[i+1].trim();
      if(c===0){flush();type=v;if(type==='DIMSTYLE'||type==='BLOCK_RECORD')record={};continue;}
      if(!record)continue;if(c===2)record.name=v;else if(c===5||c===105)record.handle=v;
      else if(type==='DIMSTYLE'&&c===40)record.scale=Number(v);else if(type==='DIMSTYLE'&&c===41)record.arrowSize=Number(v);
      else if(type==='DIMSTYLE'&&c===341)record.leaderBlock=v;else if(type==='DIMSTYLE'&&c===342)record.arrowBlock=v;
    }flush();Object.keys(styles).forEach(function(k){var style=styles[k],handle=style.leaderBlock||style.arrowBlock;
      style.arrowName=handle&&handle!=='0'?(blocks[handle.toUpperCase()]||null):'_CLOSEDFILLED';});doc.leaderDimStyles=styles;
  }
  function restoreTextFonts(text,doc) {
    var styles=Object.create(null),entities=new Map(),anonymous=new Map(),expression=/^[ \t]*0[ \t]*\r?\n[ \t]*([A-Z][A-Z0-9_]*)[ \t]*(?=\r?\n|$)/gm,match,previous=null;
    function record(item,end){if(!item||item.type!=='STYLE'&&!/^(TEXT|MTEXT|ATTDEF|ATTRIB)$/.test(item.type))return;var lines=text.slice(item.start,end).replace(/^\r?\n/,'').split(/\r?\n/),tags=[];for(var i=0;i+1<lines.length;i+=2)tags.push({code:Number(lines[i].trim()),value:lines[i+1]});
      function tag(code){var pair=tags.find(function(t){return t.code===code;});return pair?pair.value:'';}
      if(item.type==='STYLE'){var name=decodeCif(tag(2).trim());if(name)styles[name.toUpperCase()]={name:name,fontFile:decodeCif(tag(3).trim()),bigFontFile:decodeCif(tag(4).trim()),height:Number(tag(40))||0,widthFactor:Number(tag(41))||1,obliqueAngle:Number(tag(50))||0,flags:Number(tag(70))||0,generationFlags:Number(tag(71))||0};return;}
      var handle=tag(5).trim().toUpperCase(),style=decodeCif(tag(7).trim())||'STANDARD';if(handle)entities.set(item.type+'\u0000'+handle,style);
      else{var value=tags.filter(function(t){return t.code===1||item.type==='MTEXT'&&t.code===3;}).map(function(t){return t.value;}).join(''),key=item.type+'\u0000'+value;if(anonymous.has(key))anonymous.set(key,null);else anonymous.set(key,style);}
    }
    while((match=expression.exec(text))!==null){record(previous,match.index);previous={type:match[1],start:expression.lastIndex};}record(previous,text.length);
    function apply(list){(list||[]).forEach(function(e){if(!/^(TEXT|MTEXT|ATTDEF|ATTRIB)$/.test(e.type))return;var style=entities.get(e.type+'\u0000'+String(e.handle).toUpperCase())||anonymous.get(e.type+'\u0000'+String(e.text||''));e.textStyle=style||e.textStyle||'STANDARD';});}
    apply(doc.entities);Object.keys(doc.blocks||{}).forEach(function(k){apply(doc.blocks[k].entities);});doc.textStyles=styles;
  }
  function requestedFontName(name){return decodeCif(name).split(/[\\/]/).pop().trim();}
  function isShx(name){return /\.shx$/i.test(name)||/^(txt|simplex|complex|romans|romand|romanc|isocp|isocpeur|gdt)$/i.test(name);}
  function localFontFamily(name,value,bigfont){
    if(/[\u3400-\u9fff]/.test(value)||/simsun|nsimsun|simhei|simkai|simfang|宋|黑体|楷|仿宋|gbcbig|hztxt|chinese/i.test(name+' '+bigfont))return 'PowerTest CAD CJK, PowerTest CAD Symbols, sans-serif';
    if(isShx(name))return 'PowerTest CAD Symbols, monospace';if(/times|serif|georgia/i.test(name))return 'PowerTest CAD Symbols, serif';return 'PowerTest CAD Symbols, sans-serif';
  }
  function ellipsePoints(c,u,v,start,sweep,m) {
    var angles=[start,start+sweep], critical=[Math.atan2(m[0]*v.x+m[2]*v.y,m[0]*u.x+m[2]*u.y),Math.atan2(m[1]*v.x+m[3]*v.y,m[1]*u.x+m[3]*u.y)];
    critical.forEach(function(a) { [a,a+Math.PI].forEach(function(t) { var d=((t-start)%TAU+TAU)%TAU; if (sweep>=0 ? d<=sweep+1e-10 : ((start-t)%TAU+TAU)%TAU<=-sweep+1e-10) angles.push(t); }); });
    return angles.map(function(a) { return transform({x:c.x+u.x*Math.cos(a)+v.x*Math.sin(a),y:c.y+u.y*Math.cos(a)+v.y*Math.sin(a)},m); });
  }
  function buildGeometry(doc, signal) {
    var groups=new Map(), all=null, emitted=0, unsupported={}, components=[], images=[],oleCache=[],insertOwners=new Map(),layerTable=doc.tables&&doc.tables.layer&&doc.tables.layer.layers||{},fontFamilies=new Set(),requestedFonts=new Set(),shxSubstitutions=new Set();
    function rememberInserts(entities){(entities||[]).forEach(function(e){if(e.type==='INSERT'&&e.handle!=null){var key=String(e.handle).toUpperCase();insertOwners.set(key,insertOwners.has(key)?null:e);}});}
    rememberInserts(doc.entities);Object.keys(doc.blocks||{}).forEach(function(k){rememberInserts(doc.blocks[k].entities);});
    var layerMeta=new Map(); Object.keys(layerTable).forEach(function(k) { var l=layerTable[k]; layerMeta.set(k,{id:k,name:k,color:color(l.color==null||l.color===0?0xffffff:l.color),visible:l.visible!==false&&!l.frozen,count:0}); });
    function emit(e,layer,m,body,bounds,inheritedColor,ancestors) {
      if (!body || !bounds) return null;
      if (++emitted>MAX_PRIMITIVES) throw fail('图纸图元过多，超过离线显示上限','DRAWING_ENTITY_LIMIT');
      if ((emitted&2047)===0) cancelled(signal);
      if (!layerMeta.has(layer)) layerMeta.set(layer,{id:layer,name:layer,color:'#ffffff',visible:true,count:0});
      layerMeta.get(layer).count++;
      var c = e.trueColor!=null?e.trueColor:e.colorIndex===0?inheritedColor:e.color!=null?e.color:null;
      if (c==null) c=layerTable[layer]&&layerTable[layer].color;
      if (c==null) c=0xffffff;
      // CAD uses background-adaptive white/black for ACI 7. Exact black is
      // also displayed as white on the black canvas to keep geometry visible.
      if (c===0 || (e.trueColor==null && e.colorIndex===7)) c=0xffffff;
      var key=layer+'\u0000'+c+'\u0000'+ancestors.join('\u0000'), group=groups.get(key); if (!group) { group={layer:layer,ancestors:Array.from(new Set(ancestors)),color:color(c),items:[]}; groups.set(key,group); }
      var tx=m.every(function(v,i) { return v===IDENTITY[i]; })?'':' transform="matrix('+m.map(n).join(' ')+')"';
      // A block INSERT transform scales its coordinates, not the CAD display
      // lineweight. Compensate uniform block scaling; sqrt(det) keeps a stable
      // representative width for non-uniform scales.
      var scale=Math.sqrt(Math.abs(m[0]*m[3]-m[1]*m[2]));
      group.items.push({tx:tx,body:body,scale:Number.isFinite(scale)&&scale>0?scale:1}); all=merge(all,bounds); return bounds;
    }
    function arcBody(c,r,start,sweep,m) {
      var end=start+sweep,p={x:c.x+r*Math.cos(start),y:c.y+r*Math.sin(start)},q={x:c.x+r*Math.cos(end),y:c.y+r*Math.sin(end)};
      if (Math.abs(sweep)>=TAU-1e-8) return {body:'<circle cx="'+n(c.x)+'" cy="'+n(c.y)+'" r="'+n(r)+'"/>',bounds:box(ellipsePoints(c,{x:r,y:0},{x:0,y:r},0,TAU,m))};
      return {body:'<path d="M'+n(p.x)+' '+n(p.y)+' A'+n(r)+' '+n(r)+' 0 '+(Math.abs(sweep)>Math.PI?1:0)+' '+(sweep>0?1:0)+' '+n(q.x)+' '+n(q.y)+'"/>',bounds:box(ellipsePoints(c,{x:r,y:0},{x:0,y:r},start,sweep,m))};
    }
    function polyline(e,m) {
      var vertices=(e.vertices||[]).filter(point); if (!vertices.length) return null;
      var p=vertices[0], d='M'+n(p.x)+' '+n(p.y), bounds=box([transform(p,m)]), total=vertices.length+(e.shape?1:0);
      for (var i=1;i<total;i++) {
        var a=vertices[(i-1)%vertices.length],b=vertices[i%vertices.length],bulge=Number(a.bulge)||0;
        if (!bulge || (a.x===b.x&&a.y===b.y)) {d+=' L'+n(b.x)+' '+n(b.y);bounds=merge(bounds,box([transform(b,m)]));continue;}
        var dx=b.x-a.x,dy=b.y-a.y,chord=Math.hypot(dx,dy),sweep=4*Math.atan(bulge),radius=chord*(1+bulge*bulge)/(4*Math.abs(bulge));
        var k=(1-bulge*bulge)/(4*bulge),center={x:(a.x+b.x)/2-dy*k,y:(a.y+b.y)/2+dx*k},start=Math.atan2(a.y-center.y,a.x-center.x);
        d+=' A'+n(radius)+' '+n(radius)+' 0 '+(Math.abs(sweep)>Math.PI?1:0)+' '+(bulge>0?1:0)+' '+n(b.x)+' '+n(b.y);
        bounds=merge(bounds,box(ellipsePoints(center,{x:radius,y:0},{x:0,y:radius},start,sweep,m)));
      }
      return {body:'<path d="'+d+(e.shape?' Z':'')+'"/>',bounds:bounds};
    }
    function boundaryPaths(paths,m,filled) {
      var result={body:'',bounds:null},parts=[];
      paths.forEach(function(path){
        if(path.vertices){
          if(!path.closed)throw Error('open polyline');
          var poly=polyline({vertices:path.vertices,shape:true},m);if(!poly)throw Error('empty polyline');
          parts.push(poly.body.match(/ d="([^"]*)"/)[1]);result.bounds=merge(result.bounds,poly.bounds);return;
        }
        var d='',first=null,last=null,localBounds=null;
        path.edges.forEach(function(edge){
          var start,end,commands,bounds;
          if(edge.type===1){start=edge.start;end=edge.end;commands='L'+n(end.x)+' '+n(end.y);bounds=box([transform(start,m),transform(end,m)]);}
          else if(edge.type===2||edge.type===3){
            var sweep=edge.ccw?((edge.endAngle-edge.startAngle)%TAU+TAU)%TAU:-((edge.startAngle-edge.endAngle)%TAU+TAU)%TAU;
            if(Math.abs(edge.endAngle-edge.startAngle)>=TAU-1e-8)sweep=edge.ccw?TAU:-TAU;
            var u=edge.type===2?{x:edge.radius,y:0}:edge.majorAxis,v=edge.type===2?{x:0,y:edge.radius}:{x:-u.y*edge.axisRatio,y:u.x*edge.axisRatio},rx=Math.hypot(u.x,u.y),ry=Math.hypot(v.x,v.y),rotation=Math.atan2(u.y,u.x)*180/Math.PI;
            start={x:edge.center.x+u.x*Math.cos(edge.startAngle)+v.x*Math.sin(edge.startAngle),y:edge.center.y+u.y*Math.cos(edge.startAngle)+v.y*Math.sin(edge.startAngle)};
            end={x:edge.center.x+u.x*Math.cos(edge.startAngle+sweep)+v.x*Math.sin(edge.startAngle+sweep),y:edge.center.y+u.y*Math.cos(edge.startAngle+sweep)+v.y*Math.sin(edge.startAngle+sweep)};
            if(Math.abs(sweep)>=TAU-1e-8){var opposite={x:2*edge.center.x-start.x,y:2*edge.center.y-start.y};commands='A'+n(rx)+' '+n(ry)+' '+n(rotation)+' 0 '+(sweep>0?1:0)+' '+n(opposite.x)+' '+n(opposite.y)+' A'+n(rx)+' '+n(ry)+' '+n(rotation)+' 0 '+(sweep>0?1:0)+' '+n(end.x)+' '+n(end.y);}
            else commands='A'+n(rx)+' '+n(ry)+' '+n(rotation)+' '+(Math.abs(sweep)>Math.PI?1:0)+' '+(sweep>0?1:0)+' '+n(end.x)+' '+n(end.y);
            bounds=box(ellipsePoints(edge.center,u,v,edge.startAngle,sweep,m));
          }else throw Error('unsupported boundary edge');
          var tolerance=1e-7*Math.max(1,Math.abs(start.x),Math.abs(start.y),Math.abs(end.x),Math.abs(end.y));
          if(last&&Math.hypot(last.x-start.x,last.y-start.y)>tolerance)throw Error('disconnected boundary');
          if(!first){first=start;d='M'+n(start.x)+' '+n(start.y);}
          d+=' '+commands;last=end;localBounds=merge(localBounds,bounds);
        });
        if(!first||!last||Math.hypot(first.x-last.x,first.y-last.y)>1e-7*Math.max(1,Math.abs(first.x),Math.abs(first.y)))throw Error('unclosed boundary');
        parts.push(d+' Z');result.bounds=merge(result.bounds,localBounds);
      });
      if(!parts.length||!result.bounds)throw Error('empty boundary');
      result.body='<path d="'+parts.join(' ')+'"'+(filled?' fill="currentColor" fill-rule="evenodd" stroke="none"':' fill="none"')+'/>';return result;
    }
    var hatchClipCounter=0;
    function patternedHatch(e,m){
      var local=boundaryPaths(e.paths,IDENTITY,true), world=boundaryPaths(e.paths,m,true), b=local.bounds, corners=[{x:b.minX,y:b.minY},{x:b.maxX,y:b.minY},{x:b.minX,y:b.maxY},{x:b.maxX,y:b.maxY}],segments=[];
      (e.patternLines||[]).forEach(function(line){
        var ux=Math.cos(line.angle),uy=Math.sin(line.angle),nx=-uy,ny=ux,spacing=line.offset.x*nx+line.offset.y*ny;
        if(!Number.isFinite(spacing)||Math.abs(spacing)<1e-9)throw Error('pattern spacing');
        var projections=corners.map(function(p){return (p.x-line.base.x)*nx+(p.y-line.base.y)*ny;}),a=Math.min.apply(null,projections)/spacing,z=Math.max.apply(null,projections)/spacing;
        var from=Math.floor(Math.min(a,z))-1,to=Math.ceil(Math.max(a,z))+1;if(to-from>10000||segments.length+to-from>20000)throw Error('pattern line limit');
        var dash=line.dashes;if(dash.length&&(dash.length%2||dash.some(function(x,index){return !Number.isFinite(x)||x===0||(index%2===0?x<0:x>0);})))throw Error('unsupported dash');
        var dashAttr=dash.length?' stroke-dasharray="'+dash.map(function(x){return n(Math.abs(x));}).join(' ')+'"':'';
        for(var k=from;k<=to;k++){
          var ox=line.base.x+k*line.offset.x,oy=line.base.y+k*line.offset.y;
          var ts=corners.map(function(p){return (p.x-ox)*ux+(p.y-oy)*uy;}),start=Math.min.apply(null,ts)-1,end=Math.max.apply(null,ts)+1;
          var offset=dash.length?' stroke-dashoffset="'+n(-start)+'"':'';
          segments.push('<path d="M'+n(ox+start*ux)+' '+n(oy+start*uy)+' L'+n(ox+end*ux)+' '+n(oy+end*uy)+'"'+dashAttr+offset+'/>');
        }
      });
      if(!segments.length)throw Error('empty pattern');var id='cad-hatch-clip-'+(++hatchClipCounter);
      return {body:'<defs><clipPath id="'+id+'" clipPathUnits="userSpaceOnUse">'+local.body.replace(' fill-rule="evenodd"',' fill-rule="evenodd" clip-rule="evenodd"')+'</clipPath></defs><g fill="none" clip-path="url(#'+id+')">'+segments.join('')+'</g>',bounds:world.bounds};
    }
    function text(e,m) {
      var isM=e.type==='MTEXT',halign=e.halign==null?e.horizontalJustification||0:e.halign,valign=e.valign==null?e.verticalJustification||0:e.valign;
      var position=isM?e.position:((halign!==0||valign!==0)&&halign!==3&&halign!==5&&point(e.endPoint)?e.endPoint:e.startPoint);if (!point(position)) return null;
      var style=doc.textStyles&&doc.textStyles[String(e.textStyle||'STANDARD').toUpperCase()]||{},baseFont=requestedFontName(style.fontFile),bigFont=requestedFontName(style.bigFontFile),runs=[];
      function addRun(value,font){if(!value)return;var requested=requestedFontName(font)||baseFont,family=localFontFamily(requested,value,bigFont);if(requested)requestedFonts.add(requested);if(bigFont)requestedFonts.add(bigFont);if(isShx(requested))shxSubstitutions.add(requested);if(bigFont)shxSubstitutions.add(bigFont);fontFamilies.add(family);var last=runs[runs.length-1];if(last&&last.family===family)last.value+=value;else runs.push({value:value,family:family});}
      if(isM)visitMtext(e.text,function(type,part,font){if(type==='plain'||type==='literal'||type==='command')addRun(textValue(part),font.name);return part;});else addRun(textValue(e.text),'');
      var value=runs.map(function(run){return run.value;}).join('');if(!value.trim())return null;
      var lineRuns=[[]];runs.forEach(function(run){run.value.split('\n').forEach(function(part,index){if(index)lineRuns.push([]);if(part)lineRuns[lineRuns.length-1].push({value:part,family:run.family});});});
      var lines=lineRuns.map(function(line){return line.map(function(run){return run.value;}).join('');}),h=Math.abs(Number(isM?e.height:e.textHeight))||1,xScale=Number(e.xScale==null?e.scale:e.xScale)||1;
      var angle=Number(e.rotation)||0;if(isM&&e.directionVector) angle=Math.atan2(e.directionVector.y,e.directionVector.x)*180/Math.PI;
      var attachment=Math.max(1,Math.min(9,e.attachmentPoint||1)),anchor=isM?((attachment-1)%3):halign===1||halign===4?1:halign===2?2:0;
      var width=Math.max.apply(null,lines.map(function(s) {return Array.from(s).reduce(function(v,c) {return v+(c.charCodeAt(0)>255?1:/[ilI1.,:; ]/.test(c)?0.35:0.65);},0)*h; }));
      if(!isM&&(halign===3||halign===5)&&point(e.startPoint)&&point(e.endPoint)&&width>0){var dx=e.endPoint.x-e.startPoint.x,dy=e.endPoint.y-e.startPoint.y,factor=Math.hypot(dx,dy)/width;angle=Math.atan2(dy,dx)*180/Math.PI;if(halign===3){h*=factor;width*=factor;xScale=1;}else xScale=factor;anchor=0;}
      var height=h*(1+1.25*(lines.length-1)),left=anchor===1?-width/2:anchor===2?-width:0;
      var y=isM?h*0.82-Math.floor((attachment-1)/3)*height/2:valign===3?h*0.82:valign===2||halign===4?h*0.32:valign===1?-h*0.2:0;
      var top=y-h*0.82,bottom=y+h*0.2+(lines.length-1)*h*1.25;
      var a=angle*Math.PI/180,ct=Math.cos(a),st=Math.sin(a),local=[ct,st,-st,ct,position.x,position.y],tm=matrix(m,local);
      var bounds=box([{x:left*xScale,y:-top},{x:(left+width)*xScale,y:-top},{x:left*xScale,y:-bottom},{x:(left+width)*xScale,y:-bottom}].map(function(p) {return transform(p,tm);}));
      var attrs=' fill="currentColor" stroke="none" font-family="'+localFontFamily(baseFont,value,bigFont)+'" font-size="'+n(h)+'" text-anchor="'+['start','middle','end'][anchor]+'"';
      var spans=lineRuns.map(function(line,i) {return '<tspan x="0" y="'+n(y+i*h*1.25)+'">'+line.map(function(run){return '<tspan font-family="'+run.family+'">'+escape(run.value)+'</tspan>';}).join('')+'</tspan>';}).join('');
      return {body:'<g transform="translate('+n(position.x)+' '+n(position.y)+') rotate('+n(angle)+') scale('+n(xScale)+' -1)"><text'+attrs+'>'+spans+'</text></g>',bounds:bounds};
    }
    function spline(e,m) {
      var p=e.controlPoints||[],degree=e.degreeOfSplineCurve||e.degree||3,knots=e.knotValues||e.knots||[],weights=e.weights||[];
      if (p.length<=degree || knots.length!==p.length+degree+1) { var fit=e.fitPoints||[];return fit.length>1?polyline({vertices:fit,shape:e.closed},m):null; }
      var low=knots[degree],high=knots[p.length],out=[],steps=Math.min(2048,Math.max(32,p.length*12));
      for(var i=0;i<=steps;i++) {var u=low+(high-low)*i/steps,k=degree;while(k<p.length-1&&u>=knots[k+1])k++;var d=[];for(var j=0;j<=degree;j++){var ix=k-degree+j,w=weights[ix]==null?1:weights[ix];d.push([p[ix].x*w,p[ix].y*w,w]);}for(var r=1;r<=degree;r++)for(j=degree;j>=r;j--){var denom=knots[k+1+j-r]-knots[k-degree+j],a=denom?(u-knots[k-degree+j])/denom:0;for(var q=0;q<3;q++)d[j][q]=(1-a)*d[j-1][q]+a*d[j][q];}if(d[degree][2])out.push({x:d[degree][0]/d[degree][2],y:d[degree][1]/d[degree][2]});}
      return polyline({vertices:out,shape:e.closed},m);
    }
    function walk(e,m,parentLayer,parentColor,stack,ancestors) {
      if (e.visible===false || e.invisible || e.inPaperSpace) return null;
      // A variable ATTDEF is a definition, not the inserted attribute value.
      // The matching ATTRIB is positioned independently in the entity stream.
      if(e.type==='ATTDEF'&&stack.length&&!e.constant)return null;
      if(e.type==='ATTRIB'&&e.ownerHandle!=null){
        var owner=insertOwners.get(String(e.ownerHandle).toUpperCase());
        if(owner){if(owner.visible===false||owner.inPaperSpace)return null;var ownerLayer=(!owner.layer||owner.layer==='0')&&parentLayer?parentLayer:String(owner.layer||'0');ancestors=ancestors.concat(ownerLayer);parentLayer=ownerLayer;parentColor=owner.trueColor!=null?owner.trueColor:owner.colorIndex===0?parentColor:owner.color!=null?owner.color:layerTable[ownerLayer]&&layerTable[ownerLayer].color;}
      }
      var layer=(!e.layer||e.layer==='0')&&parentLayer?parentLayer:String(e.layer||'0'),result=null,t=e.type;
      if (/^(CIRCLE|ARC|LWPOLYLINE|POLYLINE|TEXT|ATTDEF|ATTRIB|INSERT|SOLID)$/.test(e.type) && (e.extrusionDirectionZ===-1 || e.extrusionDirection&&e.extrusionDirection.z===-1)) m=matrix(m,[-1,0,0,1,0,0]);
      if(t==='INSERT'||t==='DIMENSION') {
        var name=t==='INSERT'?e.name:e.block,block=doc.blocks&&doc.blocks[name];
        if(!block || stack.indexOf(name)>=0 || stack.length>=32){unsupported['BLOCK '+String(name)]=(unsupported['BLOCK '+String(name)]||0)+1;return null;}
        var pos=t==='INSERT'?e.position:{x:0,y:0},base=block.position||{x:0,y:0},rotation=(Number(e.rotation)||0)*Math.PI/180,sx=e.xScale==null?1:e.xScale,sy=e.yScale==null?1:e.yScale,c=Math.cos(rotation),s=Math.sin(rotation);
        var rows=Math.min(1024,Math.max(1,e.rowCount||1)),cols=Math.min(1024,Math.max(1,e.columnCount||1));if(rows*cols>10000)throw fail('CAD 阵列超出离线显示上限','DRAWING_ARRAY_LIMIT');
        for(var row=0;row<rows;row++)for(var col=0;col<cols;col++){
          var tm=matrix(m,[c*sx,s*sx,-s*sy,c*sy,(pos&&pos.x||0)+c*(col*(e.columnSpacing||0))-s*(row*(e.rowSpacing||0)),(pos&&pos.y||0)+s*(col*(e.columnSpacing||0))+c*(row*(e.rowSpacing||0))]);tm=matrix(tm,[1,0,0,1,-base.x,-base.y]);
          var inherited=e.trueColor!=null?e.trueColor:e.colorIndex===0?parentColor:e.color!=null?e.color:layerTable[layer]&&layerTable[layer].color;
          (block.entities||[]).forEach(function(child){result=merge(result,walk(child,tm,layer,inherited,stack.concat(name),ancestors.concat(layer)));});
        }return result;
      }
      if(t==='LINE'){var v=(e.vertices||[]).filter(point);if(v.length>=2)result={body:'<path d="M'+n(v[0].x)+' '+n(v[0].y)+' L'+n(v[1].x)+' '+n(v[1].y)+'"/>',bounds:box(v.map(function(p){return transform(p,m);}))};}
      else if(t==='LWPOLYLINE'||t==='POLYLINE')result=polyline(e,m);
      else if(t==='CIRCLE'||t==='ARC'){if(point(e.center)&&Number.isFinite(e.radius)&&e.radius>0){var start=e.startAngle||0,sweep=t==='CIRCLE'?TAU:((e.endAngle-start)%TAU+TAU)%TAU;result=arcBody(e.center,e.radius,start,sweep,m);}}
      else if(t==='ELLIPSE'&&point(e.center)&&point(e.majorAxisEndPoint)){var major=e.majorAxisEndPoint,rx=Math.hypot(major.x,major.y),ry=rx*e.axisRatio,a=Math.atan2(major.y,major.x),start=e.startAngle||0,sweep=((e.endAngle-start)%TAU+TAU)%TAU||TAU,finish=start+sweep,minorSign=e.ellipseNormalZ===-1?-1:1,p={x:rx*Math.cos(start),y:minorSign*ry*Math.sin(start)},q={x:rx*Math.cos(finish),y:minorSign*ry*Math.sin(finish)};var body=sweep>=TAU-1e-8?'<ellipse rx="'+n(rx)+'" ry="'+n(ry)+'"/>':'<path d="M'+n(p.x)+' '+n(p.y)+' A'+n(rx)+' '+n(ry)+' 0 '+(sweep>Math.PI?1:0)+' '+(minorSign>0?1:0)+' '+n(q.x)+' '+n(q.y)+'"/>';result={body:'<g transform="translate('+n(e.center.x)+' '+n(e.center.y)+') rotate('+n(a*180/Math.PI)+')">'+body+'</g>',bounds:box(ellipsePoints(e.center,major,{x:-minorSign*major.y*e.axisRatio,y:minorSign*major.x*e.axisRatio},start,sweep,m))};}
      else if(t==='TEXT'||t==='MTEXT'||t==='ATTDEF'||t==='ATTRIB')result=text(e,m);
      else if(t==='SPLINE')result=spline(e,m);
      else if(t==='LEADER'){
        var leaderPoints=e.leaderPoints||[];
        if(e.leaderSpline||leaderPoints.length<2||leaderPoints.some(function(v){return !point(v);})) {unsupported.LEADER=(unsupported.LEADER||0)+1;return null;}
        var d='M'+leaderPoints.map(function(v){return n(v.x)+' '+n(v.y);}).join(' L'), leaderBounds=box(leaderPoints.map(function(v){return transform(v,m);})), arrow='';
        if(e.leaderArrow){
          var style=doc.leaderDimStyles&&doc.leaderDimStyles[e.leaderStyle.toUpperCase()], size=style&&style.arrowSize>0&&(style.scale==null||style.scale>0)?style.arrowSize*(style.scale==null?1:style.scale):null;
          var a=leaderPoints[0],b=leaderPoints[1],dx=b.x-a.x,dy=b.y-a.y,len=Math.hypot(dx,dy);
          if(!size||!Number.isFinite(size)||len===0||!style||!['_CLOSED','_CLOSEDFILLED'].includes(style.arrowName)){unsupported.LEADER=(unsupported.LEADER||0)+1;return null;}
          var ux=dx/len,uy=dy/len,base={x:a.x+ux*size,y:a.y+uy*size},half=size/6;
          var l={x:base.x-uy*half,y:base.y+ux*half},r={x:base.x+uy*half,y:base.y-ux*half};
          arrow='<polygon points="'+[a,l,r].map(function(v){return n(v.x)+','+n(v.y);}).join(' ')+'" fill="'+(style.arrowName==='_CLOSED'?'none':'currentColor')+'"/>';
          leaderBounds=merge(leaderBounds,box([transform(l,m),transform(r,m)]));
        }
        result={body:'<path d="'+d+'"/>'+arrow,bounds:leaderBounds};
      }
      else if(t==='HATCH'){
        if(e.hatchError||e.gradient||e.hatchStyle!==0){unsupported.HATCH=(unsupported.HATCH||0)+1;return null;}
        try{result=e.solid?boundaryPaths(e.paths,m,true):patternedHatch(e,m);}catch(error){unsupported.HATCH=(unsupported.HATCH||0)+1;return null;}
      }
      else if(t==='REGION'){
        var region=regionReader.parseRegionTags(e.regionTags||[]);
        if(!region.ok){unsupported.REGION=(unsupported.REGION||0)+1;return null;}
        // REGION is planar boundary geometry in this 2D viewer. Its independent
        // HATCH owns the filled area and island parity; never fill the REGION.
        try{result=boundaryPaths(region.paths,m,false);}catch(error){unsupported.REGION=(unsupported.REGION||0)+1;return null;}
      }
      else if(t==='OLE2FRAME'){
        if(e.oleError||!e.olePayload){unsupported.OLE2FRAME=(unsupported.OLE2FRAME||0)+1;return null;}
        var bitmap=oleReader.extractOleBitmap(e.olePayload,e.olePairs);if(!bitmap.ok){unsupported.OLE2FRAME=(unsupported.OLE2FRAME||0)+1;return null;}
        var cached=oleCache.find(function(v){return v.bmp.length===bitmap.bmp.length&&v.bmp.every(function(b,i){return b===bitmap.bmp[i];});});
        if(!cached){cached={bmp:bitmap.bmp,id:'drawing-bitmap-'+(images.length+1)};oleCache.push(cached);images.push('<image id="'+cached.id+'" width="'+bitmap.width+'" height="'+bitmap.height+'" preserveAspectRatio="none" href="data:image/bmp;base64,'+base64(bitmap.bmp)+'"/>');}
        result={body:'<use href="#'+cached.id+'" transform="matrix('+bitmap.pixelToWcs.map(n).join(' ')+')"/>',bounds:box(bitmap.geometry.corners.map(function(p){return transform(p,m);}))};
      }
      else if(t==='POINT'&&point(e.position)){result={body:'<circle cx="'+n(e.position.x)+'" cy="'+n(e.position.y)+'" r="0.15" fill="currentColor"/>',bounds:box([transform(e.position,m)])};}
      else if(t==='SOLID'||t==='3DFACE'){var ps=(e.points||e.vertices||[]).filter(point);if(t==='SOLID'&&ps.length===4)ps=[ps[0],ps[1],ps[3],ps[2]];if(ps.length>=3)result={body:'<polygon points="'+ps.map(function(p){return n(p.x)+','+n(p.y);}).join(' ')+'" fill="currentColor"/>',bounds:box(ps.map(function(p){return transform(p,m);}))};}
      else unsupported[t]=(unsupported[t]||0)+1;
      return result?emit(e,layer,m,result.body,result.bounds,parentColor,ancestors):null;
    }
    (doc.entities||[]).forEach(function(e,i){var b=walk(e,IDENTITY,null,null,[],[]);if(b)components.push({id:'c'+i,designator:String(e.name||textValue(e.text).slice(0,48)||e.type+' '+(e.handle||i+1)),comment:e.type,footprint:'',position:null,sourceBounds:b,bounds:svgBox(b,0)});});
    if(!all)throw fail('图纸没有可显示的二维图形','DRAWING_NO_GEOMETRY');
    return {groups:Array.from(groups.values()),images:images,layers:Array.from(layerMeta.values()),bounds:svgBox(all,0.025),content:svgBox(all,0),components:components,primitives:emitted,unsupported:unsupported,textFonts:{styles:Object.keys(doc.textStyles||{}).map(function(key){return doc.textStyles[key];}),families:Array.from(fontFamilies),requested:Array.from(requestedFonts),shxSubstitutions:Array.from(shxSubstitutions),exactShx:false}};
  }
  // Repair a known acadrust export collision without touching the source DWG.
  function fixDxfBlockEndHandles(bytes) {
    var text;
    try { text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes); } catch(e) { throw fail('转换结果编码无效，无法修复DXF句柄','DRAWING_DXF_HANDLE'); }
    var lines=text.match(/[^\r\n]*(?:\r\n|\n|\r|$)/g)||[]; if(lines.length&&lines[lines.length-1]==='')lines.pop();
    if(lines.length%2)throw fail('转换结果DXF结构不完整','DRAWING_DXF_HANDLE');
    var pairs=[];for(var i=0;i<lines.length;i+=2)pairs.push({code:Number(lines[i].trim()),value:lines[i+1].trim(),line:i+1});
    function key(v){return /^[0-9a-f]+$/i.test(v)?BigInt('0x'+v).toString(16).toUpperCase():null;}
    var records=[],current=null,section='',seed=null;
    pairs.forEach(function(p,j){
      if(p.code===0){if(current)records.push(current);if(p.value==='ENDSEC')section='';current={type:p.value,section:section,tags:[]};}
      else if(current){current.tags.push(p);if(current.type==='SECTION'&&p.code===2)section=p.value;}
      if(p.code===9&&p.value==='$HANDSEED'&&pairs[j+1]&&pairs[j+1].code===5)seed=pairs[j+1];
    });if(current)records.push(current);
    var byHandle=new Map(),allUsed=new Set(),references=new Set();
    records.forEach(function(r){
      if(r.type==='SECTION'||r.type==='ENDSEC'||r.type==='EOF')return;
      var own=r.tags.find(function(p){return p.code===5||p.code===105;});
      if(own){var h=key(own.value);if(h){if(!byHandle.has(h))byHandle.set(h,[]);byHandle.get(h).push({record:r,tag:own});allUsed.add(h);}}
      r.tags.forEach(function(p){if((p.code>=320&&p.code<=369)||(p.code>=390&&p.code<=399)||p.code===480||p.code===481||p.code===1005){var h=key(p.value);if(h){references.add(h);allUsed.add(h);}}});
    });
    var fixes=[];byHandle.forEach(function(items,h){
      if(items.length<2||!items.some(function(v){return v.record.type==='ENDBLK';}))return;
      var ends=items.filter(function(v){return v.record.type==='ENDBLK'&&v.record.section==='BLOCKS';});
      var symbols=items.filter(function(v){return v.record.section==='TABLES'&&/^(APPID|BLOCK_RECORD|LAYER|LTYPE|STYLE|DIMSTYLE|VIEW|VPORT|UCS)$/.test(v.record.type);});
      if(items.length!==2||ends.length!==1||symbols.length!==1||references.has(h))throw fail('DXF句柄冲突存在不明确引用，无法安全导出','DRAWING_DXF_HANDLE');
      fixes.push(ends[0].tag);
    });
    if(!fixes.length)return bytes.slice();
    var sk=seed&&key(seed.value);if(!sk)throw fail('DXF缺少有效HANDSEED，无法安全修复句柄','DRAWING_DXF_HANDLE');
    var next=BigInt('0x'+sk);allUsed.forEach(function(h){var n=BigInt('0x'+h);if(next<=n)next=n+1n;});
    function replace(p,v){lines[p.line]=lines[p.line].replace(/^(\s*)[^\s]+(\s*)$/,function(_,a,b){return a+v+b;});}
    fixes.forEach(function(tag){while(allUsed.has(next.toString(16).toUpperCase()))next++;var h=next.toString(16).toUpperCase();replace(tag,h);allUsed.add(h);next++;});
    replace(seed,next.toString(16).toUpperCase());return new TextEncoder().encode(lines.join(''));
  }

  function state(model) { var s=states.get(model);if(!s||s.disposed)throw fail('图纸已关闭','CAD_DISPOSED');return s; }
  function render(model,options) {
    var s=state(model),o=options||{},visible=Array.isArray(o.layers)?new Set(o.layers):null,focus=o.focusLayer==null?null:String(o.focusLayer),dim=Number.isFinite(o.dimOpacity)?Math.min(1,Math.max(0,o.dimOpacity)):0.15;
    function shown(layer){var l=s.geometry.layers.find(function(v){return v.id===layer;});return visible?visible.has(layer):!l||l.visible!==false;}
    var b=model.bounds,strokeWidth=Math.max(b.width,b.height)/1500,parts=s.geometry.groups.map(function(g){if(!shown(g.layer)||!g.ancestors.every(shown))return '';return '<g data-layer="'+escape(g.layer)+'" stroke="'+g.color+'" color="'+g.color+'" opacity="'+(focus&&focus!==g.layer?dim:1)+'">'+g.items.map(function(item){return '<g'+item.tx+' stroke-width="'+n(strokeWidth/item.scale)+'">'+item.body+'</g>';}).join('')+'</g>';});
    s.renderBuilds++;return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="'+[b.x,b.y,b.width,b.height].map(n).join(' ')+'" width="100%" height="100%" preserveAspectRatio="xMidYMid meet">'+(s.geometry.images.length?'<defs>'+s.geometry.images.join('')+'</defs>':'')+'<g transform="scale(1 -1)" fill="none" stroke-width="'+n(strokeWidth)+'" stroke-linejoin="round" stroke-linecap="round">'+parts.join('')+'</g></svg>';
  }
  async function parse(buffer,filename,options) {
    var o=options||{},signal=o.signal;cancelled(signal);var bytes=buffer instanceof ArrayBuffer?new Uint8Array(buffer):ArrayBuffer.isView(buffer)?new Uint8Array(buffer.buffer,buffer.byteOffset,buffer.byteLength):null;
    if(!bytes||!bytes.length||bytes.length>MAX_INPUT)throw fail('请选择 128 MB 以内的 DWG 或 ASCII DXF 图纸','DRAWING_SIZE');
    var name=String(filename||'图纸.dxf').split(/[\\/]/).pop(),kind=/\.dwg$/i.test(name)?'dwg':/\.dxf$/i.test(name)?'dxf':null;
    if(!kind)throw fail('请选择 DWG 或 DXF 图纸','DRAWING_EXTENSION');
    var source=bytes.slice(),dxf=source,version='',started=performance.now(),normalization=null;
    if(kind==='dwg'){version=new TextDecoder('ascii').decode(source.subarray(0,6));if(!/^AC10(12|14|15|18|21|24|27|32)$/.test(version))throw fail('此 DWG 版本暂不支持：'+version,'DRAWING_DWG_VERSION');var converter=await initDwg();cancelled(signal);try{dxf=converter.convertDwgToDxf(source);}catch(e){throw fail('DWG 转 DXF 失败：'+String(e&&e.message||e),'DRAWING_DWG_CONVERSION');}if(!dxf||!dxf.length||dxf.length>MAX_OUTPUT)throw fail('转换输出超过 96 MB 离线上限','DRAWING_OUTPUT_SIZE');}
    cancelled(signal);if(kind==='dwg'){normalization=normalizeConvertedDxf(dxf,version);dxf=normalization.bytes;if(dxf.length>MAX_OUTPUT)throw fail('转换输出超过 96 MB 离线上限','DRAWING_OUTPUT_SIZE');}var decoded=decodeDxf(dxf,kind==='dwg'),parser=loadParser(),doc;try{doc=parser.parseSync(decoded.text);}catch(e){throw fail('DXF 解析失败：'+e.message,'DRAWING_DXF_PARSE');}if(!doc||!Array.isArray(doc.entities))throw fail('DXF 缺少实体段','DRAWING_DXF_ENTITIES');
    var approximations=restoreDxfProperties(decoded.text,doc,parser);restorePlanarExtrusions(decoded.text,doc);restoreTextFonts(decoded.text,doc);restoreLeaderDimStyles(decoded.text,doc);var geometry=buildGeometry(doc,signal),omitted=unsupportedDxfEntities(decoded.text,parser);Object.keys(omitted.unsupported).forEach(function(t){geometry.unsupported[t]=(geometry.unsupported[t]||0)+omitted.unsupported[t];});var warnings=[],types=Object.keys(geometry.unsupported);if(types.length)warnings.push('部分图元未显示：'+types.join('、'));if(approximations.rationalSplinesWithoutHandles)warnings.push('无句柄的有理样条使用近似曲线：'+approximations.rationalSplinesWithoutHandles+' 条');
    warnings.push('二维查看；外部参照、外部图片和专用 SHX 字体不会联网加载');
    var model={kind:kind,filename:name,format:(kind==='dwg'?'DWG '+version:'DXF '+decoded.version),sourceFormat:kind,svg:'',bounds:geometry.bounds,boardBounds:null,contentBounds:geometry.content,sourceViewBox:geometry.content,boardViewBounds:geometry.bounds,contentViewBounds:geometry.bounds,layers:geometry.layers,components:geometry.components,nets:[],counts:{records:doc.entities.length,components:geometry.components.length,nets:0,primitives:geometry.primitives,blocks:Object.keys(doc.blocks||{}).length,layers:geometry.layers.length},warnings:warnings,coverage:{dimension:'2d',readOnly:true,supports3d:false,netIndex:false,execution:root.__POWERTEST_CAD_WORKER__===true?'worker':'main',validation:'dxf-parser-1.1.2',converter:kind==='dwg'?'dwgdxf-2.0.1/acadrust-0.4.0':null,sourceVersion:version||decoded.version,encoding:decoded.encoding,convertedBytes:dxf.length,unsupportedEntities:geometry.unsupported,nonDrawingEntities:omitted.nonDrawing,externalResourcesLoaded:false,parseMs:performance.now()-started}};
    var units=doc.header&&doc.header['$INSUNITS'];if(units&&typeof units==='object')units=units.value;model.drawingUnits=Number.isInteger(units)&&units>=0&&units<=24?units:null;
    model.coverage.approximations=approximations;model.coverage.textFonts=geometry.textFonts;if(normalization)model.coverage.converterText={encoding:'utf-8',legacyCifExport:normalization.cif,recoveredMtextRuns:normalization.recoveredRuns,recoveredMtextRecords:normalization.recoveredRecords};states.set(model,{geometry:geometry,source:source,dxf:dxf.slice(),disposed:false,renderBuilds:0});model.svg=render(model);if(signal&&signal.aborted){root.PowerTestDrawing.dispose(model);cancelled(signal);}return model;
  }
  root.PowerTestDrawing=Object.freeze({parse:parse,render:render,renderAsync:async function(m,o){return render(m,o);},
    exportDxf:async function(m){return m.kind==='dwg'?fixDxfBlockEndHandles(state(m).dxf):state(m).dxf.slice();},convertToDxf:async function(m){return m.kind==='dwg'?fixDxfBlockEndHandles(state(m).dxf):state(m).dxf.slice();},
    fitBounds:function(m){state(m);return Object.assign({},m.bounds);},locate:function(m,selection){state(m);var c=m.components.find(function(v){return v.id===selection.componentId;});if(!c)throw fail('对象没有可定位的图形');return Object.assign({},c.bounds);},
    indexNets:async function(m){state(m);return [];},debugStats:async function(m){var s=state(m);return {execution:m.coverage.execution,renderBuilds:s.renderBuilds,primitives:s.geometry.primitives,layers:m.layers.length,sourceBytes:s.source.length,dxfBytes:s.dxf.length};},
    dispose:function(m){var s=states.get(m);if(s){s.disposed=true;s.geometry=null;s.source=null;s.dxf=null;states.delete(m);}},version:'dwgdxf-2.0.1-dxf-parser-1.1.2-powertest-2',maxFileBytes:MAX_INPUT,maxOutputBytes:MAX_OUTPUT});
})(typeof self==='object'?self:globalThis);
