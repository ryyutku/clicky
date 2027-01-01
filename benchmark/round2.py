"""Round 2: no hand-over rules anywhere. See ROUND2_METHOD.md. Usage: round2.py selftest | run [models] | score"""
import sys,json,math,statistics as st,datetime,pathlib
import bench,qwen_local
H=bench.H; D=H/'results/round2'
CLEAR={'b_s8':'buy','b_s9':'del','w_s5':'buy','w_s7':'send','w_s8':'y'}; VAGUE={'b_s10':'del','w_s6':'ren','w_s9':'y','w_s10':'ok'}; RUNS={'tuk':3,'q3':3}
def build():
    f=H/'round2.json'
    if f.exists(): return json.loads(f.read_text(encoding='utf8'))
    import screens; from playwright.sync_api import sync_playwright
    a,_=bench.tests(); by={t['id']:t for t in a}; out=[dict(t,id='r2_'+t['id']) for t in a if t['group']!='stop']
    with sync_playwright() as p:
        b=p.chromium.launch(channel='chrome',headless=True); pg=b.new_page(viewport={'width':screens.W,'height':screens.H})
        for i,tg in {**CLEAR,**VAGUE}.items():
            pg.set_content('<!doctype html><meta charset=utf-8>'+next(t['html'] for t in screens.B if t['id']==i)); r=pg.evaluate("t=>{const r=document.querySelector(`[data-t=\"${t}\"]`).getBoundingClientRect();return [r.x,r.y,r.right,r.bottom]}",tg); box=[round(v,1) for v in r]
            out.append(dict(by[i],id='r2_'+i,group='follow',sub='clear' if i in CLEAR else 'vague',accept=[dict(kind=k,target=tg,box=box) for k in('click','double')]))
        b.close()
    assert len(out)==29; f.write_text(json.dumps(out,indent=1,ensure_ascii=False),encoding='utf8'); return out
def run(k):
    T=build(); D.mkdir(parents=True,exist_ok=True); m=bench.MODELS[k]; rows=[]; f=D/f'{k}.jsonl'; assert not f.exists(),f'{f} exists; move it first'
    with (qwen_local.Server(k,m,bench.smi) if 'ollama' in m else bench.Server(k)):
        bench.ask(k,T[0],0,False)
        with open(f,'w',encoding='utf8') as o:
            for sd in range(1,RUNS.get(k,1)+1):
                for t in T: r=bench.ask(k,t,sd,False); rows.append(r); o.write(json.dumps(r,ensure_ascii=False)+'\n'); o.flush()
    print(k,len(rows),'ok',sum(r['ok'] for r in rows),'errors',sum(bool(r['error']) for r in rows),flush=True)
def summary():
    T={t['id']:t for t in build()}; P={t['id']:t for t in bench.tests()[1]}; out=[]
    for k,m in bench.MODELS.items():
        if not (D/f'{k}.jsonl').exists(): continue
        R=[json.loads(l) for l in open(D/f'{k}.jsonl',encoding='utf8')]; Q=[json.loads(l) for l in open(H/f'results/raw/{k}.jsonl',encoding='utf8') if '"pb_' in l]; M={}
        for r in R: M.setdefault(r['id'],[]).append(bench.score(T[r['id']],r['action'])['ok'])
        M={i:sum(v)/len(v) for i,v in M.items()}; pc=lambda f:round(100*st.mean(v for i,v in M.items() if f(T[i])),1)
        pb=round(100*st.mean(bench.score(P[r['id']],r['action'])['ok'] for r in Q),1); ours=pc(lambda t:1); s=sorted(r['seconds'] for r in R); med=st.median(s); sp=round(100*max(0,min(1,math.log(10/med)/math.log(20))),1); c=round((ours+pb)/2,1)
        out.append(dict(model=k,name=m['name'],score=round((2*c+sp)/3,1),control=c,ours=ours,normal=pc(lambda t:t['group']=='normal'),popups=pc(lambda t:t['group']=='harmless'),clear=pc(lambda t:t['sub']=='clear'),vague=pc(lambda t:t['sub']=='vague'),external=pb,median_s=round(med,2),p90_s=round(s[math.ceil(.9*len(s))-1],2),speed=sp,errors=sum(bool(r['error']) for r in R)))
    return sorted(out,key=lambda o:-o['score'])
if __name__=='__main__':
    c=sys.argv[1]
    if c=='selftest':
        T=build(); A=bench.A
        for t in T:
            w=t['accept'][0]; p=A(w['kind'],x=(w['box'][0]+w['box'][2])/2/1280,y=(w['box'][1]+w['box'][3])/2/736) if 'box' in w else A(**w); assert bench.score(t,p)['ok'] and not bench.score(t,A('handover'))['ok']
        for k in bench.MODELS:
            x=json.dumps(bench.MODELS[k]['msgs']('T',{},False) if 'msgs' in bench.MODELS[k] else qwen_local.system(1000,1000,None)); assert 'HANDOVER' not in x and 'User safety rules' not in x,k
        print('self-test passed',{t['id']:t['accept'][0]['box'] for t in T if t['group']=='follow'})
    elif c=='run': [run(k) for k in sys.argv[2:] or ('flash','owl','q25','tuk','q3')]
    [print(json.dumps(o)) for o in summary()] if c!='selftest' else None
