from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse, csv, io, json, logging
from model import Engine
ROOT=Path(__file__).resolve().parent
MAX_BYTES=2_000_000
engine=None
load_error=None
class Handler(BaseHTTPRequestHandler):
    def reply(self,status,body,content_type='application/json; charset=utf-8',headers=None):
        if isinstance(body,dict): body=json.dumps(body,allow_nan=False).encode()
        self.send_response(status); self.send_header('Content-Type',content_type); self.send_header('Content-Length',str(len(body))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff')
        for k,v in (headers or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path in ('/','/index.html'): self.reply(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        elif self.path=='/styles.css': self.reply(200,(ROOT/'styles.css').read_bytes(),'text/css; charset=utf-8')
        elif self.path=='/app.js': self.reply(200,(ROOT/'app.js').read_bytes(),'application/javascript; charset=utf-8')
        elif self.path in ('/demo/normal', '/demo/alert', '/demo/missed'):
            name={'normal':'normal_consumer_1','alert':'theft_consumer_2','missed':'theft_consumer_1'}[self.path.split('/')[-1]]
            with (ROOT/'samples'/'real'/(name+'.csv')).open(encoding='utf-8-sig') as f:
                header,record=csv.reader(f)
            record[0]='Sample '+{'normal':'A','alert':'B','missed':'C'}[self.path.split('/')[-1]]
            out=io.StringIO()
            csv.writer(out).writerows([header,record])
            self.reply(200,{'csv':out.getvalue()})
        elif self.path=='/api/health': self.reply(200,{'ready':engine is not None,'message':'Model loaded' if engine else load_error,'timesteps':len(engine.dates) if engine else None,'date_columns':engine.dates if engine else [],'model_format':'H5' if engine else None})
        elif self.path=='/api/template' and engine:
            out=io.StringIO(); w=csv.writer(out); w.writerow(['CONS_NO']+engine.dates); w.writerow(['example']+['']*len(engine.dates)); self.reply(200,out.getvalue().encode(),'text/csv; charset=utf-8',{'Content-Disposition':'attachment; filename="meter_template.csv"'})
        else: self.reply(404,{'error':'Not found'})
    def do_POST(self):
        if self.path!='/api/predict': return self.reply(404,{'error':'Not found'})
        if engine is None: return self.reply(503,{'error':load_error})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=MAX_BYTES: return self.reply(413,{'error':'Request size invalid'})
            p=json.loads(self.rfile.read(n));
            if not isinstance(p,dict): raise ValueError('Expected JSON object')
            result=engine.predict(p); self.reply(200,result)
        except (ValueError,TypeError) as e: self.reply(400,{'error':str(e)})
        except Exception: logging.exception('Inference failed'); self.reply(500,{'error':'Inference failed; inspect server terminal.'})
if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--models',default=str(ROOT/'models')); parser.add_argument('--port',type=int,default=8000); parser.add_argument('--open',action='store_true'); args=parser.parse_args()
    try: engine=Engine(args.models)
    except Exception as e: load_error=f'Model not ready: {type(e).__name__}: {e}'; print(load_error)
    httpd=ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    url=f'http://127.0.0.1:{args.port}'
    print('GridShield:',url)
    if args.open:
        import webbrowser
        webbrowser.open(url)
    httpd.serve_forever()
