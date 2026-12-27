'use strict'
// Static Pages edition. Only known plans are looked up. Questions stay in this tab.
window.publicDemo = (() => {
 let catalogue
 async function read(file){
   const response=await fetch('./data/'+file+'.json')
   if(!response.ok)throw Error('未能加载示例文件，请刷新页面重试。')
   return response.json()
 }
 function lookup(q,last){
   const input=q.toLowerCase().trim()
   const refuse=(text='请明确输入一个指标和一种分析方式，或使用下方的选项。')=>({
     q,text,plan:{op:'reject',engine:'公开演示 · 规则匹配'}
   })
   if(/删除|修改|标准差|中位数|方差|相关|同比|按年|按天|上月|去年|今年|本月|季度|利润率|占比|百分比|增长率|成本|客户|订单|库存|温度|天气|气温|每天|每周|按周|最近|20\d\d|median|variance|percentile|standard deviation/.test(input)){
      return refuse('演示版支持全时段汇总、分组排名、月度趋势、异常、环比拆解与未来 1–6 个月的预测。')
   }
   const follow=last?.metric && /换成|改为|换做|改成|继续|呢|what about|instead/.test(input)
   const metrics=[['销售额',/销售额|收入|营收|revenue|sales/],['销量',/销量|卖了多少件|units/],['利润',/利润|盈利|profit/]].filter(x=>x[1].test(input))
   const dims=[['区域',/地区|区域|region/],['渠道',/渠道|channel/],['品类',/品类|类别|category/]].filter(x=>x[1].test(input.replace('合作渠道','')))
   const hits=Object.entries(catalogue.state.info.values).flatMap(([field,values])=>values.filter(x=>input.includes(x)).map(x=>[field,x]))
   if(metrics.length>1||dims.length>1||hits.length>1)return refuse('请一次选择一个指标、一个分组维度和最多一个类别筛选。')
   const m=metrics[0]?.[0]||(follow?last.metric:'')
   const category=hits[0]?.[1]||(follow?last.filter?.[1]:'')||''
   const d=dims[0]?.[0]||(follow?last.dim:'')||''
   const task=[
    ['quality',/数据质量|缺失|重复|空值|quality/],
    ['forecast',/预测|未来|forecast|predict/],
    ['change',/环比|变动|拆解|拖累|拉动|贡献|breakdown/],
    ['anomaly',/异常|离群|异动|anomal|outlier/],
    ['trend',/走势|趋势|逐月|每月|月度|走高|走低|trend|monthly/],
    ['average',/平均|均值|average|mean/],
    ['rank',/排名|比较|对比|排序|排行|最高|最低|各|按|rank|by |compare/],
    ['total',/总|合计|累计|多少|一共|sum|total/]
   ].find(x=>x[1].test(input))?.[0]||(follow?last.op:null)
   if(!task)return refuse()
   if(task==='quality')return {...catalogue.results['quality||||'],q}
   if(!m)return refuse('请指定销售额、销量或利润。')
   const grouped=['change','rank'].includes(task)
   if(grouped&&!d)return refuse('请指定按区域、渠道或品类分组。')
   if(!grouped&&d)return refuse('当前分组只支持排名和环比拆解。')
   const period=input.match(/(\d+|[一二两三四五六七八九十]+)\s*(?:个?月|months?)/)
   let h=follow&&last.op==='forecast'?last.horizon:3
   if(period){
     const val=period[1].replace('两','二')
     h=Number(val)||'零一二三四五六七八九十'.indexOf(val)
     if(task!=='forecast'||h<1||h>6||(!Number(val)&&val.length>1))return refuse('预测期只支持 1–6 个月。')
   }
   const key=[task,m,grouped?d:'',category,task==='forecast'?h:''].join('|')
   const r=catalogue.results[key]
   if(!r)return refuse('此组合没有演示结果。筛选字段与分组字段应不同。')
   return {...r,q}
 }
 async function api(key,body){
   if(key==='state'){catalogue=await read('catalogue');return catalogue.state}
   if(key==='ask')return lookup(body.q,body.last)
   if(key==='benchmark'||key==='benchmark/transfer')return {job:{running:false},report:await read(key.endsWith('transfer')?'transfer':'benchmark')}
   throw Error('此功能在本地完整版中提供。')
 }
 function tools(){
   const bar=document.createElement('div')
   bar.className='tools'
   const list=(title,items)=>'<select aria-label="'+title+'">'+items.map(k=>'<option>'+k+'</option>').join('')+'</select>'
   bar.innerHTML='<label>组合分析</label>'+list('选择指标',['销售额','利润','销量'])+
     list('筛选类别',['全部数据',...Object.values(catalogue.state.info.values).flat()])+
     list('分析任务',['预测3个月','预测1个月','预测2个月','预测4个月','预测5个月','预测6个月','月度趋势','异常检测','按区域排名','按渠道排名','按品类排名','按区域拆解环比','按渠道拆解环比','按品类拆解环比','总和','平均值'])+
     '<button class="btn primary">分析</button><small>单指标 · 单条件筛选</small>'
   document.querySelector('.chips').after(bar)
   const [m,filter,op]=bar.querySelectorAll('select')
   bar.querySelector('button').onclick=()=>{
      const cond=filter.selectedIndex?filter.value:''
      const q=op.value.startsWith('预测')?op.value+'的'+cond+m.value:cond+m.value+op.value
      ask(q)
   }
 }
 function sync(p){
   if(!p?.metric)return
   const [m,filter,op]=document.querySelectorAll('.tools select')
   m.value=p.metric
   filter.value=p.filter?.[1]||'全部数据'
   op.value=({rank:'按'+p.dim+'排名',change:'按'+p.dim+'拆解环比',trend:'月度趋势',anomaly:'异常检测',
              forecast:'预测'+p.horizon+'个月',total:'总和',average:'平均值'})[p.op]
 }
 return {api,tools,sync}
})()
