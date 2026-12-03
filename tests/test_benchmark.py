import importlib.util

import pytest

pd = pytest.importorskip("pandas")


def load_benchmark_module():
    spec = importlib.util.spec_from_file_location(
        "project_benchmark", "benchmark/benchmark.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_benchmark_writes_new_columns_only_to_requested_folder(tmp_path, monkeypatch):
    benchmark = load_benchmark_module()
    output_dir = tmp_path / "results"
    monkeypatch.setattr(benchmark, "load_column", lambda: [10, 20])
    monkeypatch.setattr(benchmark, "load_scheme_modules", lambda scheme: (object(), object()))
    monkeypatch.setattr(
        benchmark,
        "one_run",
        lambda *args: {
            "keygen_s": 1.0,
            "save_keys_s": 2.0,
            "encrypt_s": 3.0,
            "analyzer_load_s": 4.0,
            "analyzer_compute_s": 5.0,
            "analyze_s": 9.0,
            "holder_load_secret_s": 6.0,
            "decrypt_s": 7.0,
            "enc_data_bytes": 8,
            "enc_result_bytes": 9,
            "public_material_bytes": 10,
            "secret_key_bytes": 11,
            "mean_est": 15.0,
            "var_est": 25.0,
            "sum_est": None,
            "sum_sq_est": None,
        },
    )

    raw_path, summary_path = benchmark.main(
        ["ckks", "1", "--sizes", "2", "3", "--out", str(output_dir)]
    )

    raw = pd.read_csv(raw_path)
    summary = pd.read_csv(summary_path)
    expected = {
        "data_source",
        "n_chunks",
        "keygen_s",
        "save_keys_s",
        "encrypt_s",
        "analyzer_load_s",
        "analyzer_compute_s",
        "analyze_s",
        "holder_load_secret_s",
        "decrypt_s",
        "true_sum",
        "true_sum_sq",
        "exact_sum_ok",
        "exact_sumsq_ok",
    }
    assert expected <= set(raw.columns)
    assert {"real", "replicated"} == set(raw["data_source"])
    assert "save_keys_s_mean" in summary.columns
    assert "analyzer_compute_s_median" in summary.columns
    assert raw_path.parent == output_dir
    assert summary_path.parent == output_dir
    assert not (output_dir / "skipped_ckks.csv").exists()


def test_benchmark_records_skipped_sizes(tmp_path, monkeypatch):
    benchmark = load_benchmark_module()
    output_dir = tmp_path / "results"
    fake_holder = type("FakeHolder", (), {"T": 14})()
    monkeypatch.setattr(benchmark, "load_column", lambda: [2, 3])
    monkeypatch.setattr(
        benchmark,
        "load_scheme_modules",
        lambda scheme: (fake_holder, object()),
    )

    def fake_run(scheme, values, true_sum_sq, holder, analyzer, work):
        total = sum(values)
        sum_sq = sum(value * value for value in values)
        mean = total / len(values)
        variance = sum_sq / len(values) - mean ** 2
        return {
            "keygen_s": 1.0,
            "save_keys_s": 2.0,
            "encrypt_s": 3.0,
            "analyzer_load_s": 4.0,
            "analyzer_compute_s": 5.0,
            "analyze_s": 9.0,
            "holder_load_secret_s": 6.0,
            "decrypt_s": 7.0,
            "enc_data_bytes": 8,
            "enc_result_bytes": 9,
            "public_material_bytes": 10,
            "secret_key_bytes": 11,
            "mean_est": mean,
            "var_est": variance,
            "sum_est": total,
            "sum_sq_est": sum_sq,
        }

    monkeypatch.setattr(benchmark, "one_run", fake_run)
    benchmark.main(
        ["bfv", "1", "--sizes", "2", "3", "--out", str(output_dir)]
    )

    skipped = pd.read_csv(output_dir / "skipped_bfv.csv")
    assert list(skipped.columns) == ["scheme", "n_rows", "reason"]
    assert skipped.loc[0, "scheme"] == "bfv"
    assert skipped.loc[0, "n_rows"] == 3
    assert "limite modular 14" in skipped.loc[0, "reason"]
