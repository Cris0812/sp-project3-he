"""
Benchmark de um esquema FHE (Holder/Analyzer).
Uso (a partir da pasta benchmark):  python benchmark.py ckks | bfv | bgv   [repeticoes]
Gera results_<esquema>_raw.csv (todas as repeticoes) e results_<esquema>_summary.csv (media/desvio/mediana).
"""
import sys, io, re, time, csv, shutil, statistics as st
from pathlib import Path
from contextlib import redirect_stdout

ROOT = Path(__file__).resolve().parent.parent
SCHEME = sys.argv[1].lower()
REPS = int(sys.argv[2]) if len(sys.argv) > 2 else 10
SIZES = [100, 1000, 5000]

sys.path.insert(0, str(ROOT))              # common/
sys.path.insert(0, str(ROOT / SCHEME))     # holder.py / analyzer.py do esquema
from common.dataset import load_column
import holder, analyzer

WORK = Path(__file__).resolve().parent / "work" / SCHEME      # pasta temporaria (ignorada pelo git)
H, S = WORK / "holder", WORK / "shared"

def tempo(f):
    t = time.perf_counter(); r = f(); return r, time.perf_counter() - t

def size(paths):
    return sum(p.stat().st_size for p in paths)

def one_run(vals):
    """Uma execucao completa Holder -> Analyzer -> Holder. Devolve tempos, tamanhos e estimativas."""
    shutil.rmtree(WORK, ignore_errors=True); H.mkdir(parents=True); S.mkdir(parents=True)
    enc, res = S / "enc_data.bin", S / "enc_result.bin"
    n = len(vals)

    if SCHEME == "bgv":
        ctx, t_key = tempo(lambda: holder.make_context())
        holder.save_keys(ctx, H, S)
        _, t_enc = tempo(lambda: holder.encrypt(vals, enc, ctx))
        _, t_an = tempo(lambda: analyzer.analyze(enc, res, S))
        sec = holder.load_secret(H, S)
        dec = lambda: holder.decrypt(res, sec, n)
    else:
        def keygen():
            c = holder.make_context()
            holder.save_keys(c, H / "holder_secret.ctx", S / "public.ctx")
            return c
        ctx, t_key = tempo(keygen)
        _, t_enc = tempo(lambda: holder.encrypt(vals, enc, ctx))
        _, t_an = tempo(lambda: analyzer.analyze(enc, res, S / "public.ctx"))
        sec = holder.load_secret(H / "holder_secret.ctx")
        dec = (lambda: holder.decrypt(res, sec)) if SCHEME == "ckks" else (lambda: holder.decrypt(res, sec, n))

    buf = io.StringIO()
    with redirect_stdout(buf):                      # decrypt imprime; lemos a saida
        _, t_dec = tempo(dec)
    out = buf.getvalue()
    mean = float(re.search(r"media = ([-\d.]+)", out).group(1))
    var = float(re.search(r"variancia = ([-\d.]+)", out).group(1))

    pub_files = [p for p in S.iterdir() if not p.name.startswith("enc_")]
    return dict(keygen_s=t_key, encrypt_s=t_enc, analyze_s=t_an, decrypt_s=t_dec,
                enc_data_bytes=size([enc]), enc_result_bytes=size([res]),
                public_material_bytes=size(pub_files), secret_key_bytes=size(list(H.iterdir())),
                mean_est=mean, var_est=var)

def main():
    import pandas as pd
    allv = load_column()
    raw = []
    for n in SIZES:
        vals = allv[:n]
        s = pd.Series(vals)
        true_mean, true_var = s.mean(), s.var(ddof=0)
        for rep in range(1, REPS + 1):
            r = one_run(vals)
            r.update(scheme=SCHEME, n_rows=n, rep=rep, true_mean=true_mean, true_var=true_var,
                     mean_abs_err=abs(r["mean_est"] - true_mean),
                     var_abs_err=abs(r["var_est"] - true_var),
                     var_rel_err=abs(r["var_est"] - true_var) / true_var)
            raw.append(r)
            print(f"{SCHEME} n={n} rep={rep}/{REPS}  analyze={r['analyze_s']:.2f}s  var_rel_err={r['var_rel_err']:.2e}", flush=True)
    shutil.rmtree(WORK, ignore_errors=True)

    df = pd.DataFrame(raw)
    df.to_csv(f"results_{SCHEME}_raw.csv", index=False)
    metrics = ["keygen_s", "encrypt_s", "analyze_s", "decrypt_s", "enc_data_bytes", "enc_result_bytes",
               "public_material_bytes", "secret_key_bytes", "var_abs_err", "var_rel_err"]
    rows = []
    for n, g in df.groupby("n_rows"):
        row = {"scheme": SCHEME, "n_rows": n, "reps": len(g)}
        for m in metrics:
            row[m + "_mean"] = g[m].mean(); row[m + "_std"] = g[m].std(ddof=1) if len(g) > 1 else 0.0
            row[m + "_median"] = g[m].median()
        rows.append(row)
    pd.DataFrame(rows).to_csv(f"results_{SCHEME}_summary.csv", index=False)
    print("Escrevi results_%s_raw.csv e results_%s_summary.csv" % (SCHEME, SCHEME))

if __name__ == "__main__":
    main()