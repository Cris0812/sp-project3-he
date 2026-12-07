import subprocess
import sys
from pathlib import Path

import pytest

pytest.importorskip("tenseal")

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = r"""
import gc
import json
import math
import sys
from pathlib import Path

from ckks import analyzer, holder

values = [1500 + 37 * index for index in range(100)]
second_values = values[:37]
base = Path(sys.argv[1])
holder_dir, shared_dir = base / "holder", base / "shared"
context = holder.make_context()
holder.save_keys(
    context,
    holder_dir / "holder_secret.ctx",
    shared_dir / "public.ctx",
)
holder.DEFAULT_HOLDER_DIR = holder_dir
holder.DEFAULT_SHARED_DIR = shared_dir
holder.DEFAULT_SECRET_PATH = holder_dir / "holder_secret.ctx"
holder.DEFAULT_PUBLIC_PATH = shared_dir / "public.ctx"
holder.DEFAULT_METADATA_PATH = holder_dir / "metadata.json"
holder.load_secret = lambda *args: context

encrypted = shared_dir / "enc_data.bin"
result_path = shared_dir / "enc_result.bin"
second_encrypted = shared_dir / "subset_data.bin"
second_result = shared_dir / "subset_result.bin"
holder.encrypt(values, encrypted)
holder.encrypt(second_values, second_encrypted)
assert all("secret" not in path.name for path in shared_dir.iterdir())
public_context = analyzer.load_public(shared_dir / "public.ctx")
analyzer.analyze_with_context(encrypted, result_path, public_context)
analyzer.analyze_with_context(second_encrypted, second_result, public_context)
del public_context
gc.collect()

def check(result, expected):
    true_mean = sum(expected) / len(expected)
    true_variance = (
        sum(value * value for value in expected) / len(expected) - true_mean ** 2
    )
    assert set(result) == {"n", "mean", "variance"}
    assert result["n"] == len(expected)
    assert math.isclose(result["mean"], true_mean, rel_tol=1e-6)
    assert math.isclose(result["variance"], true_variance, rel_tol=1e-6)

check(holder.decrypt(result_path), values)
check(holder.decrypt(second_result), second_values)
metadata = json.loads((holder_dir / "metadata.json").read_text(encoding="utf-8"))
assert metadata["enc_data.bin"] == {"n": len(values)}
assert metadata["subset_data.bin"] == {"n": len(second_values)}

legacy_metadata = base / "legacy_metadata.json"
legacy_metadata.write_text(json.dumps({"n": len(values)}), encoding="utf-8")
holder._metadata_paths[id(context)] = legacy_metadata
check(holder.decrypt(result_path, context), values)
legacy_metadata.write_text("{}", encoding="utf-8")
try:
    holder.decrypt(result_path, context)
except ValueError as error:
    assert "indique o argumento n" in str(error)
else:
    raise AssertionError("decrypt devia falhar sem o metadado de n")
"""


def test_two_complete_flows_and_metadata(tmp_path):
    completed = subprocess.run(
        [sys.executable, "-c", SCRIPT, str(tmp_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_default_parameterization_for_100_values(tmp_path, monkeypatch):
    from ckks import holder

    context_calls = []
    encrypted_chunks = []

    class FakeContext:
        def generate_galois_keys(self):
            pass

    class FakeVector:
        def serialize(self):
            return b"encrypted"

    def fake_context(scheme, **kwargs):
        context_calls.append((scheme, kwargs))
        return FakeContext()

    def fake_vector(context, values):
        encrypted_chunks.append(values)
        return FakeVector()

    monkeypatch.setattr(holder.ts, "context", fake_context)
    monkeypatch.setattr(holder.ts, "ckks_vector", fake_vector)
    monkeypatch.setattr(holder, "write_blobs", lambda *args: None)
    monkeypatch.setattr(holder, "_save_n", lambda *args: None)

    context = holder.make_context()
    values = list(range(100))
    holder.encrypt(values, tmp_path / "data.bin", context)

    assert context_calls == [
        (
            holder.ts.SCHEME_TYPE.CKKS,
            {
                "poly_modulus_degree": 16384,
                "coeff_mod_bit_sizes": [60, 50, 50, 60],
            },
        )
    ]
    assert context.global_scale == 2 ** 50
    assert len(encrypted_chunks) == 1
    assert len(encrypted_chunks[0]) == 100
    assert encrypted_chunks[0][-1] == 99 / holder.SCALE_DIV
