"""Allowlisted SQL plus independent pandas checks and time-ordered forecasting."""
from io import BytesIO
import math,re,sqlite3,zipfile,csv
from contextlib import closing
from statistics import fmean
from itertools import islice
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from planner import TITLES

def load_table(raw,filename):
    if len(raw)>8*1024*1024:raise ValueError('文件请控制在 8 MB 以内')
    if filename.lower().endswith('.xlsx'):
        import openpyxl
        with zipfile.ZipFile(BytesIO(raw)) as arc:
            if len(arc.infolist())>600 or sum(i.file_size for i in arc.infolist())>50000000:
                raise ValueError('工作簿过大，请另存为小型单表 CSV')
        wb=openpyxl.load_workbook(BytesIO(raw),read_only=True,data_only=True,keep_links=False)
        try:
            ws=wb.worksheets[0]
            if (ws.max_column or 0)>50 or (ws.max_row or 0)>50001:raise ValueError('首个工作表超过限制')
            rows=list(islice(ws.values,50002))
            if not rows or any(c is None for c in rows[0]):raise ValueError('请提供完整标题行')
            df=pd.DataFrame(rows[1:],columns=rows[0])
        finally:wb.close()
    elif filename.lower().endswith('.csv'):
        try:txt=raw.decode('utf-8-sig')
        except UnicodeError:txt=raw.decode('gb18030')
        if not txt.strip():raise ValueError('表格为空')
        fields=next(csv.reader([txt.splitlines()[0]]))
        if len(fields)>50 or len(set(fields))!=len(fields) or not all(fields):
            raise ValueError('请检查标题行，列名应唯一且不为空，最多 50 列')
        df=pd.read_csv(BytesIO(txt.encode()),nrows=50001)
        if not isinstance(df.index,pd.RangeIndex):raise ValueError('数据与标题列数不一致')
    else:raise ValueError('请选择 CSV 或 XLSX 文件')
    if not 0<len(df)<=50000 or not 1<=len(df.columns)<=50:raise ValueError('支持 1–50000 行、最多 50 列')
    df.columns=[str(c).strip() for c in df.columns]
    if len(set(c.casefold() for c in df.columns))!=len(df.columns) or any(
        not c or len(c)>48 or any(ord(ch)<32 for ch in c) or '<|' in c for c in df.columns):
        raise ValueError('列名重复或格式不受支持，请使用 1–48 字符的简短列名')
    duplicates=int(df.duplicated().sum())
    metrics=[];dims=[];values={};time_col=None
    for c in df:
        col=df[c]
        s=col.dropna().astype(str)
        if len(s) and not time_col and (s.str.match(r'^\d{4}[-/]\d{1,2}([-/]\d{1,2})?( |T|$)').all() or
                                    re.fullmatch('date|日期|时间|月份|month|datum',c,re.I)):
            dt=pd.to_datetime(col,format='mixed',errors='coerce')
            if pd.api.types.is_datetime64_any_dtype(dt) and dt.notna().sum()==len(s) and not pd.api.types.is_numeric_dtype(col):
                time_col=c;df[c]=dt.dt.strftime('%Y-%m').where(dt.notna(),None);continue
        num=pd.to_numeric(col,errors='coerce').replace([np.inf,-np.inf],np.nan)
        if len(s) and num.count()==len(s) and not re.search(r'(^id$|_id$|编号$|编码$)',c,re.I):
            df[c]=num.astype(float);metrics.append(c)
        else:
            df[c]=col.map(lambda v: None if pd.isna(v) else str(v).strip())
            if 0<df[c].nunique()<=80:
                dims.append(c);values[c]=list(df[c].dropna().unique())
    info=dict(rows=len(df),cols=len(df.columns),metrics=metrics,dims=dims,time=time_col,values=values,
              duplicates=duplicates,
              missing=int(df.isna().sum().sum()),nulls={k:int(v) for k,v in df.isna().sum().items()},
              fields=list(df.columns),sample=df.head(8).astype(object).where(df.head(8).notna(),'—').values.tolist())
    if time_col:info['range']=[df[time_col].dropna().min(),df[time_col].dropna().max()]
    return df,info

def ident(field):
    return '"'+field.replace('"','""')+'"'

