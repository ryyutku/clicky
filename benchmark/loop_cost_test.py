"""Where does one step's time go? GUI-Owl 4-bit, 16,384 context, action-only replies.
Compares keeping 0, 1, 3 or 7 earlier screenshots in the request. Model time only. Screens are our own type_screens."""
import subprocess as sp,time,json,base64,io,urllib.request as u,pathlib,statistics as st
from PIL import Image
H=pathlib.Path(__file__).parent; M=H/'models/GUI-Owl-1.5-4B-Instruct-GGUF'; P=8124
files=sorted((H/'type_screens').rglob('*.png'))
used=lambda:int(sp.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True).split()[0])
def pic(f,w):
    i=Image.open(f).convert('RGB'); i=i.resize((w,round(i.height*w/i.width))); b=io.BytesIO(); i.save(b,'JPEG',quality=90)
    return {'type':'image_url','image_url':{'url':'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()}}
PRE='<tool_call>\n{"name": "computer_use", "arguments": {"action": "'
def ask(k,r,w,slide):
    # slide=True: the oldest screenshot is dropped each step, so the shared start of the request changes
    off=r if slide else 0
    m=[{'role':'system','content':'You control a computer. Reply with one computer_use tool call.'}]
    for j in range(k): m+=[{'role':'user','content':[pic(files[(off+j)%len(files)],w)]},{'role':'assistant','content':PRE+'left_click", "coordinate": [500, 500]}}\n</tool_call>'}]
    m+=[{'role':'user','content':[pic(files[(off+k+(0 if slide else r))%len(files)],w),{'type':'text','text':'Task: click the first text box.'}]},{'role':'assistant','content':PRE}]
    q=u.Request(f'http://127.0.0.1:{P}/v1/chat/completions',json.dumps({'messages':m,'max_tokens':40,'temperature':0,'stop':['</tool_call>']}).encode(),{'Content-Type':'application/json'})
    t=time.time(); d=json.load(u.urlopen(q,timeout=60)); return time.time()-t,d['usage']['prompt_tokens']
base=used(); p=sp.Popen([str(H/'tools/llama/llama-server.exe'),'-m',str(next(M.glob('*Q4_K_M.gguf'))),'--mmproj',str(next(M.glob('*mmproj*'))),'-ngl','99','-c','16384','-np','1','--jinja','--host','127.0.0.1','--port',str(P)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
out=[]
try:
    for _ in range(80):
        if p.poll() is not None: raise SystemExit('server exited')
        try: u.urlopen(f'http://127.0.0.1:{P}/health',timeout=1); break
        except OSError: time.sleep(.5)
    ask(0,0,960,True)
    for k in (0,1,3,7):
        for slide in ((True,) if k==0 else (True,False)):
            x=[ask(k,r,960,slide) for r in range(1,7)]
            row=dict(earlier=k,sliding=slide,median_s=round(st.median(a for a,_ in x),2),min_s=round(min(a for a,_ in x),2),max_s=round(max(a for a,_ in x),2),tokens=x[-1][1],MiB=used()-base); out.append(row); print(json.dumps(row),flush=True)
finally: p.terminate(); p.wait()
(H/'results/diagnostic/loop_cost.json').write_text(json.dumps(out,indent=1))
