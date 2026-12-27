"""Local-only single-user application. No uploaded data is written to disk."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import unquote
from http.cookies import SimpleCookie
import threading,time,json,secrets,sys,webbrowser
from benchmark import ROOT,FILE,CASES,MODES,demo,run,TRANSFER,TRANSFER_FILE
from planner import model,plan,TITLES
from analysis_engine import analyze,load_table,live_check
address=('127.0.0.1',8765)
host='%s:%d'%address
url='http://'+host
assets={'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}
tables={}
base=demo()
gate=threading.Lock()
job=dict(running=False,done=0,count=len(CASES)*len(MODES),error='')

def evaluate(transfer):
    try:run(lambda n:job.update(done=n),transfer)
    except Exception:job.update(error='本次推理中断，保留上次完整结果。请检查模型状态。')
    finally:job.update(running=False)

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,data,code=200,mime='application/json'):
        if not isinstance(data,bytes):data=json.dumps(data,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(code)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        if hasattr(self,'sid'):self.send_header('Set-Cookie','dp='+self.sid+'; HttpOnly; SameSite=Strict; Path=/')
        self.end_headers()
        self.wfile.write(data)
    def process(self):
        post=self.command=='POST'
        if self.headers.get('Host')!=host or self.headers.get('Origin',url)!=url or (post and self.headers.get('X-Local')!='1'):
            return self.reply({'error':'仅限本机访问'},403)
        path=self.path.split('?')[0]
        if post and path=='/api/exit':
            self.reply(dict(ok=True))
            threading.Thread(target=self.server.shutdown,daemon=True).start()
            return
        if not post and path in assets:
            file,mime=assets[path]
            return self.reply((ROOT/'static'/file).read_bytes(),mime=mime)
        if not post and path=='/api/status':return self.reply(dict(model=model.status,job=job))
        transfer=path.endswith('/transfer')
        if not post and path in ['/api/benchmark','/api/benchmark/transfer']:
            file=TRANSFER_FILE if transfer else FILE
            return self.reply(dict(job=job,report=json.loads(file.read_text(encoding='utf8')) if file.exists() else None))
        if post and path in ['/api/evaluate','/api/evaluate/transfer']:
            with gate:
                if job['running'] or model.status!='就绪':raise ValueError('请等待模型就绪或上一轮评测结束')
                job.update(running=True,done=0,error='',count=len(TRANSFER if transfer else CASES)*len(MODES))
                threading.Thread(target=evaluate,args=(transfer,),daemon=True).start()
            return self.reply(job)
        cookies=SimpleCookie(self.headers.get('Cookie',''))
        sid=cookies['dp'].value if 'dp' in cookies else ''
        with gate:
            if sid not in tables:
                sid=secrets.token_hex(18)
                if len(tables)>=6:tables.pop(next(iter(tables)))
                tables[sid]=(*base,'retail.csv',True,secrets.token_hex(6))
            df,info,name,is_demo,uid=tables[sid]
        self.sid=sid
        if post:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<=length<=(8388608 if path=='/api/upload' else 16384):raise ValueError('请求太大')
            buf=self.rfile.read(length)
            if path in ['/api/demo','/api/upload']:
                is_demo=path.endswith('demo')
                name='retail.csv' if is_demo else unquote(self.headers['X-Name'])[:220]
                if is_demo:df,info=base
                else:
                    try:df,info=load_table(buf,name)
                    except Exception as exc:
                        if type(exc)==ValueError and str(exc) and '\u4e00'<=str(exc)[0]<='\u9fff':raise
                        raise ValueError('解析失败，请检查标题、编码和数据格式') from exc
                uid=secrets.token_hex(6)
                with gate:tables[sid]=(df,info,name,is_demo,uid)
            elif path=='/api/ask':
                t=time.perf_counter()
                params=json.loads(buf)
                if params['uid']!=uid:raise ValueError('数据已更新，请刷新页面')
                p=plan(params['q'],info,params['mode'],params.get('last'))
                out=analyze(df,info,live_check(params['q'],p,params.get('last')))
                return self.reply(dict(out,ms=round((time.perf_counter()-t)*1000),q=params['q']))
            else:return self.reply({},404)
        elif path!='/api/state':return self.reply({},404)
        self.reply(dict(info=info,name=name,demo=is_demo,uid=uid,model=model.status,titles=TITLES))
    def do_GET(self):
        try:self.process()
        except (BrokenPipeError,ConnectionResetError):pass
        except ValueError as exc:self.reply(dict(error=str(exc)[:200]),400)
        except Exception:self.reply(dict(error='处理失败，请确认数据列和问题格式。'),400)
    do_POST=do_GET

if __name__=='__main__':
    if '--stop' in sys.argv:
        from urllib.request import build_opener,ProxyHandler,Request
        client=build_opener(ProxyHandler({}))
        with client.open(url+'/api/status',timeout=4) as result:
            if 'job' not in json.load(result):sys.exit(1)
        client.open(Request(url+'/api/exit',data=b'',headers={'X-Local':'1'}),timeout=4).close()
        sys.exit(0)
    try:httpd=ThreadingHTTPServer(address,Handler)
    except OSError:
        if '--open' in sys.argv:webbrowser.open(url)
        sys.exit('Port 8765 in use.')
    try:
        print('DataPilot AI  '+url+'  (Ctrl+C to exit)',flush=True)
        threading.Thread(target=model.start,daemon=True).start()
        if '--open' in sys.argv:webbrowser.open(url)
        httpd.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        httpd.server_close()
        model.stop()
