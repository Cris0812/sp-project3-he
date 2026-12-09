"""Gera os gráficos comparativos dos benchmarks (BFV, BGV, CKKS) e da precisão CKKS."""

from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "plots"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def find_csv(filename: str) -> Path | None:
    """Procura um CSV a partir de BASE_DIR, priorizando pastas de resultados."""
    matches = sorted(
        BASE_DIR.rglob(filename),
        key=lambda p: (0 if "new_results" in p.parts else 1, len(p.parts)),
    )
    return matches[0] if matches else None


plt.rcParams["font.sans-serif"] = "DejaVu Sans"
plt.rcParams["axes.edgecolor"] = "#CBD5E1"
plt.rcParams["axes.linewidth"] = 0.8

bfv_path = find_csv("results_bfv_summary.csv")
bgv_path = find_csv("results_bgv_summary.csv")
ckks_path = find_csv("results_ckks_summary.csv")
prec_path = find_csv("precision_experiment.csv")

missing = [
    name
    for name, path in [
        ("results_bfv_summary.csv", bfv_path),
        ("results_bgv_summary.csv", bgv_path),
        ("results_ckks_summary.csv", ckks_path),
    ]
    if path is None
]
if missing:
    raise FileNotFoundError(
        f"Não encontrei {', '.join(missing)} a partir de {BASE_DIR}."
    )

bfv = pd.read_csv(bfv_path)
bgv = pd.read_csv(bgv_path)
ckks = pd.read_csv(ckks_path)

df = pd.concat([bfv, bgv, ckks], ignore_index=True)
df["scheme_label"] = df["scheme"].str.upper()

colors = {"BFV": "#1B4F72", "BGV": "#1E8449", "CKKS": "#D35400"}
markers = {"BFV": "o", "BGV": "s", "CKKS": "^"}
sizes_order = [100, 1000, 5000, 10000, 50000]
x_pos = np.arange(len(sizes_order))
x_labels = [f"{s:,}".replace(",", " ") for s in sizes_order]


