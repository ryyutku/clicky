"""Fetches one layer's original Holo weights and checks which row order the June GGUF uses."""
import sys,json,struct,urllib.request,numpy as np; sys.path.insert(0,'tools/src/gguf-py')
from gguf import GGUFReader,quants
B='https://huggingface.co/Hcompany/Holo-3.1-4B/resolve/8c88265a5a159bfd1492db9243733dd2e6e04a6e/'
idx=json.load(open('logs/holo_index_not_used.json'))['weight_map']
def rng(f,a,b): return urllib.request.urlopen(urllib.request.Request(B+f,headers={'Range':f'bytes={a}-{b-1}'}),timeout=90).read()
def tensor(n):
    f=idx[n]; h=struct.unpack('<Q',rng(f,0,8))[0]; m=json.loads(rng(f,8,8+h))[n]; a,b=m['data_offsets']; raw=rng(f,8+h+a,8+h+b)
    x=np.frombuffer(raw,'<u2').astype('<u4')<<16; assert m['dtype'].startswith('BF16'),m['dtype']; return x.view('<f4').reshape(m['shape'])
g={t.name:t for t in GGUFReader('models/Holo-3.1-4B-GGUF/Holo-3.1-4B.Q4_K_M.gguf').tensors}
def gg(n): t=g[n]; return quants.dequantize(t.data,t.tensor_type).reshape([int(x) for x in t.shape][::-1])
tile=lambda x,hd=128,k=16,v=2: x.reshape(k,v,hd,-1).transpose(1,0,2,3).reshape(x.shape)
cor=lambda a,b: float(np.corrcoef(a[::7].ravel(),b[::7].ravel())[0,1])
p=next(k for k in idx if k.endswith('layers.0.linear_attn.in_proj_z.weight'))[:-len('in_proj_z.weight')]
z=tensor(p+'in_proj_z.weight'); G=gg('blk.0.attn_gate.weight'); print('gate: same order',round(cor(z,G),4),'tiled',round(cor(tile(z),G),4))
q=tensor(p+'in_proj_qkv.weight'); Q=gg('blk.0.attn_qkv.weight'); print('qkv v-part: same order',round(cor(q[4096:],Q[4096:]),4),'tiled',round(cor(tile(q[4096:]),Q[4096:]),4),'| q,k part',round(cor(q[:4096],Q[:4096]),4))
o=tensor(p+'out_proj.weight'); O=gg('blk.0.ssm_out.weight'); print('out: same order',round(cor(o,O),4),'tiled cols',round(cor(tile(o.T).T,O),4))
