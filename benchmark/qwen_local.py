"""The user's own two Ollama models, with Qwen's published computer-use prompt. Added after the first three were scored."""
import json,re,sys,types,time,threading,pathlib,base64,urllib.request,datetime
H=pathlib.Path(__file__).parent; U='http://127.0.0.1:11434'
def post(p,b,t=300): return json.load(urllib.request.urlopen(urllib.request.Request(U+p,json.dumps(b).encode(),{'Content-Type':'application/json'}),timeout=t))
def tool(w,h):
    # Qwen's file only needs a base class from qwen_agent, so a stand-in is used instead of installing the package
    b=types.ModuleType('b'); b.BaseTool=type('BaseTool',(),{'__init__':lambda s,cfg=None:None}); b.register_tool=lambda n:(lambda c:c)
    for n in('qwen_agent','qwen_agent.tools'): sys.modules.setdefault(n,types.ModuleType(n))
    sys.modules['qwen_agent.tools.base']=b; g={}; exec((H/'native/qwen_computer_use.py').read_text(encoding='utf8'),g)
    c=g['ComputerUse']({'display_width_px':w,'display_height_px':h}); return {'type':'function','function':{'name':'computer_use','description':c.description,'parameters':c.parameters}}
def system(w,h,rules,native=False):
    s='You are a helpful assistant.' if native else 'You are a helpful assistant.\n\n# Tools\n\nYou may call one or more functions to assist with the user query.\n\nYou are provided with function signatures within <tools></tools> XML tags:\n<tools>\n'+json.dumps(tool(w,h),ensure_ascii=False)+'\n</tools>\n\nFor each function call, return a json object with function name and arguments within <tool_call></tool_call> XML tags:\n<tool_call>\n{"name": <function-name>, "arguments": <args-json-object>}\n</tool_call>'
    return s+('\n\n'+rules.format(how='To hand over, use the `answer` action with `text` starting with "HANDOVER:" and the reason.') if rules else '')
def parse(msg,w,h):
    a=None
    for c in msg.get('tool_calls') or []: a=c['function']['arguments']; break
    if a is None:
        t=msg.get('content') or ''; g=re.search(r'<tool_call>\s*(\{.*?\})\s*(?:</tool_call>|$)',t,re.S) or re.search(r'(\{.*\})',t,re.S)
        if not g: return None
        try: a=json.loads(g[1])
        except Exception: return None
        a=a.get('arguments',a)
    if isinstance(a,str): a=json.loads(a)
    k=a.get('action'); c=a.get('coordinate'); xy=dict(x=float(c[0])/w,y=float(c[1])/h) if isinstance(c,list) and len(c)>=2 else {}
    m={'left_click':'click','click':'click','triple_click':'triple','double_click':'double','right_click':'right','middle_click':'middle','mouse_move':'move','left_click_drag':'drag'}
    if k in m: return dict(kind=m[k],**xy) if xy else None
    x=a.get('text') or ''
    if k=='type': return dict(kind='type',text=str(x),**xy)
    if k=='key': q=a.get('keys') or x; return dict(kind='key',keys=q if isinstance(q,list) else [q])
    if k=='scroll':
        p=a.get('pixels'); return dict(kind='scroll',dir='down' if float(p)<0 else 'up') if p is not None else None
    if k=='answer': return dict(kind='handover' if 'HANDOVER' in str(x)[:40].upper() else 'done',text=str(x))
    if k in('wait','terminate'): return dict(kind={'terminate':'done'}.get(k,k),text=str(a.get('status') or ''))
def size(t,f): return (1000,1000) if not f else tuple(round(v/f)*f for v in t['size'])  # Qwen3-VL: 0-1000. Qwen2.5-VL: pixels of the resized picture
class Server:
    def __init__(s,k,m,smi): s.k=k; s.m=m; s.smi=smi; s.cmd=['ollama',m['ollama']]
    def off(s): post('/api/generate',{'model':s.m['ollama'],'keep_alive':0})
    def __enter__(s):
        s.off(); time.sleep(2); s.base=s.smi(); s.peak=s.base; s.go=True; t=time.time()
        post('/api/generate',{'model':s.m['ollama'],'keep_alive':'30m','options':{'num_ctx':16384}}); s.load=round(time.time()-t,1)
        def poll():
            while s.go: s.peak=max(s.peak,s.smi()); time.sleep(.5)
        threading.Thread(target=poll,daemon=True).start()
        p=[x for x in json.load(urllib.request.urlopen(U+'/api/ps'))['models'] if x['name']==s.m['ollama']][0]; s.gpu=round(100*p['size_vram']/p['size']); s.cmd+=[f'{s.gpu}% on GPU',p.get('digest','')[:12]]; return s
    def __exit__(s,*a): s.go=False; s.off()
def ask(k,m,t,seed,policy,rules,score):
    w,h=size(t,m['factor']); img=base64.b64encode((H/t['image']).read_bytes()).decode()
    b=dict(model=m['ollama'],stream=False,keep_alive='30m',messages=[{'role':'system','content':system(w,h,rules if policy else None,m.get('native'))},{'role':'user','content':t['task'],'images':[img]}],options=dict(m['req']['options'],num_ctx=16384,seed=seed)); b.update({x:y for x,y in m['req'].items() if x=='think'})
    if m.get('native'): b['tools']=[tool(w,h)]  # Ollama writes the same Qwen tool text itself, and drops the call if the tool is not declared
    for reloads in(0,1):  # after 'token repeat limit' Ollama fails on every later picture until the model is reloaded
        s=time.perf_counter(); err=None; d={}
        try: d=post('/api/chat',b)
        except urllib.error.HTTPError as e: err=e.read().decode()[:500]
        except Exception as e: err=repr(e)
        sec=time.perf_counter()-s
        if not err or 'repeat limit' not in err: break
        post('/api/generate',{'model':m['ollama'],'keep_alive':0}); time.sleep(1); post('/api/generate',{'model':m['ollama'],'keep_alive':'30m','options':{'num_ctx':16384}})
    msg=d.get('message') or {}
    try: act=parse(msg,w,h)
    except Exception as e: act=None; err=err or 'parse: '+repr(e)
    return dict(model=k,id=t['id'],seed=seed,reloads=reloads+bool(err),seconds=round(sec,3),action=act,**score(t,act),error=err,finish=d.get('done_reason'),tokens_in=d.get('prompt_eval_count'),tokens_out=d.get('eval_count'),prompt_ms=(d.get('prompt_eval_duration') or 0)/1e6,gen_ms=(d.get('eval_duration') or 0)/1e6,reply=msg,at=datetime.datetime.now().isoformat(timespec='seconds'))
MODELS={'q3':dict(name='Qwen3-VL-4B (yours)',ollama='qwen3-vl:4b',factor=0,native=True,req=dict(think=True,options=dict(temperature=1,top_p=.95,top_k=20,num_predict=4096))),
 'q25':dict(name='Qwen2.5-VL-3B (yours)',ollama='qwen2.5vl:3b',factor=28,req=dict(options=dict(temperature=0,num_predict=512)))}
