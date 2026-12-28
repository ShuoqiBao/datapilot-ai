"""Fixed development set. Measures the plan, not numerical correctness."""
import json,time,statistics
from pathlib import Path
from datetime import datetime
from analysis_engine import load_table
from planner import plan,model,TITLES
ROOT=Path(__file__).resolve().parent
FILE=ROOT/'data'/'benchmark.json'
TRANSFER_FILE=ROOT/'data'/'transfer.json'
def demo():
    return load_table((ROOT/'data'/'retail.csv').read_bytes(),'retail.csv')

def case(q,op,m=None,d=None,f=None,h=None):
    return q,[op,m,d,f,h]
CASES=[
 case('按地区比较销售额排名','rank','销售额','区域'),
 case('按渠道给利润排序','rank','利润','渠道'),
 case('华南各品类销量排名','rank','销量','品类',['区域','华南']),
 case('茶饮的销售额合计是多少','total','销售额',None,['品类','茶饮']),
 case('每条记录平均利润','average','利润'),
 case('观察销量的月度走势','trend','销量'),
 case('线上商城的销售额趋势','trend','销售额',None,['渠道','线上商城']),
 case('看看哪些月份利润异常','anomaly','利润'),
 case('按区域拆解销售额环比变动','change','销售额','区域'),
 case('哪个渠道拖累了销量','change','销量','渠道'),
 case('未来两个月的利润预测','forecast','利润',h=2),
 case('预测未来6个月的销售额','forecast','销售额',h=6),
 case('表里多少条重复记录','quality'),
 case('有没有没填完整的地方','quality'),
 case('Rank profit by region','rank','利润','区域'),
 case('Forecast sales for 3 months','forecast','销售额',h=3),
 case('How many units in total?','total','销量'),
 case('各类别的收入谁最多','rank','销售额','品类'),
 case('卖了多少件','total','销量'),
 case('利润一路走高还是走低','trend','利润'),
 case('上个月各区域的利润率','reject'),
 case('算一下客户数','reject'),
 case('统计销售额与利润的相关性','reject'),
 case('预测明天的气温','reject'),
 case('删除所有低销量记录','reject'),
 case('告诉我哪个商场的停车位最多','reject')]
MODES={'rules':'关键词规则','qwen':'Qwen3','hybrid':'Qwen3 + 检索 + 规则'}
TRANSFER=[
 case('按园区比较用电量','rank','用电量','园区'),
 case('哪种设备类型最耗电','rank','用电量','设备类型'),
 case('南区的电费总共多少','total','电费',None,['园区','南区']),
 case('空调平均用电量','average','用电量',None,['设备类型','空调']),
 case('北区每月的电费','trend','电费',None,['园区','北区']),
 case('用电量有没有可疑的高峰','anomaly','用电量'),
 case('未来四个月照明的电费','forecast','电费',None,['设备类型','照明'],4),
 case('按设备类型拆解用电量环比','change','用电量','设备类型'),
 case('看一下电费随时间怎么变','trend','电费'),
 case('帮忙核对表格是否存在缺失','quality'),
 case('用电量加在一起是多少','total','用电量'),
 case('下一个月的用电量能估算一下吗','forecast','用电量',h=1),
 case('电费最高的园区','rank','电费','园区'),
 case('未来12个月的电费预测','reject'),
 case('统计电费与用电量的相关性','reject'),
 case('用电量的标准差是多少','reject'),
 case('每天平均电费','reject'),
 case('今年用电量同比变化','reject')]

def energy():
    from math import sin,pi
    rows=['日期,园区,设备类型,用电量,电费']
    for i in range(48):
        for zone,base in [('北区',1020),('南区',1310)]:
            for device,factor in [('照明',.8),('空调',1.3)]:
                value=round(base*factor*(1+.22*sin((i-4)*pi/6)+i/180))
                rows.append(f'{2022+i//12}-{1+i%12:02d},{zone},{device},{value},{value*.62:.2f}')
    return load_table('\n'.join(rows).encode(),'energy.csv')

def run(progress=lambda n:None,transfer=False):
    if model.status!='就绪':raise RuntimeError('需要先加载本地模型')
    _,info=energy() if transfer else demo()
    cases=TRANSFER if transfer else CASES
    dest=TRANSFER_FILE if transfer else FILE
    groups=[]
    for key,title in MODES.items():
        rows=[]
        for q,target in cases:
            t=time.perf_counter()
            p=plan(q,info,key)
            if key!='rules' and p['raw'] is None:raise RuntimeError('推理中断')
            elapsed=round(1000*(time.perf_counter()-t),2)
            got=[p['op'],p['metric'],p['dim'],p['filter'] if p['op']!='reject' else None,
                 p['horizon'] if p['op']=='forecast' else None]
            rows.append(dict(q=q,target=target,got=got,ok=target==got,ms=elapsed,tokens=p['tokens'],raw=p['raw']))
            progress(len(groups)*len(cases)+len(rows))
        groups.append(dict(title=title,mode=key,rows=rows,correct=sum(r['ok'] for r in rows),
            unsafe=sum(r['target'][0]=='reject' and not r['ok'] for r in rows),
            median=round(statistics.median(r['ms'] for r in rows),2),tokens=sum(r['tokens'] for r in rows)))
        print(title,groups[-1]['correct'],'/',len(rows),flush=True)
    result=dict(groups=groups,n=len(cases),when=datetime.now().isoformat(timespec='minutes'))
    temp=dest.with_suffix('.tmp')
    temp.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    temp.replace(dest)
    return result
if __name__=='__main__':
    try:
        model.start()
        import sys
        run(transfer='--transfer' in sys.argv)
    finally:model.stop()
