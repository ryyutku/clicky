"""Replays saved steps of our own test tasks through the real agent's request code (prototype/models.py) with different speed settings.
Every setting sees the same earlier replies and screenshots, so time and decisions can be compared step by step. Nothing is clicked.
  block: when more than 4 old screenshots exist, drop three at once instead of one each step, so the start of the request stays reusable."""
import sys,json,time,pathlib,subprocess as sp,urllib.request as u,statistics as st,copy
H=pathlib.Path(__file__).parent; sys.path.insert(0,str(H.parent/'prototype'))
from PIL import Image
import models; from models import *
RUNS=['20261231_220046_010','20261231_220126_450','20261231_215941_547']      # contact form, notes, calendar: 28 steps
cfg=load_config()['models']['gui-owl']; cfg['port']=8127; P=models.HERE
HINTS=[]      # what the hidden test browser used
def boot(extra):
    p=sp.Popen([str((P/cfg['program']).resolve()),'-m',str((P/cfg['gguf']).resolve()),'--mmproj',str((P/cfg['mmproj']).resolve()),'-ngl','99','-c',str(cfg['context']),'-np','1','--jinja','--host','127.0.0.1','--port','8127',*extra],stdout=sp.DEVNULL,stderr=sp.DEVNULL)
    for _ in range(120):
        if p.poll() is not None: raise SystemExit(f'server exited: {extra}')
        try: u.urlopen('http://127.0.0.1:8127/health',timeout=1); return p
        except OSError: time.sleep(.5)
def play(block):
    rows=[]
    for name in RUNS:
        d=P/'runs'/name; L=[json.loads(x) for x in open(d/'steps.jsonl',encoding='utf8')]; task=L[0]['task']; hist=[]
        for s in (x for x in L if 'step' in x):
            pic=models.picture(Image.open(d/f"{s['step']:02}.jpg"),cfg['image_width']); h=len(hist); c=dict(cfg)
            if block and h>4: c['past_screenshots']=h-((h-5)//3+1)*3
            ad=models.ADAPTERS['owl'](c); body={'cache_prompt':True,**cfg['request'],**ad.body(task,hist,pic,HINTS,s.get('told',''))}
            t=time.perf_counter(); r=models._post('http://127.0.0.1:8127/v1/chat/completions',body); sec=time.perf_counter()-t; tm=r['timings']
            rep,a=ad.parse(r['choices'][0]['message'])
            rows.append(dict(run=name,step=s['step'],old=h,sec=round(sec,3),prompt_ms=round(tm['prompt_ms']),write_ms=round(tm['predicted_ms']),out=r['usage']['completion_tokens'],draft=tm.get('draft_n',0),took=tm.get('draft_n_accepted',0),reply=rep,action=a and a.dict()))
            sa=s['action'] or {}; hist.append(Step(pic,s['reply'],sa.get('note',''),s.get('told','')))
    return rows
def same(a,b):
    if not a or not b: return a==b
    return a['kind']==b['kind'] and a['text']==b['text'] and a['keys']==b['keys'] and all((a[k] is None)==(b[k] is None) and (a[k] is None or abs(a[k]-b[k])<.02) for k in 'xy')
res={}
def show(n,r):
    res[n]=r; A=res['current']; late=[x for x in r if x['old']>4]
    print(json.dumps(dict(setting=n,median=round(st.median(x['sec'] for x in r),2),mean=round(st.mean(x['sec'] for x in r),2),slowest=max(x['sec'] for x in r),late_median=round(st.median(x['sec'] for x in late),2),read_ms=round(st.median(x['prompt_ms'] for x in r)),write_ms=round(st.median(x['write_ms'] for x in r)),words=round(st.median(x['out'] for x in r)),drafted=sum(x['draft'] for x in r),accepted=sum(x['took'] for x in r),same_text=sum(x['reply']==y['reply'] for x,y in zip(r,A)),same_action=sum(same(x['action'],y['action']) for x,y in zip(r,A)),n=len(r))),flush=True)
    (H/'results/diagnostic/replay_speed.json').write_text(json.dumps(res,indent=1,ensure_ascii=False),encoding='utf8')
for extra,names in (([],['current','current again']),(['--cache-ram','0'],['no extra cache','no extra cache + block']),(['--cache-ram','0','--spec-type','ngram-simple','--spec-ngram-simple-size-n','6','--spec-ngram-simple-size-m','16'],['+ reuse wording','+ reuse wording + block'])):
    p=boot(extra)
    try:
        models._post('http://127.0.0.1:8127/v1/chat/completions',{'messages':[{'role':'user','content':'hi'}],'max_tokens':4})
        for n in names: show(n,play('block' in n))
    finally: p.terminate(); p.wait()
