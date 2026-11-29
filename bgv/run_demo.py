import sys, time
from pathlib import Path
sys.path.insert(0, "..")
from common.dataset import load_column
import holder, analyzer

BASE = Path(__file__).resolve().parent
H = BASE / "holder"
S = BASE / "shared"
H.mkdir(exist_ok=True); S.mkdir(exist_ok=True)

vals = load_column()

t = time.time(); HE = holder.make_context(); print("keygen", round(time.time()-t, 2), "s")
holder.save_keys(HE, H, S)

t = time.time(); holder.encrypt(vals, S / "enc_data.bin", HE); print("encrypt", round(time.time()-t, 2), "s")
t = time.time(); analyzer.analyze(S / "enc_data.bin", S / "enc_result.bin", S); print("analyze", round(time.time()-t, 2), "s")
t = time.time(); holder.decrypt(S / "enc_result.bin", holder.load_secret(H, S), len(vals)); print("decrypt", round(time.time()-t, 2), "s")