export { Buffer } from 'buffer'
export const process={browser:true,env:{},nextTick:(fn,...args)=>queueMicrotask(()=>fn(...args))}
