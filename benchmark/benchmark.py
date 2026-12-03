"""Benchmark comparável dos esquemas CKKS, BFV e BGV."""

import argparse
import importlib.util
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_DIR = Path(__file__).resolve().parent
DEFAULT_OUT = BENCHMARK_DIR / "new_results"
DEFAULT_SIZES = [100, 1000, 5000, 10000, 50000]
DEFAULT_REPETITIONS = 10
CHUNK = 8192

sys.path.insert(0, str(ROOT))

from common.dataset import load_column


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scheme", choices=("ckks", "bfv", "bgv"))
    parser.add_argument("repetitions", nargs="?", type=int, default=DEFAULT_REPETITIONS)
    parser.add_argument("--sizes", nargs="+", type=int, default=DEFAULT_SIZES)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    if args.repetitions < 1:
        parser.error("repetitions tem de ser pelo menos 1")
    if any(size < 1 for size in args.sizes):
        parser.error("todos os tamanhos têm de ser positivos")
    return args


def load_module(module_name, path):
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_scheme_modules(scheme):
    base = ROOT / scheme
    holder = load_module(f"{scheme}_benchmark_holder", base / "holder.py")
    analyzer = load_module(f"{scheme}_benchmark_analyzer", base / "analyzer.py")
    return holder, analyzer


def measured(function):
    start = time.perf_counter()
    result = function()
    return result, time.perf_counter() - start


def total_size(paths):
    return sum(path.stat().st_size for path in paths)


def values_for_size(all_values, size):
    if size <= len(all_values):
        return all_values[:size], "real"
    return [all_values[index % len(all_values)] for index in range(size)], "replicated"


def exact_modulus_limit(scheme, holder):
    if scheme == "bfv":
        return holder.T
    if scheme == "bgv":
        return (1 << holder.T_BITS) - 1
    return None


def one_run(scheme, values, true_sum_sq, holder, analyzer, work):
    """Executa Holder -> Analyzer -> Holder com fronteiras de tempo uniformes."""
    holder_dir, shared_dir = work / "holder", work / "shared"
    shutil.rmtree(work, ignore_errors=True)
    holder_dir.mkdir(parents=True)
    shared_dir.mkdir(parents=True)
    encrypted_path = shared_dir / "enc_data.bin"
    result_path = shared_dir / "enc_result.bin"

    context, keygen_s = measured(holder.make_context)
    if scheme == "bgv":
        modulus = holder.plain_modulus(context)
        if true_sum_sq >= modulus:
            del context
            raise OverflowError(
                f"soma dos quadrados {true_sum_sq} >= t {modulus}"
            )

    if scheme == "bgv":
        _, save_keys_s = measured(
            lambda: holder.save_keys(context, holder_dir, shared_dir)
        )
    else:
        _, save_keys_s = measured(
            lambda: holder.save_keys(
                context,
                holder_dir / "holder_secret.ctx",
                shared_dir / "public.ctx",
            )
        )

    _, encrypt_s = measured(lambda: holder.encrypt(values, encrypted_path, context))
    del context

    if scheme == "bgv":
        public_context, analyzer_load_s = measured(
            lambda: analyzer.load_public(shared_dir)
        )
    else:
        public_context, analyzer_load_s = measured(
            lambda: analyzer.load_public(shared_dir / "public.ctx")
        )
    _, analyzer_compute_s = measured(
        lambda: analyzer.analyze_with_context(
            encrypted_path, result_path, public_context
        )
    )
    del public_context
    analyze_s = analyzer_load_s + analyzer_compute_s

    if scheme == "bgv":
        secret_context, holder_load_secret_s = measured(
            lambda: holder.load_secret(holder_dir, shared_dir)
        )
    else:
        secret_context, holder_load_secret_s = measured(
            lambda: holder.load_secret(holder_dir / "holder_secret.ctx")
        )

    if scheme == "ckks":
        estimates, decrypt_s = measured(
            lambda: holder.decrypt(result_path, secret_context)
        )
    else:
        estimates, decrypt_s = measured(
            lambda: holder.decrypt(result_path, secret_context, len(values))
        )
    del secret_context

    public_files = [
        path for path in shared_dir.iterdir() if not path.name.startswith("enc_")
    ]
    return {
        "keygen_s": keygen_s,
        "save_keys_s": save_keys_s,
        "encrypt_s": encrypt_s,
        "analyzer_load_s": analyzer_load_s,
        "analyzer_compute_s": analyzer_compute_s,
        "analyze_s": analyze_s,
        "holder_load_secret_s": holder_load_secret_s,
        "decrypt_s": decrypt_s,
        "enc_data_bytes": encrypted_path.stat().st_size,
        "enc_result_bytes": result_path.stat().st_size,
        "public_material_bytes": total_size(public_files),
        "secret_key_bytes": total_size(holder_dir.iterdir()),
        "mean_est": estimates["mean"],
        "var_est": estimates["variance"],
        "sum_est": estimates.get("sum"),
        "sum_sq_est": estimates.get("sum_sq"),
    }


