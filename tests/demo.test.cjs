const assert = require('node:assert/strict')
const test = require('node:test')
const catalogue = require('../data/catalogue.json')
global.window = {}
global.fetch = async url => {
  assert.equal(url,'./data/catalogue.json')
  return {ok:true, json:async()=>catalogue}
}
require('../static/demo.js')
const {api} = window.publicDemo
const question = (q,last)=>api('ask',{q,last})

test('every precomputed plan can be reached from the demo',async()=>{
  await api('state')
  assert.equal(Object.keys(catalogue.results).length,553)
  for(const result of Object.values(catalogue.results)){
    const p=result.plan
    const op=({quality:'检查数据质量',rank:'按'+p.dim+'排名',change:'按'+p.dim+'拆解环比',
      trend:'月度趋势',anomaly:'异常检测',forecast:'预测'+p.horizon+'个月',total:'总和',average:'平均值'})[p.op]
    const q=(p.filter?.[1]||'')+(p.metric||'')+op
    const r=await question(q)
    assert.deepEqual(r.plan,p,q)
    assert.deepEqual(r.y,result.y)
    if(p.op==='forecast')assert.equal(r.fc.future.length,p.horizon)
  }
})
test('bilingual questions, context, refusal and filtering',async()=>{
  await api('state')
  for(const q of ['按地区比较销售额排名','Rank sales by region']){
    const prev=await question(q)
    const next=await question('What about profit?',prev.plan)
    assert.equal(next.plan.dim,'区域')
    assert.equal(next.plan.metric,'利润')
  }
  for(const q of ['销量的标准差是多少','预测未来12个月的利润','去年销售额多少','未知问题']){
    assert.equal((await question(q)).plan.op,'reject')
  }
  const r=await question('华东销售额合计')
  assert.equal(r.y[0].toFixed(2),'11524374.55')
})
