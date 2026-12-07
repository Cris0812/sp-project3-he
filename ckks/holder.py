import json
from pathlib import Path

import tenseal as ts

from common.io_utils import read_blobs, write_blobs

DEFAULT_POLY_MODULUS_DEGREE = 16384
# Primos maiores reduzem o viés de escala: ~1e-6 (40 bits) → ~1e-9 (50 bits).
DEFAULT_COEFF_MOD_BIT_SIZES = (60, 50, 50, 60)
DEFAULT_SCALE = 2 ** 50
SLOTS = DEFAULT_POLY_MODULUS_DEGREE // 2
SCALE_DIV = 1000.0  # Necessário para os valores caberem no módulo final de 60 bits.

BASE = Path(__file__).resolve().parent
DEFAULT_HOLDER_DIR = BASE / "holder"
DEFAULT_SHARED_DIR = BASE / "shared"
DEFAULT_SECRET_PATH = DEFAULT_HOLDER_DIR / "holder_secret.ctx"
DEFAULT_PUBLIC_PATH = DEFAULT_SHARED_DIR / "public.ctx"
DEFAULT_METADATA_PATH = DEFAULT_HOLDER_DIR / "metadata.json"

_metadata_paths = {}
_poly_modulus_degrees = {}


def make_context(
    poly_modulus_degree=DEFAULT_POLY_MODULUS_DEGREE,
    coeff_mod_bit_sizes=DEFAULT_COEFF_MOD_BIT_SIZES,
    scale=DEFAULT_SCALE,
):
    ctx = ts.context(
        ts.SCHEME_TYPE.CKKS,
        poly_modulus_degree=poly_modulus_degree,
        coeff_mod_bit_sizes=list(coeff_mod_bit_sizes),
    )
    ctx.global_scale = scale
    ctx.generate_galois_keys()  # necessário para sum()
    _poly_modulus_degrees[id(ctx)] = poly_modulus_degree
    return ctx


def save_keys(ctx, secret_path=None, public_path=None):
    secret_path = DEFAULT_SECRET_PATH if secret_path is None else secret_path
    public_path = DEFAULT_PUBLIC_PATH if public_path is None else public_path
    secret_path, public_path = Path(secret_path), Path(public_path)
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)
    secret_path.write_bytes(ctx.serialize(save_secret_key=True))  # NUNCA partilhar
    public_path.write_bytes(ctx.serialize(save_secret_key=False))  # vai para o Analyzer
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


def encrypt(values, filename, ctx=None, poly_modulus_degree=None):
    if ctx is None:
        if not DEFAULT_SECRET_PATH.exists() or not DEFAULT_PUBLIC_PATH.exists():
            ctx = make_context()
            save_keys(ctx)
        else:
            ctx = load_secret()

    if poly_modulus_degree is None:
        poly_modulus_degree = _poly_modulus_degrees.get(
            id(ctx), DEFAULT_POLY_MODULUS_DEGREE
        )
    slots = poly_modulus_degree // 2
    vals = [value / SCALE_DIV for value in values]
    chunks = [vals[i:i + slots] for i in range(0, len(vals), slots)]
    write_blobs(filename, [ts.ckks_vector(ctx, chunk).serialize() for chunk in chunks])

    _save_n(_metadata_path(ctx), filename, len(values))


def decrypt(filename, ctx=None, n=None, analyzer_divides_by_n=True):
    if ctx is None:
        ctx = load_secret()
    if n is None:
        n = _read_n(_metadata_path(ctx), filename)

    mean_scaled, mean_sq_scaled, _ = [
        ts.ckks_vector_from(ctx, blob).decrypt()[0] for blob in read_blobs(filename)
    ]
    if not analyzer_divides_by_n:
        mean_scaled /= n
        mean_sq_scaled /= n

    mean = mean_scaled * SCALE_DIV
    variance = (mean_sq_scaled - mean_scaled * mean_scaled) * SCALE_DIV ** 2
    print(f"n = {n}\nmedia = {mean:.2f}\nvariancia = {variance:.2f}")
    return {"n": n, "mean": mean, "variance": variance}
