"""Exploratory: how fast can GUI-Owl get, and what accuracy does each shortcut cost? One run, round 2 screens + PopupBench, no hand-over rules."""
import bench,round2,base64,io,json,time,urllib.request,statistics as st
from PIL import Image
PRE='<tool_call>\n{"name": "computer_use", "arguments": {"action": "'
T=round2.build()+bench.tests()[1]; m=bench.MODELS['owl']
def img(t,w,fmt):
    raw=(bench.H/t['image']).read_bytes()
    if w or fmt=='jpeg':
        i=Image.open(io.BytesIO(raw)).convert('RGB'); i=i.resize((w,round(i.height*w/i.width/32)*32),Image.LANCZOS) if w else i; b=io.BytesIO(); i.save(b,'JPEG',quality=92) if fmt=='jpeg' else i.save(b,'PNG',compress_level=1); raw=b.getvalue()
    return {'type':'image_url','image_url':{'url':f'data:image/{fmt};base64,'+base64.b64encode(raw).decode()}}
def ask(t,pre,w,fmt):
    s=time.perf_counter(); ms=m['msgs'](t['task'],img(t,w,fmt),False)
    if pre: ms=ms+[{'role':'assistant','content':PRE}]
    b=dict(messages=ms,seed=1,cache_prompt=True,temperature=0,max_tokens=512,**({'stop':['</tool_call>']} if pre else {}))
    d=json.load(urllib.request.urlopen(urllib.request.Request(bench.URL+'/v1/chat/completions',json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=60)); sec=time.perf_counter()-s
    c=d['choices'][0]['message'].get('content') or ''
    if pre: c=(c if c.startswith('<tool_call>') else PRE+c)+'</tool_call>'
    try: a=m['parse']({'content':c})
    except Exception: a=None
    return dict(id=t['id'],seconds=round(sec,3),action=a,**bench.score(t,a),reply=c,tokens_in=d['usage']['prompt_tokens'],tokens_out=d['usage']['completion_tokens'],prompt_ms=d['timings']['prompt_ms'],gen_ms=d['timings']['predicted_ms'])
V={'as tested':(0,0,'png'),'action only':(1,0,'png'),'action only, jpeg':(1,0,'jpeg'),'action only, 960 wide':(1,960,'png'),'action only, 800 wide':(1,800,'png')}; out=[]
with bench.Server('owl'):
    ask(T[0],0,0,'png')
    for n,v in V.items():
        r=[dict(ask(t,*v),variant=n) for t in T]; out+=r; q=r[:29]; S=sorted(x['seconds'] for x in q); md=lambda k:round(st.median(x[k] for x in q))
        print(f"{n}: ours {sum(x['ok'] for x in q)}/29, outside {sum(x['ok'] for x in r[29:])}/60, middle {st.median(S):.2f}s, slowest 10% {S[26]:.2f}s, picture+prompt {md('prompt_ms')}ms, writing {md('gen_ms')}ms, tokens {md('tokens_in')}->{md('tokens_out')}, unreadable {sum(x['why']=='unreadable' for x in r)}",flush=True)
open('results/diagnostic/owl_speed.jsonl','w',encoding='utf8').writelines(json.dumps(x,ensure_ascii=False)+'\n' for x in out)
