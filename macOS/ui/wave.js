// Fill the area between the channel strips and the time/overview controls.
// Give the graph a usable minimum when additional channels or cursors are open.
const host=document.getElementById('app')
let task,previous
function fit(){
 task=0
 const plot=host.querySelector('.scope-wrap canvas:not(.ov,.cur)')
 const content=host.firstElementChild
 if(!plot||!content||document.documentElement.classList.contains('waveform-fullscreen'))return
 const used=content.getBoundingClientRect().bottom-plot.getBoundingClientRect().height+21
 const available=Math.max(140,Math.floor(innerHeight-used))
 if(previous!==available){previous=available;host.style.setProperty('--plot-height',available+'px')}
}
function resize(){if(!task)task=requestAnimationFrame(fit)}
const observer=new ResizeObserver(resize)
observer.observe(host)
new MutationObserver(()=>{
 if(host.firstElementChild)observer.observe(host.firstElementChild)
 resize()
}).observe(host,{childList:true,subtree:true})
window.addEventListener('resize',resize)
resize()
