import numpy as np
from Pyfhel import Pyfhel, PyCtxt
from common.io_utils import write_blobs, read_blobs

N = 2 ** 14
T_BITS = 40            # t ~ 40 bits: evita overflow na soma de quadrados
CHUNK = N // 2         # 8192 valores por ciphertext (rotações dentro de uma linha do batching)

def make_context():
    HE = Pyfhel()
    HE.contextGen(scheme="bgv", n=N, t_bits=T_BITS)
    HE.keyGen()
    HE.relinKeyGen()       # necessário após multiplicações
    HE.rotateKeyGen()      # necessário para somar os slots
    return HE

def save_keys(HE, holder_dir, shared_dir):
    """Chave secreta fica só no Holder; contexto + chave pública + relin + rotate vão para o Analyzer."""
    open(holder_dir / "secret.key", "wb").write(HE.to_bytes_secret_key())
    open(shared_dir / "context.ctx", "wb").write(HE.to_bytes_context())
    open(shared_dir / "public.key", "wb").write(HE.to_bytes_public_key())
    open(shared_dir / "relin.key", "wb").write(HE.to_bytes_relin_key())
    open(shared_dir / "rotate.key", "wb").write(HE.to_bytes_rotate_key())

def load_secret(holder_dir, shared_dir):
    HE = Pyfhel()
    HE.from_bytes_context(open(shared_dir / "context.ctx", "rb").read())
    HE.from_bytes_public_key(open(shared_dir / "public.key", "rb").read())
    HE.from_bytes_secret_key(open(holder_dir / "secret.key", "rb").read())
    return HE

def encrypt(values, filename, HE):
    arr = np.array(values, dtype=np.int64)
    chunks = [arr[i:i + CHUNK] for i in range(0, len(arr), CHUNK)]
    write_blobs(filename, [HE.encryptBGV(c).to_bytes() for c in chunks])

def decrypt(filename, HE, n):
    blobs = read_blobs(filename)
    s, q = [int(HE.decryptBGV(PyCtxt(pyfhel=HE, bytestring=b))[0]) for b in blobs]
    mean = s / n                        # divisão feita pelo Holder (BGV só tem inteiros)
    var = q / n - mean ** 2
    print(f"n = {n}\nsoma = {s}\nmedia = {mean:.2f}\nvariancia = {var:.2f}")
    return s, q