'use strict'
window.liveEngine=(()=>{
 const get=s=>document.querySelector(s)
 const job={running:false,count:0,done:0,error:''},reports={}
 let worker,answer,controller,active=false,pending=false,loading=false
 const stage=text=>{get('#stage').textContent=text}
 function refresh(){
  get('#edition').textContent=answer?'Qwen3 · 实时':active?'Python · 实时':'快速预览'
  get('#device').textContent=answer?'设备端推理 · 0.6B':active?'规则分析 · 未加载模型':'预计算结果 · 无实时推理'
  get('#activate').textContent=loading?'载入中…':answer?'模型已就绪':active?'加载 Qwen3':'启用实时分析'
  get('#resetLive').hidden=!active
  get('#pythonOnly').textContent=active?'实时计算已启用':'启动实时计算'
  get('#withModel').textContent=answer?'Qwen3 已启用':'加载 Qwen3'
  get('#pythonOnly').disabled=loading||active
  get('#withModel').disabled=get('#chooseWeights').disabled=loading||!!answer
  get('#cancelLoad').hidden=!controller
 }
 function request(key,body,bytes){
  if(pending)return Promise.reject(Error('引擎正在计算，请稍后再试。'))
  pending=true
  if(!worker)worker=new Worker('./static/engine.js')
  return new Promise((resolve,reject)=>{
   worker.onerror=()=>{pending=false;reject(Error('浏览器计算线程异常，请刷新重试。'))}
   worker.onmessage=async({data:d})=>{
    if(d.type==='stage')stage(d.s)
    if(d.type==='progress'){
      job.done=d.n
      const el=get('#rerun')
      if(el)el.textContent='评测中 '+job.done+' / '+job.count
    }
    if(d.type==='infer'){
     try{worker.postMessage({type:'answer',answer:await answer(d.request)})}
     catch{worker.postMessage({type:'answer',error:'Qwen3 推理失败，请尝试简化问题或切换规则模式。'})}
    }
    if(d.type==='result'){
     pending=false
     if(d.result.error)reject(Error(d.result.error))
     else resolve(d.result)
    }
   }
   worker.postMessage({key,body,bytes,hasModel:!!answer},bytes?[bytes]:[])
  })
 }
 async function start(wantModel,file){
  if(loading||busy||job.running){stage('请等待当前任务完成');return}
  loading=true;refresh()
  try{
   if(!active){
    stage('正在加载 Python…')
    const state=await request('state')
    db=state;site=null;active=true;current=previous=null;historyList=[];mode='hybrid'
    get('#pick').hidden=false
    refresh();draw(0)
    await ask('预测未来3个月的销售额','rules')
   }
   if(wantModel){
    controller=new AbortController()
    refresh();stage('正在准备模型…')
    const {loadQwen}=await import('./qwen.js')
    const signal=controller.signal
    answer=await loadQwen(file,stage,signal)
    mode='hybrid';refresh()
    draw(0)
    stage('正在运行第一条 Qwen3 分析…')
    if(db.demo)await ask('预测未来3个月的销售额')
   }
   stage('已就绪。可在分析工作台提问，或从数据概览导入表格。')
   get('#runtime').close()
   notify(answer?'Qwen3 已加载 · 问题和表格保留在本机':'实时计算已开启 · 现在可导入表格')
  }catch(e){
   controller?.abort()
   if(!active){worker?.terminate();worker=null}
   stage(e.name==='AbortError'?'加载已取消。':(active?'模型加载失败，实时计算仍可用。可重试或选择本机模型。':'分析引擎加载失败，请检查网络后重试。')+String(e.message).slice(-140))
   if(!get('#runtime').open)notify('请打开实时分析设置，查看加载状态。')
  }finally{controller=null;loading=false;refresh()}
 }
 async function api(key,body){
   if(key.startsWith('benchmark')){
     const report=reports[key]||(await window.publicDemo.api(key)).report
     return {job,report}
   }
   if(key.startsWith('evaluate')){
     if(!answer){get('#runtime').showModal();throw Error('请先加载 Qwen3')}
     if(job.running||pending)throw Error('请等待当前任务完成')
     Object.assign(job,{running:true,count:key.includes('transfer')?54:78,done:0,error:''})
     request(key).then(result=>{reports[key.replace('evaluate','benchmark')]=result})
       .catch(e=>{job.error='未完成 · '+e.message})
       .finally(()=>{job.running=false;if(tab===2)draw(2)})
     return job
   }
   if(key==='upload')return request(key,{name:body.name},await body.arrayBuffer())
   return request(key,body)
 }
 get('#activate').onclick=()=>get('#runtime').showModal()
 get('#closeLive').onclick=()=>get('#runtime').close()
 get('#resetLive').onclick=()=>location.reload()
 get('#pythonOnly').onclick=()=>start(false)
 get('#withModel').onclick=()=>start(true)
 get('#chooseWeights').onclick=()=>get('#weights').click()
 get('#weights').onchange=e=>{const file=e.target.files[0];e.target.value='';if(file)start(true,file)}
 get('#cancelLoad').onclick=()=>controller?.abort()
 return {api,get ready(){return !!answer},open:()=>get('#runtime').showModal()}
})()
