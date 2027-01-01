"""How long does our own Python code take per step, apart from the model and deliberate waits? Uses a saved test screenshot; nothing is clicked."""
import sys,time,json,pathlib,statistics as st,base64
H=pathlib.Path(__file__).parent; sys.path.insert(0,str(H.parent/'prototype'))
from PIL import Image,ImageChops,ImageGrab
import models
cfg=models.load_config()['models']['gui-owl']; d=models.HERE/'runs/20261231_220046_010'; im=Image.open(d/'03.jpg').convert('RGB').resize((1920,1080)); im.load()
L=[json.loads(x) for x in open(d/'steps.jsonl',encoding='utf8')]; S=[x for x in L if 'step' in x]; ad=models.ADAPTERS['owl'](cfg); pic=models.picture(im,1280)
hist=[models.Step(pic,s['reply'],(s['action'] or {}).get('note',''),'') for s in S[:4]]
def t(f,n=30):
    v=[]
    for _ in range(n): a=time.perf_counter(); f(); v.append((time.perf_counter()-a)*1000)
    return round(st.median(v),2)
out={'take screenshot (not kept)':t(lambda:ImageGrab.grab(),15),'shrink + JPEG + base64':t(lambda:models.picture(im,1280)),'build request':t(lambda:json.dumps(ad.body('x',hist,pic,[])).encode()),'read reply':t(lambda:ad.parse({'content':S[0]['reply']}),200),'compare two screens':t(lambda:ImageChops.difference(im.convert('L'),im.convert('L')).getextrema()),'small compare':t(lambda:im.convert('L').resize((160,90)))}
out['total']=round(sum(out.values()),1); print(json.dumps(out,indent=1)); (H/'results/diagnostic/overhead.json').write_text(json.dumps(out,indent=1))
