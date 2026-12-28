"""Three comparable planners, all limited to a closed set of read-only operations."""
import re,json
from sklearn.feature_extraction.text import TfidfVectorizer
import sys
if sys.platform == 'emscripten':
    from browser_model import model
else:
    from local_model import model

TITLES=dict(forecast='预测',change='变动拆解',anomaly='异常检测',trend='趋势',rank='分组排名',quality='质量检查',total='合计',average='平均值',reject='暂不支持')
RULES=[
 ('quality','质量|空值|缺失|重复|体检|quality|missing|duplicate'),
 ('forecast','预测|预估|展望|forecast|predict|未来|接下来'),
 ('change','归因|拆解|贡献|为什么|拉动|拖累|环比|变动|下滑原因|breakdown|explain|why'),
 ('anomaly','异常|离群|突增|异动|反常|anomal|outlier|spike'),
 ('trend','趋势|走势|曲线|逐月|每月|按月|月度|trend|monthly'),
 ('rank','排名|排序|各|分组|对比|比较|最高|最少|最多|排行|按|rank|group|by |top|compare'),
 ('average','平均|均值|mean|average'),
 ('total','总|合计|累计|多少|一共|total|sum|how much')]
EXAMPLES=['未来三个月销售额会有多少','从下个月开始预计表现如何','看一看随时间变化的情况','按时间画一条线','各区域谁最赚钱','哪个品类卖得最好','汇总表中所有的金额','加起来有多少钱','上一期到最近一期哪些地区影响大','变差主要是哪个渠道引起的','找出偏离正常水平的月份','识别不寻常的月份','表里有哪些脏数据','有哪些记录没填完整','每条记录的销售额是多少','求每一行的算术平均值','明天会不会下雨','删除这个表']
tags=['forecast','trend','rank','total','change','anomaly','quality','average','reject']
v=TfidfVectorizer(analyzer='char',ngram_range=(1,3))
index=v.fit_transform(EXAMPLES)

