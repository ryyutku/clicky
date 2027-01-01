"""Request function from speed_owl.py, for reuse."""
import bench,round2,base64,io,json,time,urllib.request,statistics as st
from PIL import Image
PRE='<tool_call>\n{"name": "computer_use", "arguments": {"action": "'
m=bench.MODELS['owl']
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
