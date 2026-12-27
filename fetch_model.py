"""Download official Qwen GGUF with resumable ranges and pinned checksum."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import requests,hashlib,time

base='https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/main/'
root=Path(__file__).resolve().parent/'runtime'
root.mkdir(exist_ok=True)
target=root/'Qwen3-0.6B-Q8_0.gguf'
size=639446688
digest='9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031'
step=4*1024*1024
def get(start):
    end=min(size-1,start+step-1)
    path=root/f'block-{start}.part'
    if path.exists() and path.stat().st_size==end-start+1:return path
    for retry in range(6):
        try:
            r=requests.get(base+target.name,headers={'Range':f'bytes={start}-{end}'},timeout=35,stream=True)
            if r.status_code!=206 or r.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}':
                r.close()
                raise ValueError('Invalid range')
            data=r.content
            if len(data)!=end-start+1:raise IOError('Truncated block')
            path.write_bytes(data)
            return path
        except Exception:
            if retry==5:raise
            time.sleep(2**retry)
def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
if __name__=='__main__':
    if not target.exists():
        with ThreadPoolExecutor(max_workers=6) as pool:
            parts=list(pool.map(get,range(0,size,step)))
        temp=root/'complete.part'
        with temp.open('wb') as out:
            for p in parts:out.write(p.read_bytes())
        if sha(temp)!=digest:raise ValueError('Checksum failed')
        if not target.exists():temp.rename(target)
        for p in parts:p.unlink()
    if sha(target)!=digest:raise ValueError('Checksum failed')
    print('Verified Qwen model',flush=True)
    r=requests.get(base+'LICENSE',timeout=25)
    r.raise_for_status()
    (root/'QWEN-LICENSE.txt').write_bytes(r.content)
