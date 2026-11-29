# gravar/ler lista de blobs

import struct

def write_blobs(path, blobs):
    with open(path, "wb") as f:
        f.write(struct.pack("<I", len(blobs)))
        for b in blobs:
            f.write(struct.pack("<Q", len(b)))
            f.write(b)

def read_blobs(path):
    with open(path, "rb") as f:
        n = struct.unpack("<I", f.read(4))[0]
        out = []
        for _ in range(n):
            size = struct.unpack("<Q", f.read(8))[0]
            out.append(f.read(size))
    return out