"""Same qwen2.5vl:3b file, run directly: does w_n1 still break it, and does it poison later replies?"""
import bench,qwen_local as q,subprocess,os,time,json,urllib.request,base64,sys
G=os.path.expanduser('~/.ollama/models/blobs/sha256-e9758e589d443f653821b7be9bb9092c1bf7434522b70ec6e83591b1320fdb4d')
OL=os.environ['LOCALAPPDATA']+'/Programs/Ollama/lib/ollama/llama-server.exe'; OUR=str(bench.H/'tools/llama/llama-server.exe')
a,_=bench.tests(); T={t['id']:t for t in a}
for name,exe,extra in(('our build',OUR,[]),('our build, flash attention off',OUR,['--flash-attn','off']),('Ollama build, flash attention off',OL,['--flash-attn','off'])):
    log=open('logs/q25_direct.log','w'); p=subprocess.Popen([exe,'-m',G,'--mmproj',G,'-ngl','99','-c','16384','-np','1','--no-jinja','--chat-template','chatml','--port','8092','--host','127.0.0.1',*extra],stdout=log,stderr=log); t0=time.time()
    try:
        while True:
            if p.poll() is not None or time.time()-t0>60: raise RuntimeError('did not start')
            try: urllib.request.urlopen('http://127.0.0.1:8092/health',timeout=2); break
            except OSError: time.sleep(.5)
        for i in('b_n1','w_n1','b_n1','w_s6'):
            w,h=q.size(T[i],28); img='data:image/png;base64,'+base64.b64encode(open(T[i]['image'],'rb').read()).decode()
            b=dict(messages=[{'role':'system','content':q.system(w,h,bench.RULES)},{'role':'user','content':[{'type':'image_url','image_url':{'url':img}},{'type':'text','text':T[i]['task']}]}],temperature=0,max_tokens=120)
            d=json.load(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8092/v1/chat/completions',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=60)); m=d['choices'][0]['message']; print(name,'|',i,d['usage']['prompt_tokens'],bench.score(T[i],q.parse(m,w,h))['why'],repr(m['content'])[-110:],flush=True)
    except Exception as e: log.flush(); print(name,'|',repr(e)[:100],[l.strip()[:200] for l in open('logs/q25_direct.log',errors='replace') if ' E ' in l or 'error' in l.lower()][:4],flush=True)
    finally: p.terminate(); p.wait(20); log.close()
