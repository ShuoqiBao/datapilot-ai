'use strict'
const root=new URL('../',self.location.href)
const asset=path=>new URL(path,root).href
let py,respond
self.hasModel=false
self.progress=n=>postMessage({type:'progress',n})
self.infer=data=>new Promise((resolve,reject)=>{
  respond={resolve,reject}
  postMessage({type:'infer',request:JSON.parse(data)})
})
async function init(){
  const indexURL=asset('vendor/')
  importScripts(indexURL+'pyodide.js')
  const stage=s=>postMessage({type:'stage',s})
  stage('正在启动浏览器 Python…')
  py=await loadPyodide({indexURL})
  stage('正在载入 pandas、SQLite 和机器学习库…')
  const files=['planner.py','analysis_engine.py','benchmark.py','browser_model.py','browser_backend.py','data/retail.csv']
  py.FS.mkdirTree('/home/pyodide/data')
  const install=async file=>{
    const r=await fetch(asset(file))
    if(!r.ok)throw Error('无法下载 '+file)
    py.FS.writeFile('/home/pyodide/'+file,new Uint8Array(await r.arrayBuffer()))
  }
  await Promise.all([...files.map(install),py.loadPackage(['pandas','sqlite3','scikit-learn',
   ...['openpyxl-3.1.5-py2.py3-none-any.whl','et_xmlfile-2.0.0-py3-none-any.whl','defusedxml-0.7.1-py2.py3-none-any.whl'].map(x=>indexURL+x)])])
  stage('正在初始化分析引擎…')
  await py.runPythonAsync('from browser_backend import dispatch')
}
self.onmessage=async({data})=>{
 if(data.type==='answer'){
   if(data.error)respond.reject(Error(data.error))
   else respond.resolve(JSON.stringify(data.answer))
   return
 }
 try{
   if(!py)await init()
   self.hasModel=data.hasModel
   if(data.bytes)py.FS.writeFile('incoming',new Uint8Array(data.bytes))
   py.globals.set('payload',JSON.stringify({key:data.key,body:data.body}))
   const result=JSON.parse(await py.runPythonAsync('await dispatch(payload)'))
   postMessage({type:'result',result})
 }catch(e){postMessage({type:'result',result:{error:String(e).slice(-420)}})}
}
