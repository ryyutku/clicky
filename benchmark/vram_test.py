"""GPU memory used by GUI-Owl (4-bit) at different context sizes. One load each; nvidia-smi total minus idle."""
import subprocess as sp,time,json,base64,io,urllib.request as u,pathlib
from PIL import Image
H=pathlib.Path(__file__).parent; M=H/'models/GUI-Owl-1.5-4B-Instruct-GGUF'; P=8123
used=lambda:int(sp.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True).split()[0])
img=Image.open(sorted((H/'type_screens').rglob('*.png'))[0]).convert('RGB')
def pic(w):
    i=img.resize((w,round(img.height*w/img.width))); b=io.BytesIO(); i.save(b,'JPEG',quality=90); return 'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()
def ask(urls):
    c=[{'type':'image_url','image_url':{'url':x}} for x in urls]+[{'type':'text','text':'Describe the screen in one short sentence.'}]
    r=u.Request(f'http://127.0.0.1:{P}/v1/chat/completions',json.dumps({'messages':[{'role':'user','content':c}],'max_tokens':20,'temperature':0}).encode(),{'Content-Type':'application/json'})
    t=time.time(); d=json.load(u.urlopen(r,timeout=90)); return round(time.time()-t,2),d['usage']['prompt_tokens']
out=[]
for ctx in (4096,16384,32768,65536):
    base=used(); p=sp.Popen([str(H/'tools/llama/llama-server.exe'),'-m',str(next(M.glob('*Q4_K_M.gguf'))),'--mmproj',str(next(M.glob('*mmproj*'))),'-ngl','99','-c',str(ctx),'-np','1','--jinja','--host','127.0.0.1','--port',str(P)],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
    row={'ctx':ctx,'idle_MiB':base}
    try:
        for _ in range(60):
            if p.poll() is not None: raise RuntimeError(f'server exited {p.returncode}')
            try: u.urlopen(f'http://127.0.0.1:{P}/health',timeout=1); break
            except OSError: time.sleep(.5)
        row['loaded_MiB']=used()-base
        for name,urls in (('one_960',[pic(960)]),('one_1920',[pic(1920)]),('four_960',[pic(960+32*k) for k in range(4)])):
            try: s,t=ask(urls); row[name]={'s':s,'tokens':t,'MiB':used()-base}
            except Exception as e: row[name]=repr(e)[:120]
    except Exception as e: row['error']=repr(e)
    finally: p.terminate(); p.wait(); time.sleep(2)
    out.append(row); print(json.dumps(row),flush=True)
(H/'results/diagnostic/vram.json').write_text(json.dumps(out,indent=1))
