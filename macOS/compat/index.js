export {sheetLayout,sheetFrame,modelProperty,visibleComponentRecords} from './sheet.js'
export {bitmapScanlines,verifyPicturePayload,attachSheetImages,readSheetStorage,sheetImageUrl,sheetImageNotice} from './bitmap.js'
// Detect by header, not just by suffix. Native, untouched AD files still go through the original writer.
import {decode,encode,ensure,marker,restricted} from './common.js'
import {binaryBoard} from './pcb.js'
import {binarySheet,asciiSheet,convertSheet} from './schematic.js'
import {oldPCB} from './compound.js'
export {oldPCB}
export {correctANSI,markANSI,hasANSI} from './encoding.js'
import {advancedPCB} from './pcb9.js'
import {trax} from './trax.js'
export async function prepare(bytes,filename){
  const head=marker(bytes)
  if(head.startsWith('PT-VIEW\n')){
    const data=bytes.slice(8)
    return restricted(data,data[0]===0xd0?'封装预览':'符号预览')
  }
  if(/^\x13PCB [34]\.0 Binary File/i.test(head))return binaryBoard(bytes,Number(head[5]))
  if(/^.?Protel for Windows - Schematic Capture Binary File Version [1-4]/i.test(head))
    return convertSheet(binarySheet(bytes))
  if(/^\s*Protel for Windows - Schematic Capture Ascii File Version [1-4]/i.test(head))
    return convertSheet(asciiSheet(bytes))
  if(bytes[1]===161&&head.slice(2).startsWith('PCB FILE 9 '))return advancedPCB(bytes)
  if(/^\s*Protel for Windows - Schematic Capture Ascii File Version 5\b/i.test(head)){
    const source=decode(bytes).trimStart()
    ensure(/\n\s*\|RECORD=/i.test(source),'原理图文本缺少图元记录')
    return restricted(encode('|HEADER='+source),'Altium SCH 文本')
  }
  if(/^PCB FILE [456]\b/i.test(head))return trax(bytes)
  if(bytes[0]===0xd0&&bytes[1]===0xcf){
    ensure(bytes.length>=512,'OLE 文件被截断')
    return null
  }
  if(/^EESchema|^\(kicad_sch/.test(head))throw Error('这是 KiCad 原理图，请用 KiCad 打开。')
  if(/^<\?xml|^\s*<eagle/i.test(head))throw Error('这是 XML 格式的工程，不能按 Protel 图纸读取。')
  if(/^ACCEL_ASCII|^\s*\*PADS|^PCB\[/i.test(head))throw Error('此文件的内容不是 Protel 板图。')
  if(/Standard (Jet|ACE) DB/.test(head))throw Error('文件内容为 Protel 数据库，请以 .DDB 扩展名打开。')
  const wide=bytes[0]===0xff&&bytes[1]===0xfe||bytes[0]===0xfe&&bytes[1]===0xff
  const intro=wide?decode(bytes.subarray(0,2048)):head
  if(/^\s*\|(?:RECORD=Board\b|HEADER=|RECORD=31\b)/i.test(intro)){
    if(/\|MACPREVIEW=/i.test(intro))return restricted(bytes,/\|RECORD=Board/i.test(intro)?'封装预览':'符号预览')
    const legacy=/\.(pcb|sch|prj)$/i.test(filename)||/\|VERSION=[1-4]\./i.test(intro)
    let nonUTF=false
    try{if(!wide)new TextDecoder('utf-8',{fatal:true}).decode(bytes)}
    catch{nonUTF=true}
    if(wide||nonUTF||legacy||/^\s+\|/.test(intro)){
      const content=decode(bytes).trimStart().replace(/\r(?!\n)/g,'\n')
      const pcb=/^\|RECORD=Board/i.test(content)
      return restricted(encode(content),(legacy?'Protel ':'Altium ')+(pcb?'PCB':'SCH')+' 文本')
    }
    return null
  }
  if(/^[\x00-\x1f]?(?:PCB|Protel)\b/i.test(head))throw Error('无法识别这个年代的 Protel 文件结构，未按文本图纸打开。')
  if(head.includes('\0'))throw Error('文件不是可识别的 Altium 或 Protel 图纸，可能为其他软件的同名格式。')
  return null
}
