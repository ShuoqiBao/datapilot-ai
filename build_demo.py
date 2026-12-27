"""Generate the public website's answer catalogue from the synthetic retail panel."""
from pathlib import Path
import json
from benchmark import demo, ROOT
from analysis_engine import analyze
from planner import TITLES

def build():
    df, info = demo()
    state = dict(info=info, name="retail.csv", demo=True, titles=TITLES)
    results = {}
    def save(op, metric=None, dim=None, condition=None, horizon=3):
        p = dict(op=op, metric=metric, dim=dim, filter=condition, horizon=horizon,
                 engine="浏览器规则匹配", raw=None)
        r = analyze(df, info, p)
        key = "|".join([op, metric or "", dim or "", condition[1] if condition else "",
                        str(horizon) if op == "forecast" else ""])
        if key in results:
            raise ValueError("Duplicate key " + key)
        results[key] = r
    save("quality")
    filters = [None] + [[c, x] for c in info["dims"] for x in info["values"][c]]
    for m in info["metrics"]:
        for cond in filters:
            for op in ["trend", "anomaly", "total", "average"]:
                save(op, m, condition=cond)
            for op in ["rank", "change"]:
                for d in info["dims"]:
                    if not cond or cond[0] != d:
                        save(op, m, d, cond)
            for h in range(1, 7):
                save("forecast", m, condition=cond, horizon=h)
        print(m, len(results), flush=True)
    path = ROOT / "data" / "catalogue.json"
    path.write_text(json.dumps(dict(state=state, results=results), ensure_ascii=False,
                               allow_nan=False, separators=(",", ":")), encoding="utf8")
    print(path.name, path.stat().st_size)

if __name__ == "__main__":
    build()
