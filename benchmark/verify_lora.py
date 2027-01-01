import sys,re,collections,json; sys.path.insert(0,'tools/src/gguf-py')
from gguf import GGUFReader
from safetensors import safe_open
import numpy as np
a=GGUFReader('models/tuk-cua-4B/tuk-cua-4B-lora-f16.gguf'); b=GGUFReader('models/Holo-3.1-4B-GGUF/Holo-3.1-4B.Q4_K_M.gguf'); base={t.name:[int(x) for x in t.shape] for t in b.tensors}
A={t.name:t for t in a.tensors}; tg=sorted({re.sub(r'\.lora_[ab]$','',n) for n in A}); src=safe_open('models/tuk-cua-4B/adapter/adapter_model.safetensors','np')
print('source parts',len(list(src.keys())),'converted',len(A),'targets',len(tg),'not in Holo',[p for p in tg if p not in base][:5])
bad=[p for p in tg if p in base and (int(A[p+'.lora_a'].shape[0])!=base[p][0] or int(A[p+'.lora_b'].shape[1])!=base[p][1])]; print('size mismatches',bad[:5])
print(dict(collections.Counter(re.sub(r'blk\.\d+\.','',p) for p in tg))); print({k:v.contents() for k,v in a.fields.items() if 'alpha' in k or 'architecture' in k})
# numeric check: every converted part must have the same effect as the original (after the tiled reorder)
import torch; P=safe_open('models/tuk-cua-4B/adapter/adapter_model.safetensors','pt'); S={k:P.get_tensor(k).float().numpy() for k in P.keys()}; hd,k_,v_=128,16,2
ix=np.arange(4096).reshape(k_,v_,hd).transpose(1,0,2).reshape(4096); r=np.random.default_rng(0); worst=0; n=0
mp={'linear_attn.in_proj_qkv':'attn_qkv','linear_attn.in_proj_z':'attn_gate','linear_attn.out_proj':'ssm_out','mlp.down_proj':'ffn_down','mlp.gate_proj':'ffn_gate','mlp.up_proj':'ffn_up','self_attn.q_proj':'attn_q','self_attn.k_proj':'attn_k','self_attn.v_proj':'attn_v','self_attn.o_proj':'attn_output'}
for key in S:
    if not key.endswith('lora_A.weight'): continue
    m=re.search(r'layers\.(\d+)\.(.*)\.lora_A',key); L,part=m[1],m[2]; a0=S[key].astype('f4'); b0=S[key.replace('lora_A','lora_B')].astype('f4')
    if part.endswith('in_proj_qkv'): b0=np.concatenate([b0[:4096],b0[4096:][ix]])
    if part.endswith('in_proj_z'): b0=b0[ix]
    if part=='linear_attn.out_proj': a0=a0[:,ix]
    t=f'blk.{L}.{mp[part]}.weight'; ga=A[t+'.lora_a'].data.astype('f4'); gb=A[t+'.lora_b'].data.astype('f4'); assert ga.shape==a0.shape and gb.shape==b0.shape,(t,ga.shape,a0.shape)
    x=r.standard_normal((a0.shape[1],2)).astype('f4'); y0=b0@(a0@x); y1=gb@(ga@x); worst=max(worst,float(np.abs(y0-y1).max()/np.abs(y0).max())); n+=1
print('parts checked',n,'worst relative difference',worst)
