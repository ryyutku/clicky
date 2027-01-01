"""Local results app. Start: .venv/Scripts/python.exe app.py  then open http://127.0.0.1:8090"""
import json,subprocess,sys,threading,pathlib
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import bench
H=pathlib.Path(__file__).parent; state={'proc':None,'model':None}
FOLLOW={'q3_no_reasoning':'Follow-up: Qwen3-VL, no reasoning','flash_click_or_hand_over':'Follow-up: FlashCUA, click-style prompt','tuk_no_reasoning':'Follow-up: tuk-cua, no reasoning','flash_click_only':'Follow-up: FlashCUA, author\'s click-only prompt'}
class S(BaseHTTPRequestHandler):
    def log_message(s,*a): pass
    def out(s,b,ct='application/json',code=200):
        b=b if isinstance(b,bytes) else json.dumps(b,ensure_ascii=False).encode(); s.send_response(code); s.send_header('Content-Type',ct); s.send_header('Content-Length',str(len(b))); s.send_header('Cache-Control','no-store'); s.end_headers(); s.wfile.write(b)
    def do_GET(s):
        p=s.path.split('?')[0]
        if p=='/': return s.out((H/'ui.html').read_bytes(),'text/html; charset=utf-8')
        if p=='/api/data':
            a,b=bench.tests(); rows={}
            for k in bench.MODELS:
                f=H/f'results/raw/{k}.jsonl'; by={t['id']:t for t in a+b}; rows[k]=[]
                if f.exists():
                    for l in f.read_text(encoding='utf8').splitlines():
                        r=json.loads(l); r.update(bench.score(by[r['id']],r['action'])); rows[k].append(r)
            extra={}
            for f,n in FOLLOW.items():
                q=H/f'results/diagnostic/{f}.jsonl'
                if q.exists():
                    extra[f]=n; rows[f]=[json.loads(l) for l in q.read_text(encoding='utf8').splitlines()]
                    for r in rows[f]: r.update(bench.score(by[r['id']],r['action']))
            import round2
            T2=round2.build(); by2={t['id']:t for t in T2}; r2={}
            for k,m in bench.MODELS.items():
                q=H/f'results/round2/{k}.jsonl'
                if q.exists():
                    r2['r2_'+k]='Round 2: '+m['name']; z=[json.loads(l) for l in q.read_text(encoding='utf8').splitlines()]
                    for r in z: r.update(bench.score(by2[r['id']],r['action']))
                    rows['r2_'+k]=z+[r for r in rows[k] if r['id'].startswith('pb_')]
            try: sum2=round2.summary()
            except Exception: sum2=[]
            return s.out(dict(round2=r2,summary2=sum2,extra=extra,tests=T2+a+b,rows=rows,summary=bench.summary(),names={k:m['name'] for k,m in bench.MODELS.items()},running=state['model'] if state['proc'] and state['proc'].poll() is None else None))
        imgs={t['image'] for x in bench.tests() for t in x}
        if p[1:] in imgs: return s.out((H/p[1:]).read_bytes(),'image/png')
        s.out({'error':'not found'},code=404)
    def do_POST(s):
        if s.headers.get('Origin') not in(None,'http://127.0.0.1:8090') or s.headers.get('X-Bench')!='1': return s.out({'error':'refused'},code=403)
        k=s.path.rsplit('/',1)[-1]
        if not s.path.startswith('/api/run/') or k not in bench.MODELS: return s.out({'error':'unknown model'},code=404)
        if state['proc'] and state['proc'].poll() is None: return s.out({'error':'a run is already in progress'},code=409)
        old=H/f'results/raw/{k}.jsonl'
        if old.exists(): n=1+len(list((H/'results/raw').glob(f'{k}.old*'))); old.rename(H/f'results/raw/{k}.old{n}.jsonl')
        state.update(model=k,proc=subprocess.Popen([sys.executable,'-X','utf8',str(H/'bench.py'),'run',k],stdout=open(H/f'logs/run_{k}.log','w'),stderr=subprocess.STDOUT)); s.out({'started':k})
if __name__=='__main__': print('Open http://127.0.0.1:8090'); ThreadingHTTPServer(('127.0.0.1',8090),S).serve_forever()
