// Inference is performed on the visitor's device. Never send a user's data to a model host.
const url='https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/Qwen3-0.6B-Q8_0.gguf'
const size=639446688, step=4194304
const digest='9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031'
async function download(status,signal){
 const cache=await caches.open('datapilot-'+digest).catch(()=>null)
 const pieces=Array(Math.ceil(size/step))
 let next=0,done=0
 async function part(){
  while(next<pieces.length){
   signal.throwIfAborted()
   const i=next++,start=i*step,end=Math.min(size,start+step)-1
   const key=new URL('./gguf/'+digest+'/'+i,location.href).href
   let blob=await (await cache?.match(key))?.blob()
   if(!blob||blob.size!==end-start+1){
    for(let trial=1;trial<=3;trial++){
     try{
      const r=await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer',
        headers:{Range:'bytes='+start+'-'+end},signal:AbortSignal.any([signal,AbortSignal.timeout(45000)])})
      if(r.status!==206){await r.body?.cancel();throw Error('模型下载服务未返回分段数据')}
      blob=await r.blob()
      if(blob.size!==end-start+1)throw Error('模型片段大小异常')
      break
     }catch(e){
      if(signal.aborted||trial===3)throw e
      await new Promise(resolve=>setTimeout(resolve,trial*900))
     }
    }
    await cache?.put(key,new Response(blob)).catch(()=>{})
   }
   pieces[i]=blob
   done+=blob.size
   status('正在加载 Qwen3 · '+Math.round(done/1e6)+' / 639 MB')
  }
 }
 await Promise.all(Array.from({length:5},part))
 return new Blob(pieces)
}
function grammar(schema){
 // The grammar permits only the enum literals from the planner's own schema.
 const literal=s=>JSON.stringify(s)
 const rules=schema.required.map((key,i)=>{
  const vals=schema.properties[key].enum.map(v=>literal(JSON.stringify(v))).join(' | ')
  return literal((i?',':'{')+JSON.stringify(key)+':')+' ('+vals+')'
 })
 return 'root ::= '+rules.join(' ')+' "}"'
}
export async function loadQwen(file,status,signal){
 const blob=file||await download(status,signal)
 if(blob.size!==size)throw Error('需要原版 Qwen3-0.6B-Q8_0.gguf 模型文件')
 status('正在验证 Qwen3 文件…')
 const hash=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer())
 if(Array.from(new Uint8Array(hash),b=>b.toString(16).padStart(2,'0')).join('')!==digest){
   if(!file)await caches.delete('datapilot-'+digest)
   throw Error('权重校验失败。请重新加载官方模型。')
 }
 signal.throwIfAborted()
 status('正在初始化 Qwen3…')
 const {Wllama}=await import('../vendor/index.min.js')
 const llm=new Wllama({default:new URL('../vendor/wllama.wasm',import.meta.url).href})
 await llm.loadModel([blob],{n_ctx:4096,n_threads:1,n_gpu_layers:0,n_parallel:1})
 return async ([system,user,schema])=>{
   const prompt='<|im_start|>system\n'+system+'<|im_end|>\n<|im_start|>user\n'+user+' /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
   const r=await llm.createCompletion({prompt,grammar:grammar(schema),temperature:0,seed:42,max_tokens:128,stop:['<|im_end|>']})
   const data=JSON.parse(r.choices[0].text)
   for(const k of schema.required)if(!schema.properties[k].enum.includes(data[k]))throw Error('模型输出未通过校验')
   return [data,r.usage.completion_tokens]
 }
}
