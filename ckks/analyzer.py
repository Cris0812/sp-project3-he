import tenseal as ts
from common.io_utils import write_blobs, read_blobs

def analyze(in_file, out_file, public_path="public.ctx"):
    pub = ts.context_from(open(public_path, "rb").read())   # SEM chave secreta
    vecs = [ts.ckks_vector_from(pub, b) for b in read_blobs(in_file)]
    n = sum(v.size() for v in vecs)
    tot = sq = None
    for v in vecs:
        s, q = v.sum(), (v * v).sum()           # adição e multiplicação cifradas
        tot = s if tot is None else tot + s
        sq = q if sq is None else sq + q
    mean = tot * (1.0 / n)                      # multiplicação por constante
    msq = sq * (1.0 / n)
    n_enc = ts.ckks_vector(pub, [float(n)])     # n é público; cifrado só por simplicidade
    write_blobs(out_file, [mean.serialize(), msq.serialize(), n_enc.serialize()])