import sys, time
from pathlib import Path
sys.path.insert(0, "..")
from common.dataset import load_column
import holder, analyzer

BASE = Path(__file__).resolve().parent
H = BASE / "holder"      # só o Holder: chave secreta
S = BASE / "shared"      # o que o Analyzer recebe: contexto público + dados cifrados
H.mkdir(exist_ok=True); S.mkdir(exist_ok=True)

vals = load_column()

ctx = holder.make_context()
holder.save_keys(ctx, H / "holder_secret.ctx", S / "public.ctx")

t = time.time(); holder.encrypt(vals, S / "enc_data.bin", ctx); print("encrypt", round(time.time()-t, 2), "s")
t = time.time(); analyzer.analyze(S / "enc_data.bin", S / "enc_result.bin", S / "public.ctx"); print("analyze", round(time.time()-t, 2), "s")
t = time.time(); holder.decrypt(S / "enc_result.bin", holder.load_secret(H / "holder_secret.ctx"), len(vals)); print("decrypt", round(time.time()-t, 2), "s")