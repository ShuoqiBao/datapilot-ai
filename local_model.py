"""Run a private, ephemeral llama.cpp process. The model only selects a plan."""
import json, time, secrets, os, subprocess, socket, hashlib, threading
from urllib.request import build_opener, ProxyHandler, Request
from fetch_model import root, target, sha, digest
from contextlib import closing

engine=root/'llama'/'llama-server.exe'
class Model:
    def __init__(self):
        self.proc=None
        self.status='未加载'
        self.lock=threading.Lock()
        self.http=build_opener(ProxyHandler({}))
        self.key=secrets.token_hex(24)

    def start(self):
        if not (engine.exists() and target.exists()):return
        self.status='加载中'
        try:
            if sha(target)!=digest:raise RuntimeError('Unexpected GGUF checksum')
            with closing(socket.socket()) as sock:
                sock.bind(('127.0.0.1',0))
                port=sock.getsockname()[1]
            self.base=f'http://127.0.0.1:{port}'
            with (root/'model.log').open('w') as log:
                self.proc=subprocess.Popen([str(engine),'-m',str(target),'--host','127.0.0.1','--port',str(port),
                    '--offline','--no-webui','--no-slots','--api-key',self.key,'-t','6','-c','4096','-np','1'],
                    stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            for _ in range(120):
                if self.proc.poll() is not None:break
                try:
                    self.call('/health')
                    self.status='就绪'
                    return
                except OSError:time.sleep(.25)
        except Exception as exc:
            print('Model startup failed',type(exc).__name__)
        self.status='不可用'
        self.stop()

    def call(self,path,data=None):
        req=Request(self.base+path,data=json.dumps(data,ensure_ascii=False).encode() if data else None,
            headers={'Content-Type':'application/json','Authorization':'Bearer '+self.key})
        with self.http.open(req,timeout=40) as r:return json.load(r)

    def ask(self,system,user,schema):
        if self.status!='就绪':raise RuntimeError('Local model offline')
        prompt=f'<|im_start|>system\n{system}<|im_end|>\n<|im_start|>user\n{user} /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
        with self.lock:
            reply=self.call('/completion',dict(prompt=prompt,json_schema=schema,temperature=0,
                n_predict=100,cache_prompt=True,seed=42,stop=['<|im_end|>']))
        return json.loads(reply['content']),reply.get('tokens_predicted',0)

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=8)
model=Model()