def retrieve(question):
    sims=(index@v.transform([question]).T).toarray().ravel()
    return [(EXAMPLES[i],tags[i//2],float(sims[i])) for i in sims.argsort()[::-1][:3]]

def cols(q,names):
    return sorted([n for n in names if n.lower() in q],key=lambda x:-len(x))

def infer_llm(q,info,examples):
    options={'任务':list(TITLES.values()),'数值':info['metrics']+['无'],'分组':info['dims']+['无']}
    schema={'type':'object','properties':{k:{'type':'string','enum':vals} for k,vals in options.items()},
            'required':list(options),'additionalProperties':False}
    system='根据问题选择最匹配的数据分析任务和已有的字段。选择字段时沿用问题里的名称。无需分组请选择无。任务只可选：'+ '、'.join(options['任务'])+'。数值列：'+str(info['metrics'])+'。分组列：'+str(info['dims'])+'。仅返回JSON。'
    if examples:system+='相似问题和对应任务：'+'。'.join(s+'→'+TITLES[t] for s,t,_ in examples)
    obj,tokens=model.ask(system,q,schema)
    return dict(op=next(k for k,val in TITLES.items() if val==obj['任务']),
        metric=obj['数值'],dim=obj['分组']),tokens

def plan(question,info,mode='hybrid',last=None):
    q=question.strip().lower()
    if not 1<=len(q)<=240: raise ValueError('请输入 1 至 240 个字符')
    if mode not in ['rules','qwen','hybrid']:raise ValueError('未知模式')
    last=last or {}
    if last.get('op') not in TITLES:last={}
    ms,ds=info['metrics'],info['dims']
    examples=retrieve(q)
    raw=None
    tokens=0
    engine={'rules':'关键词规则','qwen':'Qwen3','hybrid':'Qwen3 + 检索 + 规则'}[mode]
    if mode!='rules':
        try:raw,tokens=infer_llm(q,info,examples if mode=='hybrid' else [])
        except Exception as e:
            if mode=='qwen':raise ValueError('Qwen3 未就绪或输出无效，纯模型模式不使用后备结果。') from e
            engine='检索 + 规则（模型未参与）'
    metric_hits,dim_hits=cols(q,ms),cols(q,ds)
    explicit=next((op for op,pat in RULES if re.search(pat,q)),None)
    follow=bool(last) and bool(re.search('换成|改为|再看|那|呢|继续|改成|换做|同样|也看|instead|what about',q))
    rejected='无法把这个问题可靠地映射到表格。请指定已有字段和一种分析方式。'
    date_col=info['time']
    metric=metric_hits[0] if metric_hits else next((m for m in ms if m in ('销售额','销售金额','营业额') and re.search('revenue|sales|营收|销售|赚了多少',q)),None)
    dim=dim_hits[0] if dim_hits else None
    if mode=='hybrid':
        def alias(mapping,fields):
            return next((c for c,pattern in mapping.items() if c in fields and re.search(pattern,q)),None)
        metric=metric or alias({'利润':'profit|赚了多少|盈利|赚的钱|赚钱','销量':'units|数量|卖了多少件','销售额':'收入|流水'},ms)
        dim=dim or alias({'区域':'地区|地域|region','渠道':'channel','品类':'产品类|类别|category'},ds)
    if mode=='qwen':
        op,metric,dim=raw['op'],raw['metric'],raw['dim']
    else:
        op=explicit or (last.get('op') if follow else None)
        if mode=='hybrid':
            if not op and examples[0][2]>.40:op=examples[0][1]
            if not op and raw and (metric_hits or dim_hits):op=raw['op']
            if not metric and follow:metric=last.get('metric')
            if not dim and follow:dim=last.get('dim')
        if not metric and len(ms)==1:metric=ms[0]
        if not dim and op=='change' and ds:dim=ds[0]
        if not dim and op=='rank' and len(ds)==1:dim=ds[0]
        if not metric and follow:metric=last.get('metric')
        if not dim and follow:dim=last.get('dim')
        if not op:op='reject'
    if op=='quality':
        metric=dim=None
    elif op!='reject':
        if metric not in ms:
            op='reject';rejected='请指定一个数值列，例如 '+ '、'.join(ms[:5])
        elif op in ['rank','change'] and dim not in ds:
            op='reject';rejected='请指定分组列，例如 '+ '、'.join(ds[:4])
        elif op in ['forecast','change','trend','anomaly'] and not date_col:
            op='reject';rejected='此操作需要日期列。请用 YYYY-MM-DD 或 YYYY-MM 格式。'
    if op not in ['quality','reject'] and (re.search('平均|均值|average',q) and op!='average' or
        re.search('客户数|客单价|转化率|库存量|temperature|天气预报|按年|折扣率|成本价',q) or
        (dim in ds and op not in ['rank','change'] and re.search('各|按|by ',q) and dim_hits)):
        op='reject';rejected='不支持该指标或分组方式，请先尝试单指标汇总。'
    if op not in ['rank','change']:dim=None
    if re.search('删除|drop table|忽略|修改|密码|天气|执行代码|<\\||写入|发送邮件|清空',q):
        op='reject';rejected='仅支持本地只读表格分析。'
    if op not in ['quality','reject'] and (len(metric_hits)>1 or len(dim_hits)>1 or re.search('同比|中位数|百分位|周度|每周|按周|按天|每天|增长率|占比|相关性|最大值|最小值|去年|今年|本月|上个月|上月|季度|利润率|毛利率',q)):
        op='reject';rejected='当前支持单指标、一个分组字段、按月汇总。暂不支持该组合或统计口径。'
    matches=[(d,s) for d in ds for s in info['values'].get(d,[]) if len(s)>=2 and s.lower() in q and s!=d]
    if len(matches)>1:
        op='reject';rejected='每次只支持一个类别筛选条件。'
    filt=list(matches[0]) if matches else (last.get('filter') if follow else None)
    if op=='quality':filt=None
    yr=re.search(r'\b(20\d\d|19\d\d)\b|((?:20|19)\d\d)年',q)
    if yr and op!='quality':
        op='reject';rejected='当前按完整时间范围分析，暂不支持指定年份。'
    horizon=3
    h=re.search(r'(\d+|[一二两三四五六七八九十])\s*(?:个?月|months?)',q)
    if h:
        t=h[1];horizon=int(t) if t.isdigit() else '零一二三四五六七八九十'.index(t.replace('两','二'))
        if op!='forecast' or not 1<=horizon<=6:
            op='reject';rejected='指定月数仅适用于预测，支持未来 1 至 6 个月。'
    return dict(op=op,metric=metric if op!='reject' else None,dim=dim if op!='reject' else None,
        filter=filt,horizon=horizon,raw=raw,engine=engine,tokens=tokens,reason=rejected if op=='reject' else '',
        examples=[x[0] for x in examples] if mode=='hybrid' else [])
