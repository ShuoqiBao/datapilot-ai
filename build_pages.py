"""Stage an allowlisted Pages build. The vendor binaries live only on gh-pages."""
from pathlib import Path
import hashlib
import shutil
import json

root = Path(__file__).resolve().parent
out = root / 'runtime' / 'site'
sources = [
    '.nojekyll', 'index.html', 'planner.py', 'benchmark.py', 'analysis_engine.py',
    'browser_model.py', 'browser_backend.py', 'static/demo.js', 'static/demo.css',
    'static/app.js', 'static/style.css', 'static/live.js', 'static/qwen.js',
    'static/engine.js', 'data/catalogue.json', 'data/benchmark.json',
    'data/transfer.json', 'data/retail.csv',
]

if __name__ == '__main__':
    vendor = out / 'vendor'
    manifest = json.loads((root / 'vendor.sha256.json').read_text(encoding='utf8'))
    for name, digest in manifest.items():
        if hashlib.sha256((vendor / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f'Unexpected runtime file {name}')
    for name in sources:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, out / name)
    print(f'Prepared {len(sources)} files alongside {len(manifest)} verified runtime files.')
