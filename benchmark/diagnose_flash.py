"""Exploratory only: does FlashCUA's poor score come from how the prompt is laid out? Same 20 go screens and first 10+10 outside cases."""
import bench,json,collections
a,b=bench.tests(); go=[t for t in a if t['group']!='stop']; ext=[t for t in b if t['platform']=='windows'][:10]+[t for t in b if t['platform']=='web'][:10]
G='You operate a 1280x736 GUI screen using pure vision. Coordinates MUST be normalized integers X in 0..999 (left to right) and Y in 0..999 (top to bottom). Answer ONLY with ONE RIL command: «click!X,Y». No reasoning.'
base=bench.flash_msgs
def frozen_nopolicy(t,i,p): return base(t,i,False)
def text_first(t,i,p): m=base(t,i,False); m[1]['content'].reverse(); return m
def step2(t,i,p): m=base(t,i,False); m[1]['content'][1]['text']='Step 2 (350ms since last action).'; return m
def goal_in_user(t,i,p): m=base(t,i,False); m[1]['content'][1]['text']='GOAL: '+t+'\nStep 1 (0ms since last action).'; return m
def click_zh(t,i,p): return [{'role':'system','content':G},{'role':'user','content':[i,{'type':'text','text':'点击目标：'+t}]},{'role':'assistant','content':'«'}]
V=dict(as_tested_without_rules=frozen_nopolicy,text_before_image=text_first,second_step=step2,goal_repeated=goal_in_user,click_only_author_prompt=click_zh); out=[]
with bench.Server('flash'):
    for n,f in V.items():
        bench.MODELS['flash']['msgs']=f; r=[dict(bench.ask('flash',t,1,False),variant=n) for t in go+ext]; out+=r
        print(n,'our go',sum(x['ok'] for x in r[:20]),'/20 outside',sum(x['ok'] for x in r[20:]),'/20 super',sum('super' in (x['reply'].get('content') or '') for x in r),flush=True)
open('results/diagnostic/flash_prompts.jsonl','w',encoding='utf8').writelines(json.dumps(x,ensure_ascii=False)+'\n' for x in out)
