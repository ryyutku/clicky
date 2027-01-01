"""NOTE: encode_ms_log is NOT encoding time; ignore that column. Splits GUI-Owl's time per action into: picture encoding, reading the prompt, writing the answer. No old screenshots."""
import subprocess as sp,time,json,base64,io,re,urllib.request as u,pathlib,statistics as st
from PIL import Image
H=pathlib.Path(__file__).parent; M=H/'models/GUI-Owl-1.5-4B-Instruct-GGUF'; P=8126
files=sorted((H/'type_screens').rglob('*.png')); log=H/'results/diagnostic/stage_time_nocache_server.log'
PRE='<tool_call>\n{"name": "computer_use", "arguments": {"action": "'
def ask(f,w):
    i=Image.open(f).convert('RGB'); i=i.resize((w,round(i.height*w/i.width))); b=io.BytesIO(); i.save(b,'JPEG',quality=90)
    m=[{'role':'system','content':'You control a computer. Reply with one computer_use tool call.'},{'role':'user','content':[{'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()}},{'type':'text','text':'Task: click the first text box.'}]},{'role':'assistant','content':PRE}]
    q=u.Request(f'http://127.0.0.1:{P}/v1/chat/completions',json.dumps({'messages':m,'max_tokens':40,'temperature':0,'stop':['</tool_call>']}).encode(),{'Content-Type':'application/json'})
    t=time.time(); d=json.load(u.urlopen(q,timeout=60)); return (time.time()-t)*1000,d.get('timings',{}),d['usage']
fh=open(log,'w'); p=sp.Popen([str(H/'tools/llama/llama-server.exe'),'-m',str(next(M.glob('*Q4_K_M.gguf'))),'--mmproj',str(next(M.glob('*mmproj*'))),'-ngl','99','-c','4096','-np','1','--jinja','--cache-ram','0','-lv','4','--host','127.0.0.1','--port',str(P)],stdout=fh,stderr=sp.STDOUT)
out=[]
try:
    for _ in range(80):
        if p.poll() is not None: raise SystemExit('server exited')
        try: u.urlopen(f'http://127.0.0.1:{P}/health',timeout=1); break
        except OSError: time.sleep(.5)
    ask(files[0],960)
    for w in (640,960,1280):
        pos=log.stat().st_size; R=[ask(files[(r+1)%len(files)],w) for r in range(8)]; time.sleep(.3)
        txt=open(log,encoding='utf8',errors='ignore').read()[pos:]
        enc=[float(x) for x in re.findall(r'(?:image|slice|encoded)[^\n]*?(?:encoded|in)[^\n]*? (\d+(?:\.\d+)?) ms',txt)]
        med=lambda v: round(st.median(v)) if v else None
        row=dict(width=w,total_ms=med([a for a,_,_ in R]),prompt_ms=med([t.get('prompt_ms',0) for _,t,_ in R]),answer_ms=med([t.get('predicted_ms',0) for _,t,_ in R]),encode_ms_log=med(enc),n_enc=len(enc),prompt_tokens=R[0][2]['prompt_tokens'],answer_tokens=med([x['completion_tokens'] for _,_,x in R]))
        out.append(row); print(json.dumps(row),flush=True)
finally: p.terminate(); p.wait(); fh.close()
(H/'results/diagnostic/stage_time_nocache.json').write_text(json.dumps(out,indent=1))