def plot_tempos():
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6), dpi=200)
    fig.patch.set_facecolor("white")

    time_metrics = [
        ("analyze_s_mean", "analyze_s_std", "Tempo de Análise (s)", "Análise no Analyzer"),
        ("encrypt_s_mean", "encrypt_s_std", "Tempo de Cifra (s)", "Cifra no Holder"),
        ("decrypt_s_mean", "decrypt_s_std", "Tempo de Decifra (s)", "Decifra no Holder"),
    ]

    for ax, (col_mean, col_std, ylabel, title) in zip(axes, time_metrics):
        for sc in ["BFV", "BGV", "CKKS"]:
            sub = df[df["scheme_label"] == sc].set_index("n_rows").loc[sizes_order]
            y = sub[col_mean].values
            yerr = sub[col_std].values
            ax.errorbar(
                x_pos,
                y,
                yerr=yerr,
                label=sc,
                color=colors[sc],
                marker=markers[sc],
                linewidth=2.0,
                markersize=6,
                capsize=3,
                elinewidth=1.0,
            )
        ax.set_title(title, fontsize=11, fontweight="bold", color="#0F172A", pad=10)
        ax.set_xlabel("Número de linhas (n_rows)", fontsize=9.5, color="#334155")
        ax.set_ylabel(ylabel, fontsize=9.5, color="#334155")
        ax.set_xticks(x_pos)
        ax.set_xticklabels(x_labels, rotation=20, ha="right", fontsize=8.5)
        ax.grid(True, linestyle="--", alpha=0.4, color="#94A3B8")
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0].legend(
        frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=9, loc="upper left"
    )
    plt.suptitle(
        "Comparação de Tempos Médios por Esquema e Dimensão do Dataset (10 repetições)",
        fontsize=12.5,
        fontweight="bold",
        color="#0F172A",
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(OUT_DIR / "fig1_tempos_he.png", bbox_inches="tight")
    plt.close()


def plot_tamanhos():
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.5), dpi=200)
    fig.patch.set_facecolor("white")

    ax = axes[0]
    for sc in ["BFV", "BGV", "CKKS"]:
        sub = df[df["scheme_label"] == sc].set_index("n_rows").loc[sizes_order]
        y_mb = sub["enc_data_bytes_mean"].values / (1024 * 1024)
        ax.plot(
            x_pos,
            y_mb,
            label=sc,
            color=colors[sc],
            marker=markers[sc],
            linewidth=2.0,
            markersize=6,
        )
    ax.set_title(
        "Tamanho dos Dados Cifrados (enc_data)",
        fontsize=11,
        fontweight="bold",
        color="#0F172A",
        pad=10,
    )
    ax.set_xlabel("Número de linhas (n_rows)", fontsize=9.5, color="#334155")
    ax.set_ylabel("Tamanho médio (MiB)", fontsize=9.5, color="#334155")
    ax.set_xticks(x_pos)
    ax.set_xticklabels(x_labels, rotation=20, ha="right", fontsize=8.5)
    ax.grid(True, linestyle="--", alpha=0.4, color="#94A3B8")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True, facecolor="#F8FAFC", edgecolor="#CBD5E1", fontsize=9)

    ax2 = axes[1]
    schemes_list = ["BFV", "BGV", "CKKS"]
    pub_mb = [
        df[df["scheme_label"] == sc]["public_material_bytes_mean"].mean() / (1024 * 1024)
        for sc in schemes_list
    ]
    bars = ax2.bar(
        schemes_list,
        pub_mb,
        color=[colors[s] for s in schemes_list],
        width=0.5,
        edgecolor="none",
    )
    for bar, val in zip(bars, pub_mb):
        ax2.text(
            bar.get_x() + bar.get_width() / 2,
            val + 6,
            f"{val:.1f} MiB",
            ha="center",
            va="bottom",
            fontsize=9,
            fontweight="bold",
            color="#1E293B",
        )
    ax2.set_ylim(0, max(pub_mb) * 1.18)
    ax2.set_title(
        "Material Público Partilhado (Média)",
        fontsize=11,
        fontweight="bold",
        color="#0F172A",
        pad=10,
    )
    ax2.set_ylabel("Tamanho médio (MiB)", fontsize=9.5, color="#334155")
    ax2.grid(True, axis="y", linestyle="--", alpha=0.4, color="#94A3B8")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    plt.suptitle(
        "Comparação de Ocupação em Memória / Disco (BFV vs. BGV vs. CKKS)",
        fontsize=12.5,
        fontweight="bold",
        color="#0F172A",
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(OUT_DIR / "fig2_tamanhos_he.png", bbox_inches="tight")
    plt.close()


def plot_precisao_ckks(csv_path: Path | None):
    if csv_path is None:
        print("Aviso: precision_experiment.csv não encontrado; a saltar fig3_precisao_ckks.png.")
        return

    prec = pd.read_csv(csv_path)
    prec_ok = prec[prec["status"] == "ok"].copy()
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.4), dpi=200)
    fig.patch.set_facecolor("white")

    cfg_labels = prec_ok["configuration"].tolist()
    x_cfg = np.arange(len(cfg_labels))

    ax_m = axes[0]
    ax_m.bar(x_cfg, prec_ok["mean_abs_err_mean"].astype(float), color="#2563EB", width=0.52)
    ax_m.set_yscale("log")
    ax_m.set_title(
        "Erro Absoluto Médio da Média (CKKS, escala log)",
        fontsize=10.5,
        fontweight="bold",
        color="#0F172A",
        pad=10,
    )
    ax_m.set_ylabel("mean_abs_err (escala log)", fontsize=9.5, color="#334155")
    ax_m.set_xticks(x_cfg)
    ax_m.set_xticklabels(cfg_labels, rotation=22, ha="right", fontsize=8.5)
    ax_m.grid(True, axis="y", linestyle="--", alpha=0.4, color="#94A3B8")
    ax_m.spines["top"].set_visible(False)
    ax_m.spines["right"].set_visible(False)

    ax_v = axes[1]
    ax_v.bar(x_cfg, prec_ok["var_rel_err_mean"].astype(float), color="#0D9488", width=0.52)
    ax_v.set_yscale("log")
    ax_v.set_title(
        "Erro Relativo Médio da Variância (CKKS, escala log)",
        fontsize=10.5,
        fontweight="bold",
        color="#0F172A",
        pad=10,
    )
    ax_v.set_ylabel("var_rel_err (escala log)", fontsize=9.5, color="#334155")
    ax_v.set_xticks(x_cfg)
    ax_v.set_xticklabels(cfg_labels, rotation=22, ha="right", fontsize=8.5)
    ax_v.grid(True, axis="y", linestyle="--", alpha=0.4, color="#94A3B8")
    ax_v.spines["top"].set_visible(False)
    ax_v.spines["right"].set_visible(False)

    plt.suptitle(
        "Experiência de Precisão CKKS (n = 5 000 linhas, configurações válidas)",
        fontsize=12,
        fontweight="bold",
        color="#0F172A",
        y=1.02,
    )
    plt.tight_layout()
    plt.savefig(OUT_DIR / "fig3_precisao_ckks.png", bbox_inches="tight")
    plt.close()


if __name__ == "__main__":
    plot_tempos()
    plot_tamanhos()
    plot_precisao_ckks(prec_path)
    print(f"Summaries lidos de: {bfv_path.parent}")
    print(f"Gráficos guardados em: {OUT_DIR}")