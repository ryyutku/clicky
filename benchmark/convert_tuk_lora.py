"""Converts tuk-cua's LoRA add-on to llama.cpp format, using the converter's own no-MTP switch (the add-on has no MTP parts)."""
import sys,runpy,pathlib
S=pathlib.Path(__file__).parent/'tools/src'; sys.path[:0]=[str(S),str(S/'gguf-py')]
from conversion import qwen
qwen._QwenMtpMixin.no_mtp=True
for c in vars(qwen).values():  # keep two linear-attention parts separate, as in the June 2026 Holo GGUF
    if isinstance(c,type) and issubclass(c,qwen._LinearAttentionVReorderBase): c._SHARED_INPUT_MERGES=()
sys.argv=['convert','--base','models/holo-config','--outtype','f16','--outfile','models/tuk-cua-4B/tuk-cua-4B-lora-f16.gguf','models/tuk-cua-4B/adapter']
runpy.run_path(str(S/'convert_lora_to_gguf.py'),run_name='__main__')