def query(df,info,p):
    op,m,d=p['op'],p['metric'],p['dim']
    if op=='quality':
        na=[int(df[c].isna().sum()) for c in df]
        if sum(na)!=info['missing']:raise ValueError('缺失数复核未通过')
        return list(df.columns),na,'逐列统计空值，按导入前的完整行计算重复项',len(df),[]
    t=info['time']
    if m not in info['metrics']:raise ValueError('数值列不存在')
    if op in ('rank','change') and d not in info['dims']:raise ValueError('分组列不存在')
    filters=[ident(m)+' IS NOT NULL'];args=[]
    sub=df.dropna(subset=[m])
    if p.get('filter'):
        k,v=p['filter']
        if k not in info['dims'] or v not in info['values'][k]:raise ValueError('无效筛选条件')
        filters.append(ident(k)+' = ?');args.append(v)
        sub=sub[sub[k]==v]
    group=[d] if op=='rank' else ([t,d] if op=='change' else ([t] if op in ('trend','forecast','anomaly') else []))
    for col in group:
        filters.append(ident(col)+' IS NOT NULL')
        sub=sub.dropna(subset=[col])
    if not len(sub):raise ValueError('筛选后没有有效数据')
    agg='AVG' if op=='average' else 'SUM'
    names=', '.join(map(ident,group))
    sql='SELECT '+(names+', ' if names else '')+agg+'('+ident(m)+') AS result\nFROM records\nWHERE '+' AND '.join(filters)
    if group:sql+='\nGROUP BY '+names+'\nORDER BY '+names
    with closing(sqlite3.connect(':memory:')) as con:
        df.to_sql('records',con,index=False)
        result=con.execute(sql,args).fetchall()
    # Pandas is a separate arithmetic implementation over the same filtered rows.
    if group:
        reference=sub.groupby(group,sort=True)[m].sum().reset_index().values.tolist()
    else:reference=[[sub[m].mean() if op=='average' else sub[m].sum()]]
    if len(result)!=len(reference) or not all(list(a[:-1])==b[:-1] and math.isfinite(a[-1]) and
         math.isclose(a[-1],b[-1],rel_tol=1e-9,abs_tol=1e-6) for a,b in zip(result,reference)):
        raise ValueError('SQL 与 pandas 计算不一致，已暂停展示')
    if op=='change':
        table=sub.pivot_table(index=t,columns=d,values=m,aggfunc='sum',fill_value=0)
        if len(table)<2 or pd.Period(table.index[-1],'M')-1!=pd.Period(table.index[-2],'M'):
            raise ValueError('拆解需要最后两个月份连续')
        diff=table.iloc[-1]-table.iloc[-2]
        order=diff.abs().sort_values(ascending=False).index
        return list(order),diff.loc[order].tolist(),sql,len(sub),args
    if op=='rank':result=sorted(result,key=lambda r:-r[-1])
    labels=[r[0] for r in result] if group else [m]
    return labels,[r[-1] for r in result],sql,len(sub),args

def candidates(values,h):
    # Recursive regressions see only the prefix available at the forecast origin.
    def x(hist):
        return [hist[-1],hist[-2],hist[-3],hist[-12],fmean(hist[-3:]),fmean(hist[-6:]),len(hist)]
    xs=[x(values[:i]) for i in range(12,len(values))]
    preds={'上期持平':[values[-1]]*h,'去年同期':values[-12:][:h]}
    for name,model in [('岭回归',make_pipeline(StandardScaler(),Ridge(alpha=2.))),
                       ('随机森林',RandomForestRegressor(n_estimators=40,min_samples_leaf=2,random_state=17,n_jobs=1))]:
        model.fit(xs,values[12:])
        hist=values.copy()
        for _ in range(h):
            pred=float(model.predict([x(hist)])[0])
            hist.append(max(0.,pred) if min(values)>=0 else pred)
        preds[name]=hist[-h:]
    return preds

