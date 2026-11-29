import tenseal as ts
from common.io_utils import write_blobs, read_blobs

N = 16384
T = 1099511922689      # primo 40 bits, T ≡ 1 (mod 2N)
CHUNK = N // 2

def make_context():
    ctx = ts.context(ts.SCHEME_TYPE.BFV, poly_modulus_degree=N, plain_modulus=T)
    ctx.generate_galois_keys()
    return ctx

def save_keys(ctx, secret_path="holder_secret.ctx", public_path="public.ctx"):
    open(secret_path, "wb").write(ctx.serialize(save_secret_key=True))
    open(public_path, "wb").write(ctx.serialize(save_secret_key=False))

def load_secret(p="holder_secret.ctx"):
    return ts.context_from(open(p, "rb").read())

def encrypt(values, filename, ctx):
    chunks = [values[i:i+CHUNK] for i in range(0, len(values), CHUNK)]
    write_blobs(filename, [ts.bfv_vector(ctx, c).serialize() for c in chunks])

def decrypt(filename, ctx, n):
    s, q = [ts.bfv_vector_from(ctx, b).decrypt()[0] for b in read_blobs(filename)]
    mean = s / n                     # divisão feita pelo Holder (BFV só tem inteiros)
    var = q / n - mean ** 2
    print(f"n = {n}\nsoma = {s}\nmedia = {mean:.2f}\nvariancia = {var:.2f}")