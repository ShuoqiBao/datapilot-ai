"""Pyodide entry points. No user text or file bytes are evaluated as program code."""
import json
import time
import statistics
from datetime import datetime
from pathlib import Path
import js
from browser_model import ModelRequest, model
from benchmark import demo, energy, CASES, TRANSFER, MODES
from planner import plan, TITLES
from analysis_engine import analyze, load_table, live_check

state = {}
benchmarks = {}

def load(name=None):
    if name:
        try:
            table, info = load_table(Path("incoming").read_bytes(), name)
        finally:
            Path("incoming").unlink(missing_ok=True)
    else:
        table, info = demo()
    state.update(df=table, info=info)
    return dict(info=info, name=name or 'retail.csv', demo=not name, titles=TITLES)

async def propose(q, info, mode, last=None):
    model.enabled = mode != 'rules' and bool(js.hasModel)
    model.result = None
    try:
        try:
            p = plan(q, info, mode, last)
        except ModelRequest as request:
            response = await js.infer(json.dumps(request.args, ensure_ascii=False))
            model.result = json.loads(response)
            p = plan(q, info, mode, last)
            if p['raw'] is None:
                raise ValueError('模型输出不符合字段要求，请重试或切换关键词规则。')
        return p
    finally:
        model.result = None

async def evaluate(transfer):
    if not js.hasModel:
        raise ValueError('请先加载 Qwen3')
    _, info = energy() if transfer else demo()
    cases = TRANSFER if transfer else CASES
    groups = []
    for mode, title in MODES.items():
        rows = []
        for q, target in cases:
            start = time.perf_counter()
            p = await propose(q, info, mode)
            elapsed = round(1000*(time.perf_counter()-start), 2)
            got = [p['op'], p['metric'], p['dim'], p['filter'] if p['op']!='reject' else None,
                   p['horizon'] if p['op']=='forecast' else None]
            rows.append(dict(q=q, target=target, got=got, ok=got==target, ms=elapsed,
                             tokens=p['tokens'], raw=p['raw']))
            js.progress(len(groups)*len(cases)+len(rows))
        groups.append(dict(title=title,mode=mode,rows=rows,correct=sum(r['ok'] for r in rows),
            unsafe=sum(r['target'][0]=='reject' and not r['ok'] for r in rows),
            median=round(statistics.median(r['ms'] for r in rows),2),tokens=sum(r['tokens'] for r in rows)))
    return dict(groups=groups,n=len(cases),when=datetime.now().isoformat(timespec='minutes'),live=True)

async def dispatch(s):
    try:
        payload = json.loads(s)
        key = payload['key']
        body = payload.get('body') or {}
        if key in ('state', 'demo', 'upload'):
            out = load(body.get('name') if key=='upload' else None)
        elif key == 'ask':
            start=time.perf_counter()
            q=body['q']
            p=await propose(q,state['info'],body['mode'],body.get('last'))
            out=analyze(state['df'],state['info'],live_check(q,p,body.get('last')))
            out.update(ms=round(1000*(time.perf_counter()-start)),q=q)
        elif key.startswith('evaluate'):
            out=await evaluate(key.endswith('/transfer'))
        else:
            raise ValueError('操作不支持')
        return json.dumps(out,ensure_ascii=False,allow_nan=False)
    except Exception as error:
        return json.dumps(dict(error=str(error)[:200] or '分析失败，请检查表格与模型状态。'),ensure_ascii=False)
