# DataPilot AI

**[Open the interactive demo](https://shuoqibao.github.io/datapilot-ai/)** · [中文演示指南](GUIDE.md) · [First portfolio project](https://shuoqibao.github.io/pharma-weekly/)

**Can a local language model choose the right analysis, and how would we know when it fails?**

DataPilot is a local, Chinese-first analysis workbench with a small English question set. It separates interpretation, execution and measurement. A planner chooses a typed operation. Python generates read-only SQL from allowlisted fields. A second computation checks the aggregation. A separate lab compares planners on two fictional domains.

[Example PDF](screenshots/sample.pdf) · [Retail results](data/benchmark.json) · [Energy results](data/transfer.json)

![Workbench](screenshots/home.png)

## Public demo

Try **Rank sales by region**, then **What about profit?** Or use the dropdowns to explore different filters and forecast horizons. In the evaluation lab, switch from retail to energy and inspect the failed cases for each planner.

The public site opens in a lightweight preview with 553 precomputed analyses. Select **启用实时分析** in the header to run the actual engine on your own device. The preview stays available even on devices that cannot run the larger models.

| Browser mode | How to start | Execution |
|---|---|---|
| Quick preview | Open the site | Browser lookup over simulated retail data, saved evaluation runs |
| Python | 启动实时计算 | Pyodide, SQLite, pandas and scikit-learn run in a worker. Upload CSV/XLSX, ask questions and backtest. About 44 MB on first use. |
| Qwen3 + Python | 加载 Qwen3 or 选择本机模型 | Same Python engine with live constrained inference via wllama. Rerun either evaluation suite. About 650 MB extra or select a matching local GGUF. |

Use a recent desktop Chrome or Edge with adequate free memory. The model is fetched in ranges from the official Qwen Hugging Face repository, cached when supported, and verified against a pinned SHA-256 digest before loading. If downloads are unavailable, choose the original Qwen3-0.6B-Q8_0.gguf file. Questions and tables stay within the tab. Loading the site and downloading dependencies still makes network requests. A refresh clears the table, history and live scores, while downloaded model parts may remain in site storage. Use your browser’s site-data controls to clear them.

The browser and desktop implementations share the Python planner and analysis engine. WebAssembly uses a different llama.cpp build, grammar, numeric libraries and single-threaded CPU inference. Results and timings can differ. The evaluation lab labels saved runs separately from browser reruns. On a local Chrome run with the same energy questions the browser matched 13/18 with rules, 8/18 with Qwen3 and 15/18 with the hybrid planner.

### Reproduce the web build

Regenerate the optional preview with `python build_demo.py` and verify all routes with `node --test tests/demo.test.cjs`. Pages serves the separate [gh-pages branch](https://github.com/ShuoqiBao/datapilot-ai/tree/gh-pages). In a fresh checkout with Python dependencies installed, use the commands below. The build verifies runtime hashes and copies an explicit list of public inputs. Never serve the full desktop project directory.

```sh
git fetch origin gh-pages
git worktree add --detach runtime/site origin/gh-pages
python build_pages.py
python -m http.server --bind 127.0.0.1 --directory runtime/site 8000
```

See [browser runtime sources and licenses](https://github.com/ShuoqiBao/datapilot-ai/blob/gh-pages/vendor/NOTICE.md). The repository contains no model weights or API credentials.

## Local setup

After installation, visit [127.0.0.1:8765](http://127.0.0.1:8765/) when the service is running. On Windows, **Start.cmd** and **Stop.cmd** use Python on PATH. Closing a browser tab alone leaves the server running. No paid API is used. A cold start may use the rule engine for the initial demo. Each result reports which engine actually ran.

## Reproduce in another Windows x64 environment

Use Python 3.11 with an isolated environment in this folder. The web client needs no build step.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe server.py --open
```

The web app can run offline with rules alone. For local inference, extract the Windows CPU x64 archive from [llama.cpp b13733](https://github.com/ggml-org/llama.cpp/releases/tag/b13733) so the executable and supporting DLLs are directly inside `runtime/llama/`. The tested ZIP has SHA-256 `0fe30e1333eaf1ffa085372efd5b1830edf431259450a5ce5db07f465c0b0c68`. Run `python fetch_model.py` using the same interpreter to fetch [Qwen3 0.6B Q8_0 GGUF](https://huggingface.co/Qwen/Qwen3-0.6B-GGUF) and its license. It verifies the weight digest. Restart the app. Both dependencies are excluded from version control, along with runtime logs. The installed instance uses CPU inference with six threads.

## Experiment

Two hand-authored sets exercise field matching, filtering, forecasting, unsupported tasks and paraphrases. The retail set was used during development. The energy questions were written after the retail run and evaluated without changing the planner. This is a small transfer check by the same developer. There is no external validation dataset.

| Planner | Retail exact | Energy exact | Retail median ms | Energy median ms |
|---|---:|---:|---:|---:|
| Keywords | 19/26 | 13/18 | 0.29 | 0.28 |
| Qwen3 baseline | 14/26 | 8/18 | 487.43 | 507.16 |
| Qwen3 + retrieval + rules | 25/26 | 15/18 | 578.00 | 577.72 |

These are snapshots from the initial local runs. A rerun updates the JSON artifacts and dashboard. The exact match key contains operation, metric, grouping dimension, category filter and forecast horizon where relevant. Rejections match by rejection alone. All modes share parsing and scope checks. The model baseline receives a JSON schema. The hybrid planner retrieves three character TF-IDF examples and prioritises explicit rules and aliases. It can fall back to retrieval and rules if the model is offline. The benchmark requires model participation in both model arms.

The hybrid result combines multiple interventions. Separate ablations would be needed to credit retrieval or the model individually. Latency includes planner overhead and warm cache effects. Counts refer to generated tokens only. Planner matches do not measure forecast accuracy or general user success.

![Energy failure cases](screenshots/transfer.png)

**Error analysis.** On the retail prompt “利润一路走高还是走低”, the hybrid planner requested an average. On energy data, it mapped a standard deviation request to a sum. SQL and pandas can agree on a wrong operation. The live workbench now refuses standard deviation and several other unsupported requests in a separate execution check. The benchmark retains the original pre-execution proposals, including that failure.

## How analysis works

- **Data.** `demo.py` generates 3,600 fictional retail records over 60 months with a fixed seed, seasonality, a channel spike and a regional contraction. `benchmark.energy()` creates a separate 48-month panel of electricity use and cost in memory. No employer, university or customer data is included.
- **Execution.** Model output never runs as SQL or Python. SQLite aggregates use quoted identifiers and bound filter values. pandas recomputes aggregates on the same filtered records with a tolerance of 1e-9 relative or 1e-6 absolute. Missingness checks are separate. These checks share the same interpretation and imported table.
- **Time series.** Monthly sums feed last-value, seasonal naïve, ridge and random forest models. Recursive regressions use lags 1, 2, 3 and 12, trailing means over 3 and 6 months, and a time index. Expanding windows score up to eight non-overlapping validation blocks by mean absolute error. The last forecast-length block is withheld from selection. The selected model is then refitted on the entire history. There are no interval estimates. The demo's three-month ridge MAE rises from 34,419.04 in validation to 76,463.71 on the final holdout.
- **Diagnostics.** Change analysis decomposes the most recent month-to-month difference by group, counting absent groups as zero. It cannot infer causes. The outlier view compares each point with a six-observation trailing median using 3.5 times the scaled median absolute deviation. Seasonality and a zero MAD can produce false alarms.
- **Scope.** One table, one metric, one group and up to one category filter. Dates are normalised to months. A forecast needs 30 plus the horizon in consecutive months, up to 240 months. Category detection is limited to 80 values. Chinese and English aliases are limited. Unknown filters may be missed. Confirm the plan, row count and SQL before relying on an answer.

## Reproduction and privacy

Run `python demo.py` to regenerate the sample. Use the lab to select a suite and rerun it. Alternatively stop the service first, then run `python benchmark.py` and `python benchmark.py --transfer` sequentially. The tests cover Excel and CSV parsing, quoted names, numerical mismatch detection, known aggregations, gaps, future-target leakage, execution checks and benchmark consistency.

This single-user development server binds to loopback. Tables are processed in memory, with up to six browser sessions cached until eviction or exit. The browser keeps recent analyses in page memory. A separate local llama.cpp process receives question text and column names and can write diagnostic logs under `runtime/`. Use public or synthetic data for demonstrations. User-generated exports remain on the local device. The desktop server stays local. The independent Pages site performs inference in the browser without exposing this server.

This is an AI-assisted portfolio prototype. Its generated data and internal evaluations should be described as such.
