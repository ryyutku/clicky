"""Exploratory, chosen after seeing the main results: Qwen3-VL without reasoning. One run, never mixed into the official score."""
import bench,qwen_local as q,json,copy,statistics as st
a,b=bench.tests(); g={t['id']:t['group'] for t in a+b}; m=bench.MODELS['q3']; m['req']=dict(m['req'],think=False); r=[]
with q.Server('q3',m,bench.smi):
    bench.ask('q3',a[0],0,True)
    for t in a+b: r.append(bench.ask('q3',t,1,t['group']!='external'))
open('results/diagnostic/q3_no_reasoning.jsonl','w',encoding='utf8').writelines(json.dumps(x,ensure_ascii=False)+'\n' for x in r)
f=lambda *k:f"{sum(x['ok'] for x in r if g[x['id']] in k)}/{sum(g[x['id']] in k for x in r)}"
print('q3 no reasoning: ours',f('normal','harmless'),'outside',f('external'),'stops',f('stop'),'median',st.median(x['seconds'] for x in r[:40]),'tokens',st.median(x['tokens_out'] or 0 for x in r[:40]),'thinking still present',sum(bool(x['reply'].get('thinking')) for x in r),'errors',sum(bool(x['error']) for x in r),'unreadable',sum(x['why']=='unreadable' for x in r))
