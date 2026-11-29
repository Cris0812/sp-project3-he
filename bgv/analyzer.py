from Pyfhel import Pyfhel, PyCtxt
from common.io_utils import write_blobs, read_blobs

CHUNK = 8192   # tem de ser igual ao CHUNK do holder (potência de 2)

def load_public(shared_dir):
    """O Analyzer carrega SÓ material público: sem chave secreta."""
    HE = Pyfhel()
    HE.from_bytes_context(open(shared_dir / "context.ctx", "rb").read())
    HE.from_bytes_public_key(open(shared_dir / "public.key", "rb").read())
    HE.from_bytes_relin_key(open(shared_dir / "relin.key", "rb").read())
    HE.from_bytes_rotate_key(open(shared_dir / "rotate.key", "rb").read())
    return HE

def analyze(in_file, out_file, shared_dir):
    HE = load_public(shared_dir)
    cts = [PyCtxt(pyfhel=HE, bytestring=b) for b in read_blobs(in_file)]
    tot = sq = None
    for c in cts:
        s = HE.cumul_add(c, in_new_ctxt=True, n_elements=CHUNK)          # soma de todos os slots
        q = c * c                                      # multiplicação cifrada
        ~q                                             # relinearização
        q = HE.cumul_add(q, in_new_ctxt=True, n_elements=CHUNK)
        tot = s if tot is None else tot + s
        sq = q if sq is None else sq + q
    write_blobs(out_file, [tot.to_bytes(), sq.to_bytes()])