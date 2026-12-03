import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from common.dataset import load_column

import analyzer
import holder

BASE = Path(__file__).resolve().parent
HOLDER_DIR = BASE / "holder"
SHARED_DIR = BASE / "shared"
HOLDER_DIR.mkdir(exist_ok=True)
SHARED_DIR.mkdir(exist_ok=True)


def measured(label, function):
    start = time.perf_counter()
    result = function()
    print(label, round(time.perf_counter() - start, 2), "s")
    return result


values = load_column()
context = measured("keygen", holder.make_context)
measured(
    "save_keys",
    lambda: holder.save_keys(
        context,
        HOLDER_DIR / "holder_secret.ctx",
        SHARED_DIR / "public.ctx",
    ),
)
measured("encrypt", lambda: holder.encrypt(values, SHARED_DIR / "enc_data.bin", context))
public_context = measured(
    "analyzer_load", lambda: analyzer.load_public(SHARED_DIR / "public.ctx")
)
measured(
    "analyzer_compute",
    lambda: analyzer.analyze_with_context(
        SHARED_DIR / "enc_data.bin", SHARED_DIR / "enc_result.bin", public_context
    ),
)
secret_context = measured(
    "holder_load_secret", lambda: holder.load_secret(HOLDER_DIR / "holder_secret.ctx")
)
measured(
    "decrypt",
    lambda: holder.decrypt(SHARED_DIR / "enc_result.bin", secret_context, len(values)),
)
