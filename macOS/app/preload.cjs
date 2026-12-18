const {contextBridge,ipcRenderer,webUtils}=require('electron')
if(process.isMainFrame) contextBridge.exposeInMainWorld('mac',{
  openProjectFiles(files){
    if(!Array.isArray(files)||!files.some(f=>/\.(?:prjpcb|prjsch|libpkg)$/i.test(f.name)))return false
    let paths
    try{paths=files.map(f=>webUtils.getPathForFile(f))}catch{return false}
    if(!paths.every(Boolean))return false
    ipcRenderer.send('drop-project',paths)
    return true
  },
  receive(handler){
    ipcRenderer.on('files',(_,files)=>handler(files))
    ipcRenderer.send('ready')
  },
  immersive:value=>ipcRenderer.send('immersive',!!value),
  exitView:fn=>ipcRenderer.on('exit-view',()=>fn()),
  command(fn){ipcRenderer.on('command',(_,action,payload)=>fn(action,payload))},
  appearance(fn){ipcRenderer.on('appearance',(_,data)=>fn(data))},
  precision:()=>ipcRenderer.sendSync('wheel-precision'),
  handlers:()=>ipcRenderer.invoke('handlers'),
  setHandlers:key=>ipcRenderer.invoke('set-handlers',key),
  settings:()=>ipcRenderer.invoke('settings'),
  icons:()=>ipcRenderer.invoke('icons'),
  sidebar:width=>ipcRenderer.send('sidebar',width),
  pick:wave=>ipcRenderer.send('pick',!!wave),
  menu:(type,params)=>ipcRenderer.invoke('menu',type,params),
  actions:actions=>ipcRenderer.send('actions',actions),
  theme:theme=>ipcRenderer.send('theme',theme),
  remove:(name,count)=>ipcRenderer.invoke('remove',name,count)
})
