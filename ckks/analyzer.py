from pathlib import Path

import tenseal as ts

from common.io_utils import read_blobs, write_blobs

DEFAULT_PUBLIC_PATH = Path(__file__).resolve().parent / "shared" / "public.ctx"


def load_public(public_path=None):
    """Carrega apenas o contexto público, sem chave secreta."""
    public_path = DEFAULT_PUBLIC_PATH if public_path is None else public_path
    return ts.context_from(Path(public_path).read_bytes())


def analyze_with_context(in_file, out_file, public_context):
    vecs = [ts.ckks_vector_from(public_context, blob) for blob in read_blobs(in_file)]
    n = sum(vec.size() for vec in vecs)
    total = sum_sq = None
    for vec in vecs:
        chunk_sum, chunk_sq = vec.sum(), (vec * vec).sum()
        total = chunk_sum if total is None else total + chunk_sum
        sum_sq = chunk_sq if sum_sq is None else sum_sq + chunk_sq

    mean = total * (1.0 / n)
    mean_sq = sum_sq * (1.0 / n)
    n_encrypted = ts.ckks_vector(public_context, [float(n)])
    write_blobs(
        out_file,
        [mean.serialize(), mean_sq.serialize(), n_encrypted.serialize()],
    )


def analyze(in_file, out_file, public_path=None):
    public_context = load_public(public_path)
    return analyze_with_context(in_file, out_file, public_context)
