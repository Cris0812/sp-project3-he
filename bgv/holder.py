import json
from pathlib import Path

import numpy as np
from Pyfhel import PyCtxt, Pyfhel

from common.io_utils import read_blobs, write_blobs

N = 2 ** 14
# t_bits: tamanho (em bits) do módulo de texto claro t. O BGV é exato, mas calcula MÓDULO t:
# se um resultado for >= t, "dá a volta" e fica errado. A soma dos quadrados dos salários chega a
# ≈ 2,8e12 com 50 000 linhas. 40 bits (≈ 1,1e12) NÃO chega; 44 bits (≈ 1,76e13) chega.
T_BITS = 44
CHUNK = N // 2

BASE = Path(__file__).resolve().parent
DEFAULT_HOLDER_DIR = BASE / "holder"
DEFAULT_SHARED_DIR = BASE / "shared"
DEFAULT_METADATA_PATH = DEFAULT_HOLDER_DIR / "metadata.json"

_metadata_paths = {}


def make_context():
    context = Pyfhel()
    context.contextGen(scheme="bgv", n=N, t_bits=T_BITS)
    context.keyGen()
    context.relinKeyGen()
    context.rotateKeyGen()
    return context


def save_keys(context, holder_dir=None, shared_dir=None):
    """Guarda a chave secreta no Holder e apenas material público no Analyzer."""
    holder_dir = DEFAULT_HOLDER_DIR if holder_dir is None else holder_dir
    shared_dir = DEFAULT_SHARED_DIR if shared_dir is None else shared_dir
    holder_dir, shared_dir = Path(holder_dir), Path(shared_dir)
    holder_dir.mkdir(parents=True, exist_ok=True)
    shared_dir.mkdir(parents=True, exist_ok=True)
    (holder_dir / "secret.key").write_bytes(context.to_bytes_secret_key())
    (shared_dir / "context.ctx").write_bytes(context.to_bytes_context())
    (shared_dir / "public.key").write_bytes(context.to_bytes_public_key())
    (shared_dir / "relin.key").write_bytes(context.to_bytes_relin_key())
    (shared_dir / "rotate.key").write_bytes(context.to_bytes_rotate_key())
    _metadata_paths[id(context)] = holder_dir / "metadata.json"


def load_secret(holder_dir=None, shared_dir=None):
    holder_dir = DEFAULT_HOLDER_DIR if holder_dir is None else holder_dir
    shared_dir = DEFAULT_SHARED_DIR if shared_dir is None else shared_dir
    holder_dir, shared_dir = Path(holder_dir), Path(shared_dir)
    context = Pyfhel()
    context.from_bytes_context((shared_dir / "context.ctx").read_bytes())
    context.from_bytes_public_key((shared_dir / "public.key").read_bytes())
    context.from_bytes_secret_key((holder_dir / "secret.key").read_bytes())
    _metadata_paths[id(context)] = holder_dir / "metadata.json"
    return context


def plain_modulus(context):
    """Obtém o módulo de texto claro escolhido pelo Pyfhel."""
    return int(context.get_plain_modulus())


def _metadata_path(context):
    return _metadata_paths.get(id(context), DEFAULT_METADATA_PATH)


def _data_filename(result_filename):
    result_name = Path(result_filename).name
    if result_name.endswith("_result.bin"):
        return result_name.removesuffix("_result.bin") + "_data.bin"
    return "enc_data.bin"


def _read_n(metadata_path, result_filename):
    data_filename = _data_filename(result_filename)
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError(
            f"Não existe metadado para '{data_filename}' em {metadata_path}; "
            "indique o argumento n em decrypt(..., n=...)."
        ) from error
    if "n" in metadata:  # formato antigo
        return int(metadata["n"])

    try:
        return int(metadata[data_filename]["n"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            f"Não existe metadado para '{data_filename}' em {metadata_path}; "
            "indique o argumento n em decrypt(..., n=...)."
        ) from error


def _save_n(metadata_path, encrypted_filename, n):
    metadata = {}
    if metadata_path.exists():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if "n" in metadata:  # migração do formato antigo
            metadata = {"enc_data.bin": {"n": int(metadata["n"])}}
    metadata[Path(encrypted_filename).name] = {"n": n}
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(json.dumps(metadata), encoding="utf-8")


def encrypt(values, filename, ctx=None):
    if ctx is None:
        required = [
            DEFAULT_HOLDER_DIR / "secret.key",
            DEFAULT_SHARED_DIR / "context.ctx",
            DEFAULT_SHARED_DIR / "public.key",
            DEFAULT_SHARED_DIR / "relin.key",
            DEFAULT_SHARED_DIR / "rotate.key",
        ]
        if not all(path.exists() for path in required):
            ctx = make_context()
            save_keys(ctx)
        else:
            ctx = load_secret()

    values_array = np.array(values, dtype=np.int64)
    chunks = [values_array[i:i + CHUNK] for i in range(0, len(values_array), CHUNK)]
    write_blobs(filename, [ctx.encryptBGV(chunk).to_bytes() for chunk in chunks])

    _save_n(_metadata_path(ctx), filename, len(values))


def decrypt(filename, ctx=None, n=None):
    if ctx is None:
        ctx = load_secret()
    if n is None:
        n = _read_n(_metadata_path(ctx), filename)

    total, sum_sq = [
        int(ctx.decryptBGV(PyCtxt(pyfhel=ctx, bytestring=blob))[0])
        for blob in read_blobs(filename)
    ]
    modulus = plain_modulus(ctx)
    total %= modulus
    sum_sq %= modulus
    mean = total / n
    variance = sum_sq / n - mean ** 2
    print(
        f"n = {n}\nsoma = {total}\nmedia = {mean:.2f}\nvariancia = {variance:.2f}"
    )
    return {
        "n": n,
        "mean": mean,
        "variance": variance,
        "sum": total,
        "sum_sq": sum_sq,
    }