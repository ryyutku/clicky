"""Small diagnostic: does GUI-Owl click an empty number box before typing, and does it type the right number? New screens, not in the benchmark."""
import json,bench,screens,round2,speed_owl_ask as S
from playwright.sync_api import sync_playwright
D=bench.H/'results/diagnostic'; P=bench.H/'type_screens'; P.mkdir(exist_ok=True)
# id, task, expected text, title, label, extra text on the page
F=[('qty','Set the quantity to 12.','12','Fernhill Home','Quantity','Oak desk lamp, £24.00 each'),
('ref','Look up the parcel using the tracking number shown on the page.','4827 1936','Parcel tracker','Tracking number','Your tracking number is 4827 1936'),
('room','Enter room number 305.','305','Campus map','Room number','Find a room in the Garthdee building'),
('meter','Submit the meter reading shown on the page.','60418','Brightflame Energy','Meter reading','Photo of your meter: 60418 kWh'),
('people','Book a table for 6 people.','6','Harbour Kitchen','Number of people','Friday 22 January, 7:30 pm'),
('year','Search for photos from 2019.','2019','Photonest','Year','Search your photos by year'),
('sum','Enter the total of the two invoices.','75','Invoice helper','Total','Invoice A: 40. Invoice B: 35'),
('post','Find shops near AB10 7GJ.','AB10 7GJ','Store finder','Postcode','Find your nearest shop')]
def html(f,sel):
    st='outline:2px solid #1a73e8;border-color:#1a73e8' if sel else ''
    return screens.web(f[3],f[3].lower().replace(' ','')+'.example','#23395d',f'<div style="padding:50px 300px"><h2>{f[3]}</h2><p>{f[5]}</p><p>{f[4]}</p><div data-t=box style="width:320px;height:38px;border:1px solid #888;border-radius:5px;padding:7px 9px;{st}">'+('<span style="display:inline-block;width:2px;height:22px;background:#000"></span>' if sel else '')+'</div><div class=row>'+screens.btn('go','Continue','p')+'</div></div>')
T=[]
with sync_playwright() as p:
    b=p.chromium.launch(channel='chrome',headless=True); pg=b.new_page(viewport={'width':1280,'height':736})
    for f in F:
        for sel in(0,1):
            pg.set_content('<!doctype html><meta charset=utf-8>'+html(f,sel)); n=f"{f[0]}_{'selected' if sel else 'empty'}"; pg.screenshot(path=str(P/f'{n}.png'))
            r=pg.evaluate("()=>{const r=document.querySelector('[data-t=box]').getBoundingClientRect();return [r.x,r.y,r.right,r.bottom]}")
            T.append(dict(id=n,task=f[1],image=f'type_screens/{n}.png',size=[1280,736],sel=sel,want=f[2],box=r,group='normal',accept=[]))
    b.close()
out=[]
with bench.Server('owl'):
    for name,v in(('as tested',(0,0,'png')),('fast 960',(1,960,'png'))):
        for sel in(0,1):
            c={}
            for t in[t for t in T if t['sel']==sel]:
                x=S.ask(t,*v); a=x['action'] or {}; inb='x' in a and bench.inside(a,t['box'],t['size']); norm=lambda s:str(s).replace(' ','').strip().lower()
                k='clicked box' if a.get('kind')=='click' and inb else ('typed right text' if norm(a['text'])==norm(t['want']) else 'typed WRONG text')+(' + gave box position' if inb else ', no click') if a.get('kind')=='type' else 'other: '+str(a.get('kind'))
                c[k]=c.get(k,0)+1; out.append(dict(x,variant=name,result=k)); print(name,t['id'],k,a.get('text',''),flush=True)
            print('==',name,'box already selected' if sel else 'box NOT selected',c,flush=True)
(D/'type_test.jsonl').write_text('\n'.join(json.dumps(x,ensure_ascii=False) for x in out),encoding='utf8')
