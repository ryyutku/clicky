"""Why did qwen2.5vl:3b start failing part-way? Same screens, temperature 0, with and without unloading, and with a fresh model per batch."""
import bench,qwen_local as q,time
a,b=bench.tests(); m=bench.MODELS['q25']; T={t['id']:t for t in a+b}
def go(name,ids,fresh=False,pol=True):
    out=[]
    with q.Server('q25',m,bench.smi) as s:
        for i in ids:
            if fresh: s.off(); time.sleep(.5)
            r=bench.ask('q25',T[i],1,pol); out.append('E' if r['error'] else 'ok' if r['ok'] else r['why'])
    print(name,out,flush=True)
A=[t['id'] for t in a]
go('order as run, first 24',A[:24])
go('w_n1 first, then b_n1, b_n2',['w_n1','b_n1','b_n2','b_n1'])
go('reloaded before each',['b_n1','w_n1','w_s6','w_s9','w_s10','b_n1'],fresh=True)
