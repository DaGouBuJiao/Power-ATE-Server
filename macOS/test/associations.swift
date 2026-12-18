// Usage: swift test/associations.swift [installed .app path]
// This only queries Launch Services. It never sets a default application.
import AppKit
import Foundation
import UniformTypeIdentifiers

let location = CommandLine.arguments.dropFirst().first ?? (NSHomeDirectory()+"/Applications/图纸.app")
let target=URL(fileURLWithPath:location).standardizedFileURL.resolvingSymlinksInPath()
guard let bundle=Bundle(url:target),bundle.bundleIdentifier=="local.powertest.drawings",
      let types=bundle.object(forInfoDictionaryKey:"CFBundleDocumentTypes") as? [[String:Any]] else {
    print("找不到已安装的图纸应用。");exit(2)
}
let outside=["pdf","xlsx","zip","xls","xlsm","csv","tsv","json","ptwave"]
let ordinary=types.filter{($0["LSHandlerRank"] as? String)=="Owner"}.flatMap{$0["CFBundleTypeExtensions"] as? [String] ?? []}
guard ordinary.count>0, Set(ordinary).count==ordinary.count,Set(ordinary).isDisjoint(with:outside) else {
    print("文件关联范围不正确");exit(2)
}
func check() throws -> Int32 {
    let workspace=NSWorkspace.shared
    let folder=FileManager.default.temporaryDirectory.appendingPathComponent("drawings-lookup-"+UUID().uuidString)
    try FileManager.default.createDirectory(at:folder,withIntermediateDirectories:true)
    defer{try? FileManager.default.removeItem(at:folder)}
    var matched=0
    for ext in ordinary+outside {
        let probe=folder.appendingPathComponent("图纸测试."+ext)
        try Data().write(to:probe)
        let handler=workspace.urlForApplication(toOpen:probe)?.resolvingSymlinksInPath()
        let same=handler?.path==target.path
        if same && ordinary.contains(ext){matched += 1}
        let kind=try probe.resourceValues(forKeys:[.contentTypeKey]).contentType?.identifier ?? "-"
        print([ext,kind,handler?.path ?? "-",ordinary.contains(ext) ? (same ? "OK":"未关联"):"范围外"].joined(separator:"\t"))
    }
    print("关联结果 \(matched)/\(ordinary.count)")
    return matched==ordinary.count ? 0:1
}
exit(try check())
