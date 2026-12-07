"""Compara a precisão CKKS para diferentes cadeias de módulos e escalas."""

import csv
import io
import statistics
import sys
import tempfile
import time
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCHMARK_DIR = Path(__file__).resolve().parent
OUTPUT_PATH = BENCHMARK_DIR / "precision_experiment.csv"
N_ROWS = 5000
REPETITIONS = 3

sys.path.insert(0, str(ROOT))

from ckks import analyzer, holder
from common.dataset import load_column


CONFIGURATIONS = (
    {
        "configuration": "current_40bit",
        "poly_modulus_degree": 16384,
        "coeff_mod_bit_sizes": (60, 40, 40, 60),
        "scale_bits": 40,
        "analyzer_divides_by_n": True,
    },
    {
        "configuration": "50bit",
        "poly_modulus_degree": 16384,
        "coeff_mod_bit_sizes": (60, 50, 50, 60),
        "scale_bits": 50,
        "analyzer_divides_by_n": True,
    },
    {
        "configuration": "60bit_if_supported",
        "poly_modulus_degree": 16384,
        "coeff_mod_bit_sizes": (60, 60, 60, 60),
        "scale_bits": 60,
        "analyzer_divides_by_n": True,
    },
    {
        "configuration": "current_40bit_N8192",
        "poly_modulus_degree": 8192,
        "coeff_mod_bit_sizes": (60, 40, 40, 60),
        "scale_bits": 40,
        "analyzer_divides_by_n": True,
    },
    {
        "configuration": "current_40bit_holder_divides",
        "poly_modulus_degree": 16384,
        "coeff_mod_bit_sizes": (60, 40, 40, 60),
        "scale_bits": 40,
        "analyzer_divides_by_n": False,
    },
)

ERROR_METRICS = (
    "mean_abs_err",
    "mean_rel_err",
    "var_abs_err",
    "var_rel_err",
)
OTHER_METRICS = (
    "analyzer_compute_s",
    "enc_data_bytes",
    "enc_result_bytes",
    "public_material_bytes",
)


def measured(function):
    start = time.perf_counter()
    result = function()
    return result, time.perf_counter() - start


def one_run(values, configuration, work_dir):
    holder_dir = work_dir / "holder"
    shared_dir = work_dir / "shared"
    holder_dir.mkdir()
    shared_dir.mkdir()
    secret_path = holder_dir / "holder_secret.ctx"
    public_path = shared_dir / "public.ctx"
    encrypted_path = shared_dir / "enc_data.bin"
    result_path = shared_dir / "enc_result.bin"

    context = holder.make_context(
        poly_modulus_degree=configuration["poly_modulus_degree"],
        coeff_mod_bit_sizes=configuration["coeff_mod_bit_sizes"],
        scale=2 ** configuration["scale_bits"],
    )
    holder.save_keys(context, secret_path, public_path)
    holder.encrypt(
        values,
        encrypted_path,
        context,
        poly_modulus_degree=configuration["poly_modulus_degree"],
    )
    del context

    public_context = analyzer.load_public(public_path)
    _, analyzer_compute_s = measured(
        lambda: analyzer.analyze_with_context(
            encrypted_path,
            result_path,
            public_context,
            divide_by_n=configuration["analyzer_divides_by_n"],
        )
    )
    del public_context

    secret_context = holder.load_secret(secret_path)
    with redirect_stdout(io.StringIO()):
        estimates = holder.decrypt(
            result_path,
            secret_context,
            n=len(values),
            analyzer_divides_by_n=configuration["analyzer_divides_by_n"],
        )
    del secret_context

    return {
        "mean_est": estimates["mean"],
        "var_est": estimates["variance"],
        "analyzer_compute_s": analyzer_compute_s,
        "enc_data_bytes": encrypted_path.stat().st_size,
        "enc_result_bytes": result_path.stat().st_size,
        "public_material_bytes": public_path.stat().st_size,
    }


def sample_std(values):
    return statistics.stdev(values) if len(values) > 1 else 0.0


def summarize(configuration, runs, true_mean, true_var, error=None):
    row = {
        "configuration": configuration["configuration"],
        "status": "ok" if error is None else "error",
        "error": "" if error is None else f"{type(error).__name__}: {error}",
        "n_rows": N_ROWS,
        "repetitions_requested": REPETITIONS,
        "repetitions_completed": len(runs),
        "poly_modulus_degree": configuration["poly_modulus_degree"],
        "coeff_mod_bit_sizes": ",".join(
            str(size) for size in configuration["coeff_mod_bit_sizes"]
        ),
        "scale_bits": configuration["scale_bits"],
        "analyzer_divides_by_n": configuration["analyzer_divides_by_n"],
        "true_mean": true_mean,
        "true_var": true_var,
    }
    for metric in ERROR_METRICS + OTHER_METRICS:
        values = [run[metric] for run in runs]
        row[f"{metric}_mean"] = statistics.mean(values) if values else ""
        row[f"{metric}_std"] = sample_std(values) if values else ""
    return row


def print_summary(rows):
    headers = (
        "configuration",
        "status",
        "mean_abs_err_mean",
        "mean_rel_err_mean",
        "var_abs_err_mean",
        "var_rel_err_mean",
        "analyzer_compute_s_mean",
        "enc_data_bytes_mean",
        "public_material_bytes_mean",
    )
    display = []
    for row in rows:
        formatted = []
        for header in headers:
            value = row[header]
            if isinstance(value, float):
                value = f"{value:.6g}"
            formatted.append(str(value))
        display.append(formatted)
    widths = [
        max(len(header), *(len(row[index]) for row in display))
        for index, header in enumerate(headers)
    ]
    print("  ".join(header.ljust(widths[i]) for i, header in enumerate(headers)))
    print("  ".join("-" * width for width in widths))
    for row in display:
        print("  ".join(value.ljust(widths[i]) for i, value in enumerate(row)))


def main():
    values = [float(value) for value in load_column()[:N_ROWS]]
    if len(values) != N_ROWS:
        raise ValueError(f"o dataset tem apenas {len(values)} linhas; esperava {N_ROWS}")
    true_mean = sum(values) / len(values)
    true_var = sum(value * value for value in values) / len(values) - true_mean ** 2
    rows = []

    for configuration in CONFIGURATIONS:
        runs = []
        failure = None
        for repetition in range(1, REPETITIONS + 1):
            print(
                f"{configuration['configuration']}: repetição "
                f"{repetition}/{REPETITIONS}",
                flush=True,
            )
            try:
                with tempfile.TemporaryDirectory(
                    prefix="ckks_precision_"
                ) as temporary_dir:
                    result = one_run(values, configuration, Path(temporary_dir))
            except Exception as error:  # regista configurações rejeitadas pelo SEAL
                failure = error
                print(f"  ERROR: {type(error).__name__}: {error}", flush=True)
                break

            result.update(
                mean_abs_err=abs(result["mean_est"] - true_mean),
                mean_rel_err=abs(result["mean_est"] - true_mean) / abs(true_mean),
                var_abs_err=abs(result["var_est"] - true_var),
                var_rel_err=abs(result["var_est"] - true_var) / abs(true_var),
            )
            runs.append(result)
        rows.append(summarize(configuration, runs, true_mean, true_var, failure))

    fieldnames = list(rows[0])
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print()
    print_summary(rows)
    print(f"\nResultado escrito em {OUTPUT_PATH}")
    return OUTPUT_PATH


if __name__ == "__main__":
    main()