def summary_frame(dataframe):
    import pandas as pd

    metrics = [
        "keygen_s",
        "save_keys_s",
        "encrypt_s",
        "analyzer_load_s",
        "analyzer_compute_s",
        "analyze_s",
        "holder_load_secret_s",
        "decrypt_s",
        "enc_data_bytes",
        "enc_result_bytes",
        "public_material_bytes",
        "secret_key_bytes",
        "mean_abs_err",
        "var_abs_err",
        "var_rel_err",
    ]
    rows = []
    for (size, source), group in dataframe.groupby(["n_rows", "data_source"]):
        row = {
            "scheme": group["scheme"].iloc[0],
            "n_rows": size,
            "data_source": source,
            "n_chunks": int(group["n_chunks"].iloc[0]),
            "reps": len(group),
        }
        for metric in metrics:
            row[f"{metric}_mean"] = group[metric].mean()
            row[f"{metric}_std"] = (
                group[metric].std(ddof=1) if len(group) > 1 else 0.0
            )
            row[f"{metric}_median"] = group[metric].median()
        if group["scheme"].iloc[0] in ("bfv", "bgv"):
            row["exact_sum_ok"] = bool(group["exact_sum_ok"].all())
            row["exact_sumsq_ok"] = bool(group["exact_sumsq_ok"].all())
        rows.append(row)
    return pd.DataFrame(rows)


def main(argv=None):
    import pandas as pd

    args = parse_args(argv)
    holder, analyzer = load_scheme_modules(args.scheme)
    work = BENCHMARK_DIR / "work" / args.scheme
    output_dir = args.out.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    raw_rows = []
    skipped_rows = []
    all_values = [int(value) for value in load_column()]

    try:
        for size in args.sizes:
            values, data_source = values_for_size(all_values, size)
            true_sum = sum(values)
            true_sum_sq = sum(value * value for value in values)
            true_mean = true_sum / size
            true_var = true_sum_sq / size - true_mean ** 2
            modulus_limit = exact_modulus_limit(args.scheme, holder)
            if modulus_limit is not None and true_sum_sq >= modulus_limit:
                reason = (
                    f"soma dos quadrados {true_sum_sq} >= "
                    f"limite modular {modulus_limit}"
                )
                print(
                    f"SKIP {args.scheme} n={size}: {reason}",
                    flush=True,
                )
                skipped_rows.append(
                    {"scheme": args.scheme, "n_rows": size, "reason": reason}
                )
                continue

            for repetition in range(1, args.repetitions + 1):
                try:
                    result = one_run(
                        args.scheme,
                        values,
                        true_sum_sq,
                        holder,
                        analyzer,
                        work,
                    )
                except OverflowError as error:
                    print(f"SKIP {args.scheme} n={size}: {error}", flush=True)
                    skipped_rows.append(
                        {"scheme": args.scheme, "n_rows": size, "reason": str(error)}
                    )
                    break

                result.update(
                    scheme=args.scheme,
                    n_rows=size,
                    data_source=data_source,
                    n_chunks=(size + CHUNK - 1) // CHUNK,
                    rep=repetition,
                    true_sum=true_sum,
                    true_sum_sq=true_sum_sq,
                    true_mean=true_mean,
                    true_var=true_var,
                    mean_abs_err=abs(result["mean_est"] - true_mean),
                    var_abs_err=abs(result["var_est"] - true_var),
                    var_rel_err=abs(result["var_est"] - true_var) / true_var,
                    exact_sum_ok=(
                        result["sum_est"] == true_sum
                        if args.scheme in ("bfv", "bgv")
                        else None
                    ),
                    exact_sumsq_ok=(
                        result["sum_sq_est"] == true_sum_sq
                        if args.scheme in ("bfv", "bgv")
                        else None
                    ),
                )
                raw_rows.append(result)
                print(
                    f"{args.scheme} n={size} rep={repetition}/{args.repetitions} "
                    f"analyze={result['analyze_s']:.2f}s "
                    f"var_rel_err={result['var_rel_err']:.2e}",
                    flush=True,
                )
    finally:
        shutil.rmtree(work, ignore_errors=True)

    skipped_path = output_dir / f"skipped_{args.scheme}.csv"
    if skipped_rows:
        pd.DataFrame(skipped_rows, columns=["scheme", "n_rows", "reason"]).to_csv(
            skipped_path, index=False
        )
    else:
        skipped_path.unlink(missing_ok=True)

    if not raw_rows:
        raise RuntimeError("nenhum tamanho pôde ser executado")

    raw_path = output_dir / f"results_{args.scheme}_raw.csv"
    summary_path = output_dir / f"results_{args.scheme}_summary.csv"
    dataframe = pd.DataFrame(raw_rows)
    dataframe.to_csv(raw_path, index=False)
    summary_frame(dataframe).to_csv(summary_path, index=False)
    if skipped_rows:
        print(f"Escrevi {raw_path}, {summary_path} e {skipped_path}")
    else:
        print(f"Escrevi {raw_path} e {summary_path}")
    return raw_path, summary_path


if __name__ == "__main__":
    main()