def forecast(labels,y,h):
    if len(y)<30+h or len(y)>240:raise ValueError(f'预测 {h} 个月需要 {30+h}–240 个连续月度记录。可以先查看趋势。')
    months=pd.period_range(labels[0],labels[-1],freq='M')
    if list(map(str,months))!=labels:raise ValueError('月份不连续，暂不自动补零。请先补全再预测。')
    # Separate model selection and a final chronological check. No overlapping test targets.
    dev=len(y)-h
    origins=list(range(max(20,dev-h*8),dev-h+1,h))
    errors={}
    for origin in origins:
        for name,preds in candidates(y[:origin],h).items():
            errors.setdefault(name,[]).extend(abs(a-b) for a,b in zip(y[origin:origin+h],preds))
    scores={k:fmean(v) for k,v in errors.items()}
    name=min(scores,key=scores.get)
    report=candidates(y[:dev],h)
    test={k:fmean(abs(a-b) for a,b in zip(y[dev:],v)) for k,v in report.items()}
    final=candidates(y,h)
    return dict(name=name,scores=scores,test=test,origins=len(origins),dates=[str(months[-1]+i+1) for i in range(h)],
                future=final[name],all=final,holdout=report[name],start=labels[dev])

def live_check(question,plan,last=None):
    """Extra execution gate. Benchmarks capture the proposal before this check."""
    if re.search(r'标准差|方差|协方差|众数|极差|中位|分位|置信区间|偏度|峰度|变异系数|'
                 r'\b(?:std|stdev|standard deviation|variance|median|percentile|correlation|quantile)\b',question,re.I):
        return dict(plan,op='reject',reason='暂不支持这一统计量，已停止计算。可以尝试求和、平均值或月度趋势。')
    if plan['op']=='forecast' and last and last.get('op')=='forecast' and re.search('换成|改为|改成|同样',question) and not re.search('月|month',question,re.I):
        h=last.get('horizon')
        if type(h)==int and 1<=h<=6:return dict(plan,horizon=h)
    return plan

def analyze(df,info,plan):
    op=plan['op']
    if op=='reject':return dict(plan=plan,title=TITLES[op],text=plan['reason'])
    labels,ys,sql,n,args=query(df,info,plan)
    key=plan['metric'] or ''
    title=key+' · '+TITLES[op] if key else TITLES[op]
    if plan.get('dim'):title=key+' · 按'+plan['dim']+TITLES[op]
    if plan.get('filter'):title=plan['filter'][1]+' / '+title
    out=dict(plan=plan,title=title,sql=sql,n=n,args=args,labels=labels,y=ys)
    fmt=lambda a:f'{a:,.2f}'
    if op=='forecast':
        f=forecast(labels,ys,plan['horizon']);out['fc']=f
        text=f"按滚动验证 MAE 选择{f['name']}。未来 {len(f['future'])} 个月预计合计 {fmt(sum(f['future']))}，最后一轮留出期 MAE 为 {fmt(f['test'][f['name']])}。"
    elif op=='trend':
        text=f'{labels[0]} 至 {labels[-1]} 共 {len(ys)} 个有记录的月份。峰值出现在 {labels[int(np.argmax(ys))]}，为 {fmt(max(ys))}。'
    elif op=='change':
        text=f'最新两个月的净变化为 {fmt(sum(ys))}。绝对变化最大的是{labels[0]}（{ys[0]:+,.2f}）。这是分组差额，不能直接解释因果关系。'
    elif op=='anomaly':
        if len(ys)<8:raise ValueError('异常检查至少需要 8 个有记录的月份')
        flags=[]
        for i in range(6,len(ys)):
            hist=np.array(ys[i-6:i]);med=np.median(hist);mad=np.median(abs(hist-med))
            if abs(ys[i]-med)>3.5*1.4826*mad:flags.append(i)
        out['flags']=flags
        text=f'以过去六期的中位数和 MAD 为参照，标记 {len(flags)} 个偏离点。'+('、'.join(labels[i] for i in flags[:8]) if flags else '没有超过阈值的月份。')
    elif op=='rank':
        text=f'{len(ys)} 组中，{labels[0]}合计最高（{fmt(ys[0])}），{labels[-1]}最低（{fmt(ys[-1])}）。'
    elif op=='quality':
        text=f"共 {n:,} 行，发现 {sum(ys)} 个空值和 {info['duplicates']} 条完全重复的额外记录。未自动删除重复项。"
    else:text=title+'为 '+fmt(ys[0])+'，共纳入 '+str(n)+' 条有效记录。'
    return dict(out,text=text)
