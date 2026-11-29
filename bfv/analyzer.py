import tenseal as ts
from common.io_utils import write_blobs, read_blobs

def analyze(in_file, out_file, public_path="public.ctx"):
    pub = ts.context_from(open(public_path, "rb").read())
    vecs = [ts.bfv_vector_from(pub, b) for b in read_blobs(in_file)]
    tot = sq = None
    for v in vecs:
        s, q = v.sum(), (v * v).sum()
        tot = s if tot is None else tot + s
        sq = q if sq is None else sq + q
    write_blobs(out_file, [tot.serialize(), sq.serialize()])