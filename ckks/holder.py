import tenseal as ts
from common.io_utils import write_blobs, read_blobs

SLOTS = 8192
SCALE_DIV = 1000.0

def make_context():
    ctx = ts.context(ts.SCHEME_TYPE.CKKS, poly_modulus_degree=16384,
                     coeff_mod_bit_sizes=[60, 40, 40, 60])
    ctx.global_scale = 2 ** 40
    ctx.generate_galois_keys()          # necessário para sum()
    return ctx

def save_keys(ctx, secret_path="holder_secret.ctx", public_path="public.ctx"):
    open(secret_path, "wb").write(ctx.serialize(save_secret_key=True))    # NUNCA partilhar
    open(public_path, "wb").write(ctx.serialize(save_secret_key=False))   # vai para o Analyzer

def load_secret(secret_path="holder_secret.ctx"):
    return ts.context_from(open(secret_path, "rb").read())

def encrypt(values, filename, ctx):
    vals = [v / SCALE_DIV for v in values]
    chunks = [vals[i:i + SLOTS] for i in range(0, len(vals), SLOTS)]
    write_blobs(filename, [ts.ckks_vector(ctx, c).serialize() for c in chunks])
    return len(values)

def decrypt(filename, ctx):
    a, b, n = [ts.ckks_vector_from(ctx, x).decrypt()[0] for x in read_blobs(filename)]
    n = round(n)
    mean = a * SCALE_DIV
    variance = (b - a * a) * SCALE_DIV ** 2    # E[x^2] - mean^2 feito pelo Holder, em claro
    print(f"n = {n}\nmedia = {mean:.2f}\nvariancia = {variance:.2f}")
    return n, mean, variance