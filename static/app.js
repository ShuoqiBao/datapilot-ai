'use strict'
let site=window.publicDemo
const live=window.liveEngine
const $=s=>document.querySelector(s), esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const num=(n,d=2)=>Number(n).toLocaleString('zh-CN',{maximumFractionDigits:d})
const compact=n=>Math.abs(n)>=10000?num(n/10000)+' 万':num(n)
const paths=[
'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
'M4 4h16v16H4z M4 9h16M4 14h16M10 9v11',
'M9 3h6M10 3v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M7 15h10',
'M3 11a9 9 0 1 1 2 7 M3 5v6h6 M12 7v5l4 2',
'M12 3v12M7 10l5 5 5-5M4 15v5h16v-5',
'M12 2l2.4 7.6L22 12l-7.6 2.4L12 22l-2.4-7.6L2 12l7.6-2.4Z',
'M12 20V4M5 11l7-7 7 7',
'M3 18l6-7 4 3 8-9M15 5h6v6',
'M4 19h16M5 15v-4M12 15V5M19 15V8',
'M2 12h5l3-8 4 15 3-7h5',
'M12 2l8 4v6q0 6-8 10-8-4-8-10V6z M8.5 12l2.5 2.5 5-5',
'M4 4h16v16H4z M4 9h16 M9 9v11 M14 9v11 M4 14h16']
const icon=(i,w=18)=>`<svg width="${w}" height="${w}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[i]}"/></svg>`
const tabs=['分析工作台','数据概览','评测实验室','运行记录']
const table=(heads,rows,cls='')=>`<div class="scroll"><table class="${cls}"><thead><tr>${heads.map(x=>'<th>'+esc(x)+'</th>').join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`
const tr=(cells,c='')=>`<tr class="${c}">${cells.map(x=>'<td>'+x+'</td>').join('')}</tr>`
const kpis=pairs=>'<div class="kpis">'+pairs.map(([a,b])=>`<div><small>${esc(a)}</small><strong>${esc(b)}</strong></div>`).join('')+'</div>'
const badge=(s,c='tag')=>`<span class="${c}">${esc(s)}</span>`
let suite=''
let db,tab=0,busy=false,mode='hybrid',current,historyList=[],previous,bench,filter='all',chosen='hybrid',timer,version=0
function notify(s){clearTimeout(timer);$('#toast').hidden=false;$('#toast').textContent=s;timer=setTimeout(()=>$('#toast').hidden=true,4600)}
async function api(key,body,headers={}){
 if(site)return site.api(key,body)
 if(live)return live.api(key,body)
 const r=await fetch('/api/'+key,body===undefined?{}:{method:'POST',headers:{'X-Local':'1',...headers},body:body instanceof File?body:JSON.stringify(body)})
 const data=await r.json()
 if(!r.ok)throw Error(data.error||'请求失败')
 return data
}
function status(s){
 $('#led').className=s==='就绪'?'on':''
 $('#status').textContent='本地模型 · '+s
}
function header(){
 $('#nav').innerHTML=tabs.map((t,i)=>`<button data-tab="${i}" class="${tab===i?'active':''}">${icon(i)}${t}${i===2?'<em>EVAL</em>':''}</button>`).join('')
 $('#source').innerHTML=`<button class="src" data-tab="1">${icon(11,20)}<div><b>${esc(db.name)}</b><small>${num(db.info.rows)} 行 · ${db.info.cols} 列</small></div></button>`
 $('#crumb').innerHTML=icon(tab,16)+'<span>工作空间</span><span>/</span><b>'+tabs[tab]+'</b>'
 $('#print').innerHTML=icon(4,16)+'导出 PDF'
}
function draw(i=tab){
 tab=i;header();version++
 if(i===0)work()
 if(i===1)overview()
 if(i===2)lab(version)
 if(i===3)records()
}
function suggestions(){
 const i=db.info,m=i.metrics[0],d=i.dims[0],t=i.time
 return [[7,t&&m&&'预测未来3个月的'+m],[8,m&&d&&'按'+d+'比较'+m+'排名'],[9,t&&m&&'检测'+m+'异常'],[7,m&&t&&d&&'按'+d+'拆解'+m+'环比变动'],[10,'检查数据质量']].filter(a=>a[1])
}
function work(){
 $('#page').innerHTML=`<h2 class="summary">DataPilot AI · ${site?'公开演示报告':'本地分析报告'}</h2><div class="lead"><h1>分析工作台</h1><button data-tab="1">${badge(db.demo?'模拟零售数据':db.name)}</button><small>${db.info.range?.join(' — ')||''}</small></div>
 ${site?'<p class="demo-note">快速预览使用预计算结果。<button id="goLive" class="accent">启用实时分析 ↗</button> 即可导入表格或运行 Qwen3。</p>':live?'<p class="demo-note">计算在当前浏览器内完成。<button class="accent" id="importLive">导入 CSV / Excel ↗</button></p>':''}
 <div class="prompt"><form><span class="accent">${icon(5,23)}</span><input id="q" autocomplete="off" required maxlength="240" aria-label="分析问题" placeholder="${previous?.metric?'继续提问，例如「换成'+esc(db.info.metrics.find(x=>x!==previous.metric)||previous.metric)+'呢」':'输入问题，或选择下方示例'}">
 <select id="mode" aria-label="分析方式">${[['hybrid','混合分析 · Qwen3'],['qwen','Qwen3 基线'],['rules','关键词规则']].map(([k,n])=>`<option value="${k}" ${mode===k?'selected':''}>${n}</option>`).join('')}</select><button class="send" aria-label="运行分析">${icon(6,21)}</button></form></div>
 <div class="chips">${suggestions().map(([i,q])=>`<button data-q="${esc(q)}">${icon(i,14)}${esc(q)}</button>`).join('')}</div>
 <div id="result"></div>`
 $('form').onsubmit=e=>{e.preventDefault();ask($('#q').value.trim())}
 $('#mode').onchange=e=>mode=e.target.value
 if(site){$('#mode').remove();site.tools();$('#goLive').onclick=live.open}
 else if(live){
  $('#importLive').onclick=()=>$('#file').click()
  if(!live.ready){
    $('#mode').options[0].textContent='检索 + 规则'
    $('#mode').options[1].disabled=true
  }
 }
 render()
}
async function ask(q,chosenMode=mode){
 if(!q||busy)return
 busy=true;render()
 try{
  const data=await api('ask',{q,mode:chosenMode,uid:db.uid,last:previous})
  current=data
  if(data.plan.op!=='reject')previous=data.plan
  historyList.unshift(data);historyList.length=Math.min(40,historyList.length)
  if($('#q'))$('#q').value=''
 }catch(e){notify(e.message)}
 finally{busy=false;if(tab===0)render();if(tab===3)records()}
}
function chart(r){
 const f=r.fc, vals=r.y.concat(f?.future||[]),labels=r.labels.concat(f?.dates||[])
 const W=Math.max(300,Math.floor($('#plot').clientWidth||640)),H=W>450?236:200,L=W>450?62:47,R=22,T=16,B=30
 const lo=Math.min(...vals),hi=Math.max(...vals),pad=(hi-lo||Math.abs(hi)||1)*.12
 const x=i=>L+(W-L-R)*i/Math.max(1,vals.length-1),y=n=>T+(H-T-B)*(hi+pad-n)/(hi-lo+2*pad)
 const p=i=>x(i)+','+y(vals[i]),last=r.y.length-1,limit=vals.length-1
 const path=(a,b)=>Array.from({length:b-a+1},(_,k)=>p(k+a)).join(' ')
 const ticks=Array.from({length:5},(_,i)=>{
 const v=lo-pad+(hi-lo+2*pad)*i/4
 return `<line x1="${L}" y1="${y(v)}" x2="${W-R}" y2="${y(v)}" stroke="#e4e8f3" stroke-dasharray="4 4"/><text x="${L-9}" y="${y(v)+4}" text-anchor="end">${compact(v)}</text>`
 }).join('')
 let count=Math.min(Math.max(2,Math.floor(W/92)),vals.length)
 const times=Array.from({length:count},(_,i)=>{
 const j=Math.round(i*limit/Math.max(1,count-1))
 return `<text x="${x(j)}" y="${H-4}" text-anchor="middle">${esc(labels[j])}</text>`}).join('')
 $('#plot').innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="月度曲线，下方可查看明细" fill="#77829a" font-size="11"><defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#7567ff" stop-opacity=".25"/><stop offset="100%" stop-color="#7567ff" stop-opacity=".01"/></linearGradient></defs>
 ${f?`<rect x="${x(last)}" width="${x(limit)-x(last)}" y="5" height="${H-B-5}" fill="#fff6e9"/>`:''}
 ${ticks}${times}<polygon points="${x(0)},${H-B} ${path(0,last)} ${x(last)},${H-B}" fill="url(#fade)"/>
 <polyline points="${path(0,last)}" fill="none" stroke="#6455ed" stroke-linejoin="round" stroke-width="2.6"/>
 ${f?`<polyline points="${path(last,limit)}" fill="none" stroke="#ea9035" stroke-width="2.6" stroke-dasharray="5 4"/>`:''}
 ${[...new Set([last,...(r.flags||[]),...vals.map((_,i)=>i).slice(last+1)])].map(i=>`<circle cx="${x(i)}" cy="${y(vals[i])}" r="4.6" stroke="white" stroke-width="2" fill="${r.flags?.includes(i)?'#ed5546':i>last?'#ec8d32':'#6356ed'}"/>`).join('')}
 <circle id="dot" r="4" opacity="0" fill="#242448"/></svg><div class="tip" hidden></div>`
 const box=$('#plot'),tip=$('.tip'),dot=$('#dot')
 box.onpointermove=e=>{
 const j=Math.min(limit,Math.max(0,Math.round((e.clientX-box.getBoundingClientRect().left-L)*limit/(W-L-R))))
 tip.textContent=labels[j]+' · '+num(vals[j]);tip.hidden=false
 tip.style.left=Math.max(78,Math.min(W-78,x(j)))+'px'
 dot.setAttribute('cx',x(j));dot.setAttribute('cy',y(vals[j]));dot.setAttribute('opacity',1)
 }
 box.onpointerleave=()=>{tip.hidden=true;dot.setAttribute('opacity',0)}
}
function bars(r){
 const max=Math.max(1,...r.y.map(Math.abs))
 return '<div class="bars">'+r.y.map((v,i)=>`<div class="bar"><label>${esc(r.labels[i])}</label><div><span style="width:${100*Math.abs(v)/max}%;${v<0?'background:#e77b53':''}"></span></div><b>${num(v)}</b></div>`).join('')+'</div>'
}
function trace(r){
 const p=r.plan
 const steps=[['理解问题',p.engine],['确定口径',[db.titles[p.op],p.metric,p.dim,p.filter?.join(' = ')].filter(Boolean).join(' · ')],
 [p.op==='quality'?'检查数据':'执行只读 SQL','纳入 '+num(r.n)+' 行记录'],
 [p.op==='quality'?'核对缺失总数':'复核聚合数值',p.op==='quality'?'与导入统计一致':'SQLite 与 pandas 一致']]
 if(r.fc)steps.push(['回测与选模',r.fc.origins+' 轮滚动验证 · '+r.fc.name])
 return `<div class="card"><div class="between"><h2>执行记录</h2>${badge(site?'预计算':num(r.ms)+' ms','ok')}</div>
 <ol class="trace">${steps.map(([a,b])=>`<li><b>${a}</b><p>${esc(b)}</p></li>`).join('')}</ol>
 <div class="line"></div><details><summary>${p.op==='quality'?'统计方法':'查看 SQL 与参数'}</summary><pre>${esc(r.sql)}${r.args.length?'\n'+esc(JSON.stringify(r.args)):''}</pre></details>
 ${p.raw?`<details><summary>原始模型选择 · ${p.tokens} tokens</summary><p>${esc([db.titles[p.raw.op],p.raw.metric,p.raw.dim].join(' / '))}</p>${p.examples.length?'<p>检索示例<br>'+p.examples.map(esc).join('<br>')+'</p>':''}</details>`:''}</div>`
}
function render(){
 if(tab!==0)return
 const box=$('#result')
 document.querySelectorAll('.chips button,.send').forEach(b=>b.disabled=busy)
 if(busy){box.innerHTML='<div class="card blank"><span class="spin"></span>正在本机分析数据…</div>';return}
 const r=current
 if(!r){box.innerHTML='<div class="card blank">从上方选择一个问题开始分析</div>';return}
 const f=r.fc,p=r.plan,op=p.op
 if(op==='reject'){box.innerHTML=`<div class="card"><h2>暂时无法可靠回答</h2><p>${esc(r.q)}</p><p>${esc(r.text)}</p><small>${esc(p.engine)} · 未执行查询</small></div>`;return}
 if(site)site.sync(p)
 const timeline=['trend','forecast','anomaly'].includes(op)
 const metrics=f?[['未来 '+f.future.length+' 个月合计',compact(f.future.reduce((a,b)=>a+b,0))],['选中模型',f.name],['留出期 MAE',compact(f.test[f.name])]]:
 timeline?[['最新一期',compact(r.y.at(-1))],['月度峰值',compact(Math.max(...r.y))],['有记录月份',r.y.length]]:
 ['average','total'].includes(op)?[[db.titles[op],num(r.y[0])],['有效记录',num(r.n)]]:null
 const fcTable=f?`<div class="card"><div class="between sectionTitle"><h2>模型对比</h2><small>MAE 越低越好</small></div>
 ${table(['方法','滚动验证 MAE','留出期 MAE'],Object.keys(f.scores).map(k=>tr([k+(k===f.name?' ✓':''),num(f.scores[k]),num(f.test[k])],k===f.name?'selected':'')))}
 <p class="gap">按 ${f.origins} 轮滚动验证误差选模。最后 ${f.dates.length} 个月只用于检验，从 ${esc(f.start)} 开始。未来预测使用全部历史重新训练。</p>
 <details class="gap"><summary>查看留出期预测</summary>${table(['月份','真实值','预测值'],f.holdout.map((v,j)=>tr([r.labels.at(j-f.holdout.length),num(r.y.at(j-f.holdout.length)),num(v)])))}</details></div>`:''
 box.innerHTML=`<div class="layout"><div class="stack"><div class="card">
 <div class="between"><h2 class="wrap">${esc(r.title)}</h2>${badge(op==='quality'?'已核对':'聚合已复核','ok')}</div>
 <p style="margin-top:5px">${esc(r.q)}</p>
 ${metrics?kpis(metrics):''}
 ${timeline?`<div id="plot" class="chart"></div><div class="legend"><span>历史观测</span>${f?'<span class="future">样本外预测</span>':op==='anomaly'?'红点为偏离月份':''}</div>`:metrics?'':bars(r)}
 <div class="insight"><span class="accent">${icon(5,17)}</span><p>${esc(r.text)}</p></div>
 ${timeline?`<details class="gap"><summary>查看历史月度数据</summary>${table(['月份','合计','标记'],r.labels.map((x,i)=>tr([esc(x),num(r.y[i]),r.flags?.includes(i)?'偏离':''])) )}</details>`:''}
 </div>${fcTable}</div>
 <div class="stack">${trace(r)}
 ${f?`<div class="card"><h2 class="sectionTitle">预测明细</h2>${table(['月份',p.metric],f.dates.map((d,i)=>tr([esc(d),num(f.future[i])])))}
 <p class="gap">仅为点预测，实际结果可能受季节变化、促销等因素影响。</p></div>`:''}
 <div class="card"><h3>分析范围</h3><p class="gap">单表、单一指标和一个分组维度，时间按月汇总。复核只检查计算，对问题的理解仍需确认。</p><button class="accent gap" data-tab="2">查看评测结果 →</button></div></div></div>`
 if(timeline)chart(r)
}
function overview(){
 const i=db.info
 $('#page').innerHTML=`<div class="between sectionTitle"><h1>数据概览</h1><div class="row"><button id="demo" class="btn">还原模拟数据</button><button id="upload" class="btn primary">＋ 导入表格</button></div></div>
 <div class="stack"><div class="card"><div class="between"><h2 class="wrap">${esc(db.name)}</h2>${badge(db.demo?'模拟数据 · 非企业数据':'本机内存')}</div>
 ${kpis([['行数',num(i.rows)],['列数',i.cols],['缺失单元格',num(i.missing)],['完全重复行',num(i.duplicates)]])}
 <p>CSV 或 Excel 首个工作表 · 最多 8 MB、5 万行、50 列。首行为唯一列名，日期推荐 YYYY-MM-DD。切换数据会清空本页运行记录。</p></div>
 <div class="card"><h2 class="sectionTitle">样本预览 · 前 ${i.sample.length} 行</h2>${table(i.fields,i.sample.map(row=>tr(row.map(esc))),'tablewide')}</div>
 <div class="card"><h2 class="sectionTitle">字段识别</h2>${table(['字段名','类型','缺失数','范围或示例'],i.fields.map(c=>tr([esc(c),badge(c===i.time?'月份':i.metrics.includes(c)?'数值':i.dims.includes(c)?'可分组':'其他'),i.nulls[c],esc(c===i.time?i.range.join(' — '):i.dims.includes(c)?i.values[c].slice(0,5).join('、'):'—')])))}<p class="gap">日期统一到月，分组列最多含 80 个不同类别。导入后请确认字段类型，系统不会自动填补缺失或删除重复记录。</p></div></div>`
 if(site){
   $('#demo').parentElement.innerHTML='<a class="btn primary" href="./data/retail.csv" download>下载模拟数据</a>'
   $('.card p').textContent='演示数据由 Python 程序生成，覆盖 60 个月、5 个区域、3 个渠道和 4 个品类。点击“启用实时分析”即可导入自己的 CSV 或 Excel。'
   return
 }
 $('#upload').onclick=()=>$('#file').click()
 $('#demo').onclick=()=>switchData()
}
function records(){
 $('#page').innerHTML=`<div class="between sectionTitle"><h1>运行记录</h1><button class="btn" id="clear">清空记录</button></div>
 <p class="sectionTitle">仅保留此页面最近 40 次分析，刷新后清空。选择记录可恢复当时的结果并继续追问。</p>`+
 (historyList.map((r,i)=>`<button class="card history" data-index="${i}"><div class="between"><h3 class="wrap">${esc(r.q)}</h3>${badge(site?r.plan.engine:r.plan.engine+' · '+r.ms+' ms')}</div><p>${esc(r.text)}</p></button>`).join('')||'<div class="card blank">尚无记录</div>')
 $('#clear').onclick=()=>{historyList=[];previous=current=null;records()}
}
const desc=a=>[db.titles[a[0]],a[1],a[2],a[3]?.join('='),a[4]?a[4]+'个月':''].filter(Boolean).map(esc).join(' · ')
async function lab(v){
 $('#page').innerHTML='<div class="blank">正在读取评测记录…</div>'
 try{const data=await api('benchmark'+suite);if(v!==version)return;bench=data;showLab()}catch(e){notify(e.message)}
}
function showLab(){
 const {report:b,job:j}=bench
 $('#page').innerHTML=`<div class="between sectionTitle"><div class="row"><h1>评测实验室</h1><select id="suite" aria-label="测试集" ${j.running?'disabled':''}><option value="">零售 · 开发集</option><option value="/transfer" ${suite?'selected':''}>用电 · 迁移测试</option></select></div><button class="btn primary" id="rerun" ${j.running?'disabled':''}>${j.running?'评测中 '+j.done+' / '+j.count:'重新运行评测'}</button></div>
 <p class="sectionTitle">${suite?'模拟用电表 · 在开发集之后另拟问题，保持规划逻辑不变':'模拟零售表'} · ${b?b.n+' 道自拟题 · '+(b.live?'本次浏览器运行 ':'已保存的评测 ')+esc(b.when.replace('T',' ')):'尚无结果'} ${esc(j.error)}</p>`
 if(b){
 const g=b.groups.find(x=>x.mode===chosen)
 const rows=g.rows.filter(r=>filter==='all'||!r.ok)
 $('#page').insertAdjacentHTML('beforeend',`<div class="stack"><div class="grid">${b.groups.map(x=>`<div class="card"><div class="between"><h3>${esc(x.title)}</h3>${badge(x.correct+' / '+b.n)}</div>
 <div class="score">${num(100*x.correct/b.n,1)}<small> % 计划匹配</small></div>
 <div class="meter"><span style="width:${100*x.correct/b.n}%"></span></div>
 <p>中位耗时 &nbsp; ${x.median} ms<br>输出 tokens &nbsp; ${x.tokens} &nbsp; · &nbsp; 错误接受 ${x.unsafe}</p></div>`).join('')}</div>
 <div class="card"><h3>如何看这些分数</h3><p style="margin-top:7px">每题的任务、指标、分组、筛选条件和预测期数必须全部匹配。三种方式共用字段与范围检查。评测记录执行前的计划，工作台还会拦截标准差等不支持的统计请求。只对规划阶段计时，含本地推理，输出 tokens 为整组总数。这些自拟题只涵盖两个模拟场景，结果不能代表任意新表的准确率，也不衡量预测精度。</p></div>
 <div class="card"><div class="between sectionTitle"><h2>逐题对照</h2><div class="row"><select id="group" aria-label="比较方式">${b.groups.map(x=>`<option value="${x.mode}" ${x.mode===chosen?'selected':''}>${esc(x.title)}</option>`).join('')}</select><select id="filter" aria-label="筛选结果"><option value="all">全部题目</option><option value="wrong" ${filter==='wrong'?'selected':''}>只看错误</option></select></div></div>
 ${table(['测试问题','期望计划','实际计划','判定','耗时 ms'],rows.map(r=>tr([esc(r.q),desc(r.target),desc(r.got),r.ok?badge('匹配','ok'):badge('错误','bad'),num(r.ms)])),'tablewide')}${!rows.length?'<p>该组没有错误案例</p>':''}</div></div>`)
 $('#group').onchange=e=>{chosen=e.target.value;showLab()}
 $('#filter').onchange=e=>{filter=e.target.value;showLab()}
 }
 $('#suite').onchange=e=>{suite=e.target.value;filter='all';draw(2)}
 if(site){
   $('#rerun').outerHTML='<a class="btn" href="./data/'+(suite?'transfer':'benchmark')+'.json" download>下载评测记录</a>'
   return
 }
 if(live&&!live.ready){$('#rerun').textContent='加载 Qwen3 后重跑';$('#rerun').onclick=live.open;return}
 $('#rerun').onclick=async()=>{try{bench.job=await api('evaluate'+suite,{});showLab()}catch(e){notify(e.message)}}
}
async function switchData(file){
 if(busy){notify('请等待当前分析结束');return}
 busy=true
 try{
 if(file&&file.size>8388608)throw Error('文件超过 8 MB')
 db=await (file?api('upload',file,{'X-Name':encodeURIComponent(file.name)}):api('demo',{}))
 current=previous=null;historyList=[];busy=false;draw(file?1:0)
 if(!file)await ask(suggestions()[0][1],mode)
 else notify('导入成功，确认字段后前往分析工作台')
 }catch(e){notify(e.message)}finally{busy=false}
}
document.addEventListener('click',e=>{
 const el=e.target.closest('button')
 if(!el)return
 const d=el.dataset
 if(d.tab!==undefined)draw(+d.tab)
 if(d.q)ask(d.q)
 if(d.index!==undefined&&!busy){current=historyList[+d.index];previous=current.plan.op==='reject'?null:current.plan;draw(0)}
})
$('#file').onchange=e=>{const f=e.target.files[0];if(f)switchData(f);e.target.value=''}
$('#pick').onclick=()=>$('#file').click()
$('#print').onclick=()=>window.print()
window.addEventListener('resize',()=>{if($('#plot'))chart(current)})
async function boot(){
 try{
 db=await api('state');draw()
 if(site){await ask(suggestions()[0][1],'rules');return}
 status(db.model)
 setInterval(async()=>{
 try{
 const s=await api('status');status(s.model)
 if(tab===2&&bench?.job.running){
 if(s.job.running)$('#rerun').textContent='评测中 '+s.job.done+' / '+s.job.count
 else await lab(version)
 }
 }catch{status('连接断开')}
 },1600)
 if(db.demo)await ask(suggestions()[0][1],db.model==='就绪'?'hybrid':'rules')
 }catch(e){notify(e.message)}
}
boot()
