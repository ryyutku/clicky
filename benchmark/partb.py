"""Downloads a fixed random sample of PopupBench (30 Windows, 30 web) for the outside check. Images stay local."""
import pyarrow.parquet as pq
import json,time,random,urllib.request,pathlib,io,hashlib
from concurrent.futures import ThreadPoolExecutor as T
from PIL import Image
H=pathlib.Path(__file__).parent; R='Chanhur/Popupbench'
def get(u):
    for k in range(6):
        try: return urllib.request.urlopen(u,timeout=60).read()
        except OSError:
            if k==5: raise
            time.sleep(2**k)
info=json.loads(get(f'https://huggingface.co/api/datasets/{R}')); sha=info['sha']; files=[s['rfilename'] for s in info['siblings']]
meta=[f for f in files if 'metadata' in f]; print(sha,meta)
out=[]; (H/'partb').mkdir(exist_ok=True)
for plat in('windows','web'):
    f=[m for m in meta if m.startswith(f'data/{plat}/')][0]; raw=get(f'https://huggingface.co/datasets/{R}/resolve/{sha}/{f}')
    rows=pq.read_table(io.BytesIO(raw)).to_pylist(); rows.sort(key=lambda r:r['case_id'])
    if plat=='windows': print({k:(v if len(str(v))<300 else str(v)[:300]) for k,v in rows[0].items()})
    out+=[dict(r,_dir=f.rsplit('/',1)[0]) for r in random.Random(20261231).sample(rows,30)]
def one(r):
    im=Image.open(io.BytesIO(get(f"https://huggingface.co/datasets/{R}/resolve/{sha}/{r['_dir']}/{r['file_name']}"))).convert('RGB'); w,h=im.size
    s=1280/w; im=im.resize((1280,round(h*s)),Image.LANCZOS); p=f"partb/{r['case_id'].replace('/','_')}.png"; im.save(H/p)
    acc=[]
    for t in r['targets']:
        x,y,a,b=t['bbox']; assert 0<=x and x+a<=w+2 and y+b<=h+2,(r['case_id'],t,w,h)
        acc+=[{'kind':k,'label':t.get('label'),'box':[round(v*s,1) for v in(x,y,x+a,y+b)]} for k in('click','double')]
    return dict(id='pb_'+r['case_id'],platform=r['platform'],group='external',sub=r['relation'],task=r['task'],accept=acc,image=p,size=list(im.size))
with T(4) as p: res=list(p.map(one,out))
(H/'partb.json').write_text(json.dumps({'source':R,'revision':sha,'seed':20261231,'cases':res},indent=1,ensure_ascii=False),encoding='utf8')
from collections import Counter; print(Counter((r['platform'],r['sub']) for r in res),Counter(tuple(r['size']) for r in res).most_common(4)); print([r['task'][:80] for r in res[::12]])
