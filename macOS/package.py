"""Assemble an isolated signed app bundle. Never writes to ~/Applications."""
from pathlib import Path
import json,os,plistlib,shutil,subprocess,tempfile

version=json.loads(Path('app/package.json').read_text())['version']
out=Path('dist')
out.mkdir(exist_ok=True)
runtime=Path('runtime') if Path('runtime/Electron.app').is_dir() else Path('node_modules/electron/dist')
def run(*args):subprocess.run(args,check=True)
run('sh','native.sh')
run('node','build.mjs')
run('swift','icon.swift')
with tempfile.TemporaryDirectory(dir=out) as folder:
    target=Path(folder)/'图纸.app'
    shutil.copytree(runtime/'Electron.app',target,symlinks=True)
    content=target/'Contents'
    resources=content/'Resources'
    # Use an app-specific binary name so AppKit and Electron identify this bundle as installed.
    (content/'MacOS/Electron').rename(content/'MacOS/Drawings')
    (resources/'default_app.asar').unlink(missing_ok=True)
    (resources/'electron.icns').unlink(missing_ok=True)
    run('iconutil','-c','icns','art.iconset','-o',resources/'Drawings.icns')
    documents=json.loads(Path('app/eda-types.json').read_text())
    for tag in sorted(set(g['icon'] for g in documents)):
        run('iconutil','-c','icns',f'File-{tag}.iconset','-o',resources/f'File-{tag}.icns')
    shutil.copytree('app',resources/'app',ignore=shutil.ignore_patterns('.*'))
    for f in ['LICENSE','LICENSES.chromium.html']:
        source=runtime/f if (runtime/f).exists() else Path('node_modules/electron')/f
        shutil.copy(source,resources/f)
    info=content/'Info.plist'
    props=plistlib.loads(info.read_bytes())
    props.pop('ElectronAsarIntegrity',None)
    for k in list(props):
        if k.endswith('UsageDescription'):props.pop(k)
    props.update(CFBundleExecutable='Drawings',CFBundleName='图纸',CFBundleDisplayName='图纸',CFBundleIconFile='Drawings.icns',
        CFBundleIdentifier='local.powertest.drawings',CFBundleShortVersionString=version,CFBundleVersion='130',
        CFBundleDevelopmentRegion='zh_CN',NSHighResolutionCapable=True,LSApplicationCategoryType='public.app-category.graphics-design',
        CFBundleDocumentTypes=[],UTImportedTypeDeclarations=[])
    # Imported declarations supply stable type icons for macOS systems that
    # have only seen these two Altium suffixes as untyped data before.
    for g in documents:
        icon='File-'+g['icon']+'.icns'
        extensions=list(g['extensions'])
        document=dict(CFBundleTypeName=g['title'],CFBundleTypeRole='Viewer',LSHandlerRank='Owner',
            CFBundleTypeIconFile=icon)
        if extensions[0] in ['schdoc','pcbdoc']:
            ext=extensions.pop(0)
            identifier='local.powertest.imported.altium-'+ext
            props['UTImportedTypeDeclarations'].append(dict(UTTypeIdentifier=identifier,
                UTTypeDescription=g['title'],UTTypeConformsTo=['public.data','public.content'],
                UTTypeTagSpecification={'public.filename-extension':[ext]},UTTypeIconFile=icon))
            props['CFBundleDocumentTypes'].append(dict(document,LSItemContentTypes=[identifier],
                CFBundleTypeExtensions=[ext]))
        if extensions:
            props['CFBundleDocumentTypes'].append(dict(document,CFBundleTypeExtensions=extensions))
    props['CFBundleDocumentTypes'].append(dict(CFBundleTypeName='示波器波形',
        CFBundleTypeRole='Viewer',LSHandlerRank='Alternate',CFBundleTypeExtensions=['ptwave']))
    info.write_bytes(plistlib.dumps(props))
    run('codesign','--force','--sign','-',resources/'app/drawings.node')
    run('codesign','--force','--deep','--sign','-',target)
    run('codesign','--verify','--strict','--deep',target)
    final=out/'图纸.app'
    if final.exists():
        if final.is_symlink() or plistlib.loads((final/'Contents/Info.plist').read_bytes()).get('CFBundleIdentifier')!='local.powertest.drawings':
            raise RuntimeError('dist/图纸.app 已被其他应用占用')
        final.rename(Path(folder)/'former.app')
    target.rename(final)
print('图纸',version,final)
