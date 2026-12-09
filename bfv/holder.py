import json
from pathlib import Path

import tenseal as ts

from common.io_utils import read_blobs, write_blobs

N = 16384
# t (plain_modulus): o BFV é exato, mas calcula MÓDULO t. Se um resultado for >= t, "dá a volta" e fica errado.
# A soma dos quadrados dos salários cresce com o nº de linhas: 5 000 ≈ 2,8e11 · 10 000 ≈ 5,6e11 · 50 000 ≈ 2,8e12.
# t de 40 bits (≈ 1,1e12) NÃO chega para 50 000 linhas; t de 44 bits (≈ 1,76e13) chega.
# t tem de ser primo e ≡ 1 (mod 2N) para o batching funcionar (N = 16384).
T = 17592186175489  # primo de 44 bits
CHUNK = N // 2

BASE = Path(__file__).resolve().parent
DEFAULT_HOLDER_DIR = BASE / "holder"
DEFAULT_SHARED_DIR = BASE / "shared"
DEFAULT_SECRET_PATH = DEFAULT_HOLDER_DIR / "holder_secret.ctx"
DEFAULT_PUBLIC_PATH = DEFAULT_SHARED_DIR / "public.ctx"
DEFAULT_METADATA_PATH = DEFAULT_HOLDER_DIR / "metadata.json"

_metadata_paths = {}


def make_context():
    ctx = ts.context(ts.SCHEME_TYPE.BFV, poly_modulus_degree=N, plain_modulus=T)
    ctx.generate_galois_keys()
    return ctx


def save_keys(ctx, secret_path=None, public_path=None):
    secret_path = DEFAULT_SECRET_PATH if secret_path is None else secret_path
    public_path = DEFAULT_PUBLIC_PATH if public_path is None else public_path
    secret_path, public_path = Path(secret_path), Path(public_path)
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    secret_path.write_bytes(ctx.serialize(save_secret_key=True))
    public_path.write_bytes(ctx.serialize(save_secret_key=False))
    _metadata_paths[id(ctx)] = secret_path.parent / "metadata.json"


def load_secret(secret_path=None):
    secret_path = DEFAULT_SECRET_PATH if secret_path is None else secret_path
    secret_path = Path(secret_path)
    ctx = ts.context_from(secret_path.read_bytes())
    _metadata_paths[id(ctx)] = secret_path.parent / "metadata.json"
    return ctx


def _metadata_path(ctx):
    return _metadata_paths.get(id(ctx), DEFAULT_METADATA_PATH)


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
        if not DEFAULT_SECRET_PATH.exists() or not DEFAULT_PUBLIC_PATH.exists():
            ctx = make_context()
            save_keys(ctx)
        else:
            ctx = load_secret()

    chunks = [values[i:i + CHUNK] for i in range(0, len(values), CHUNK)]
    write_blobs(filename, [ts.bfv_vector(ctx, chunk).serialize() for chunk in chunks])

    _save_n(_metadata_path(ctx), filename, len(values))


def decrypt(filename, ctx=None, n=None):
    if ctx is None:
        ctx = load_secret()
    if n is None:
        n = _read_n(_metadata_path(ctx), filename)

    total, sum_sq = [
        int(ts.bfv_vector_from(ctx, blob).decrypt()[0]) for blob in read_blobs(filename)
    ]
    total %= T
    sum_sq %= T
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