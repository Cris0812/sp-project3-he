from pathlib import Path

from Pyfhel import PyCtxt, Pyfhel

from common.io_utils import read_blobs, write_blobs

CHUNK = 8192
DEFAULT_SHARED_DIR = Path(__file__).resolve().parent / "shared"


def load_public(shared_dir=None):
    """O Analyzer carrega só material público: sem chave secreta."""
    shared_dir = DEFAULT_SHARED_DIR if shared_dir is None else shared_dir
    shared_dir = Path(shared_dir)
    context = Pyfhel()
    context.from_bytes_context((shared_dir / "context.ctx").read_bytes())
    context.from_bytes_public_key((shared_dir / "public.key").read_bytes())
    context.from_bytes_relin_key((shared_dir / "relin.key").read_bytes())
    context.from_bytes_rotate_key((shared_dir / "rotate.key").read_bytes())
    return context


def analyze_with_context(in_file, out_file, public_context):
    ciphertexts = [
        PyCtxt(pyfhel=public_context, bytestring=blob) for blob in read_blobs(in_file)
    ]
    total = sum_sq = None
    for ciphertext in ciphertexts:
        chunk_sum = public_context.cumul_add(
            ciphertext, in_new_ctxt=True, n_elements=CHUNK
        )
        chunk_sq = ciphertext * ciphertext
        ~chunk_sq
        chunk_sq = public_context.cumul_add(
            chunk_sq, in_new_ctxt=True, n_elements=CHUNK
        )
        total = chunk_sum if total is None else total + chunk_sum
        sum_sq = chunk_sq if sum_sq is None else sum_sq + chunk_sq
    write_blobs(out_file, [total.to_bytes(), sum_sq.to_bytes()])


def analyze(in_file, out_file, shared_dir=None):
    public_context = load_public(shared_dir)
    return analyze_with_context(in_file, out_file, public_context)
