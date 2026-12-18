import AppKit

// Hand-drawn variant of the blueprint in the welcome view.
let rgb = CGColorSpace(name: CGColorSpace.sRGB)!
func color(_ hex: Int, _ a: CGFloat = 1) -> CGColor {
    CGColor(colorSpace: rgb, components: [CGFloat((hex >> 16) & 255)/255, CGFloat((hex >> 8) & 255)/255, CGFloat(hex & 255)/255, a])!
}
func square(_ center: CGFloat, _ extent: CGFloat, _ radius: CGFloat) -> CGPath {
    let h = extent/2
    return CGPath(roundedRect: CGRect(x:center-h,y:center-h,width:extent,height:extent), cornerWidth:radius,cornerHeight:radius,transform:nil)
}
func render(_ pixels:Int) -> NSBitmapImageRep {
    let c = CGContext(data:nil,width:pixels,height:pixels,bitsPerComponent:8,bytesPerRow:pixels*4,space:rgb,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
    let q = CGFloat(pixels)/1024
    c.scaleBy(x:q,y:q)
    func gradient(_ path: CGPath, _ colors:[CGColor], from:CGPoint, to:CGPoint) {
        c.saveGState()
        c.addPath(path); c.clip()
        c.drawLinearGradient(CGGradient(colorsSpace:rgb,colors:colors as CFArray,locations:nil)!,start:from,end:to,options:[.drawsBeforeStartLocation,.drawsAfterEndLocation])
        c.restoreGState()
    }
    c.setLineJoin(.round);c.setLineCap(.round)
    let face=square(512,826,188)
    c.saveGState()
    c.setShadow(offset:CGSize(width:0,height:-12*q),blur:20*q,color:color(0x052f76,0.34))
    c.addPath(face);c.setFillColor(color(0x1748cc));c.fillPath()
    c.restoreGState()
    gradient(face,[color(0x63d3ff),color(0x278ffe),color(0x1669ef),color(0x113ccd)],from:CGPoint(x:445,y:921),to:CGPoint(x:575,y:99))
    c.saveGState()
    c.addPath(face);c.clip()
    if pixels>=48 {
        for index in -6...6 {
            let x=512+CGFloat(index)*68
            c.setStrokeColor(color(0xffffff,index % 3 == 0 ? 0.30:0.19));c.setLineWidth(index % 3 == 0 ? 2.2:1.55)
            c.strokeLineSegments(between:[CGPoint(x:x,y:99),CGPoint(x:x,y:925),CGPoint(x:99,y:x),CGPoint(x:925,y:x)])
        }
    }
    c.addPath(face);c.setLineWidth(10);c.setStrokeColor(color(0xf7fcff,0.36));c.strokePath()
    c.addPath(square(512,807,179));c.setLineWidth(3);c.setStrokeColor(color(0x0940a4,0.26));c.strokePath()
    c.restoreGState()
    c.saveGState()
    c.translateBy(x:512,y:512)
    c.setShadow(offset:CGSize(width:0,height:-7*q),blur:q*12,color:color(0x07338f,0.42))
    c.beginTransparencyLayer(auxiliaryInfo:nil)
    let simple=pixels<=32
    c.setStrokeColor(color(0xf5fcff));c.setLineWidth(simple ? 37:23)
    for _ in 0..<4 {
        for side:CGFloat in [-1,1] {
            c.move(to:CGPoint(x:126,y:side*80))
            c.addLine(to:CGPoint(x:201,y:side*80))
            c.addLine(to:CGPoint(x:266,y:side*145))
            c.addLine(to:CGPoint(x:266,y:side*168))
            c.strokePath()
            let r=CGRect(x:239,y:side*195-27,width:54,height:54)
            if simple {c.setFillColor(color(0xffffff));c.fillEllipse(in:r)}else{c.strokeEllipse(in:r)}
        }
        c.strokeLineSegments(between:[CGPoint(x:120,y:0),CGPoint(x:270,y:0)])
        let r=CGRect(x:270,y:-27,width:54,height:54)
        if simple {c.fillEllipse(in:r)}else{c.strokeEllipse(in:r)}
        c.rotate(by:.pi/2)
    }
    let chip=square(0,316,56)
    gradient(chip,[color(0xffffff),color(0xf5fcff),color(0xc1e1ff)],from:CGPoint(x:-30,y:158),to:CGPoint(x:70,y:-158))
    c.addPath(chip);c.setLineWidth(5);c.setStrokeColor(color(0xffffff,0.85));c.strokePath()
    let inner=square(0,207,28)
    gradient(inner,[color(0x1860de),color(0x339bf9)],from:CGPoint(x:0,y:100),to:CGPoint(x:55,y:-110))
    c.addPath(inner);c.setLineWidth(4);c.setStrokeColor(color(0x1251b0,0.3));c.strokePath()
    if !simple {c.setFillColor(color(0xf5fcff));c.fillEllipse(in:CGRect(x:-75,y:44,width:31,height:31))}
    c.endTransparencyLayer();c.restoreGState()
    return NSBitmapImageRep(cgImage:c.makeImage()!)
}
let out = URL(fileURLWithPath:"art.iconset")
try FileManager.default.createDirectory(at:out,withIntermediateDirectories:true)
for s in [16,32,128,256,512] {
    for k in [1,2] {
        let name = "icon_\(s)x\(s)" + (k==2 ? "@2x" : "") + ".png"
        let data = render(s*k).representation(using:.png,properties:[:])!
        try data.write(to:out.appendingPathComponent(name))
    }
}

// Document icons have the same color coding as the library. Shapes are drawn
// here rather than bundling platform symbol assets with the application.
func documentIcon(_ label:String, _ tint:Int, _ pixels:Int) -> NSBitmapImageRep {
    let c=CGContext(data:nil,width:pixels,height:pixels,bitsPerComponent:8,bytesPerRow:pixels*4,space:rgb,bitmapInfo:CGImageAlphaInfo.premultipliedLast.rawValue)!
    let q=CGFloat(pixels)/1024.0
    c.scaleBy(x:q,y:q)
    let doc=CGMutablePath()
    doc.move(to:CGPoint(x:229,y:48))
    doc.addLine(to:CGPoint(x:797,y:48))
    doc.addQuadCurve(to:CGPoint(x:874,y:125),control:CGPoint(x:874,y:48))
    doc.addLine(to:CGPoint(x:874,y:723))
    doc.addQuadCurve(to:CGPoint(x:856,y:763),control:CGPoint(x:874,y:745))
    doc.addLine(to:CGPoint(x:660,y:954))
    doc.addQuadCurve(to:CGPoint(x:614,y:973),control:CGPoint(x:641,y:973))
    doc.addLine(to:CGPoint(x:229,y:973))
    doc.addQuadCurve(to:CGPoint(x:151,y:895),control:CGPoint(x:151,y:973))
    doc.addLine(to:CGPoint(x:151,y:125))
    doc.addQuadCurve(to:CGPoint(x:229,y:48),control:CGPoint(x:151,y:48))
    doc.closeSubpath()
    c.saveGState()
    c.setShadow(offset:CGSize(width:0,height:-11*q),blur:22*q,color:color(0x172035,0.32))
    c.addPath(doc);c.setFillColor(color(0xffffff));c.fillPath()
    c.restoreGState()
    c.addPath(doc);c.setStrokeColor(color(0x1e2d38,0.24));c.setLineWidth(pixels>=64 ? 2:9);c.strokePath()
    c.saveGState();c.addPath(doc);c.clip()
    let bottom=CGGradient(colorsSpace:rgb,colors:[color(tint,0.01),color(tint,0.13)] as CFArray,locations:nil)!
    c.drawLinearGradient(bottom,start:CGPoint(x:512,y:826),end:CGPoint(x:512,y:48),options:[])
    let corner=CGMutablePath()
    corner.move(to:CGPoint(x:638,y:980));corner.addLine(to:CGPoint(x:638,y:795))
    corner.addQuadCurve(to:CGPoint(x:705,y:730),control:CGPoint(x:638,y:730))
    corner.addLine(to:CGPoint(x:885,y:730));corner.closeSubpath()
    c.setShadow(offset:CGSize(width:-4*q,height:-9*q),blur:14*q,color:color(0x172640,0.22))
    c.addPath(corner);c.setFillColor(color(0xffffff));c.fillPath()
    c.addPath(corner);c.setFillColor(color(tint,0.16));c.fillPath()
    c.restoreGState()
    c.setLineCap(.round);c.setLineJoin(.round)
    c.setStrokeColor(color(tint));c.setFillColor(color(tint))
    c.setLineWidth(pixels<32 ? 54 : 32)
    c.saveGState()
    c.translateBy(x:512,y:pixels<32 ? 504 : 544)
    if pixels<32 {c.scaleBy(x:1.25,y:1.25)}
    func points(_ list:[(CGFloat,CGFloat)]) {
        c.beginPath()
        for (i,p) in list.enumerated() {
            if i==0{c.move(to:CGPoint(x:p.0,y:p.1))}
            else {c.addLine(to:CGPoint(x:p.0,y:p.1))}
        }
        c.strokePath()
    }
    func pad(_ x:CGFloat,_ y:CGFloat,_ r:CGFloat) {
        c.strokeEllipse(in:CGRect(x:x-r,y:y-r,width:r*2,height:r*2))
    }
    switch label {
    case "SCH":
        pad(-158,138,40);pad(158,-138,40)
        c.beginPath();c.move(to:CGPoint(x:-158,y:98))
        c.addCurve(to:CGPoint(x:158,y:-98),control1:CGPoint(x:-158,y:-72),control2:CGPoint(x:158,y:72))
        c.strokePath()
    case "PCB":
        for k in [-80,0,80] {
            let t=CGFloat(k)
            for s:CGFloat in [-1,1] {
                points([(s*137,t),(s*191,t)])
                points([(t,s*137),(t,s*191)])
            }
        }
        c.addPath(square(0,270,41));c.strokePath()
        if pixels>=32 {c.addPath(square(0,133,15));c.strokePath()}
        else {c.fillEllipse(in:CGRect(x:-47,y:-47,width:94,height:94))}
    case "DXF","DWG":
        pad(0,131,46)
        points([(-20,91),(-158,-175)])
        points([(20,91),(158,-175)])
        c.beginPath();c.move(to:CGPoint(x:-188,y:-4))
        c.addCurve(to:CGPoint(x:188,y:-4),control1:CGPoint(x:-137,y:-107),control2:CGPoint(x:137,y:-107))
        c.strokePath()
    case "3D":
        points([(0,188),(-171,94),(-171,-94),(0,-188),(171,-94),(171,94),(0,188)])
        points([(-171,94),(0,0),(171,94)])
        points([(0,0),(0,-188)])
    default:
        points([(-196,82),(0,181),(196,82),(0,-17),(-196,82)])
        points([(-196,-10),(0,-109),(196,-10)])
        points([(-196,-102),(0,-201),(196,-102)])
    }
    c.restoreGState()
    if pixels>=32 {
        let font=NSFont.systemFont(ofSize:label.count>4 ? 97:116,weight:.semibold)
        let attributes:[NSAttributedString.Key:Any]=[.font:font,.foregroundColor:NSColor(cgColor:color(tint))!,.kern:2.0]
        let line=CTLineCreateWithAttributedString(NSAttributedString(string:label,attributes:attributes))
        let width=CGFloat(CTLineGetTypographicBounds(line,nil,nil,nil))
        c.textPosition=CGPoint(x:(1024-width)/2,y:141)
        CTLineDraw(line,c)
    }
    return NSBitmapImageRep(cgImage:c.makeImage()!)
}
let files:[String:Int]=["SCH":0x0877e0,"PCB":0x008a6b,"DWG":0x6552ce,"DXF":0x6552ce,"3D":0xc56808,"DDB":0x4165be,"LIB":0x4268c7,"PRJ":0x2758ae]
for (label,tint) in files {
    let folder=URL(fileURLWithPath:"File-"+label+".iconset")
    try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
    for s in [16,32,128,256,512] {
        for k in [1,2] {
            let name="icon_\(s)x\(s)"+(k==2 ? "@2x":"")+".png"
            try documentIcon(label,tint,s*k).representation(using:.png,properties:[:])!.write(to:folder.appendingPathComponent(name))
        }
    }
}
