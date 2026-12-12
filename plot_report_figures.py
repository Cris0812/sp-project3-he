"""Gera em plots/ os gráficos do relatório a partir da campanha final."""
from pathlib import Path

import pandas as pd, numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path(__file__).resolve().parent
BENCHMARK = BASE / "benchmark"
OUT = BASE / "plots"
OUT.mkdir(exist_ok=True)
S = {
    scheme: pd.read_csv(
        BENCHMARK / "results" / f"results_{scheme}" / f"results_{scheme}_summary.csv"
    ).set_index("n_rows")
    for scheme in ("ckks", "bfv", "bgv")
}
P = pd.read_csv(BENCHMARK / "precision_experiment.csv")
COL={"CKKS":"#D35400","BFV":"#1B4F72","BGV":"#1E8449"}
GREY="#9AA5B1"
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"axes.edgecolor":"#B8C2CC","axes.linewidth":0.8,
  "axes.spines.top":False,"axes.spines.right":False,"axes.titleweight":"bold","axes.titlesize":10,"figure.dpi":200})
def grid(ax,axis="y"): ax.grid(axis=axis,color="#DDE3EA",lw=0.7,zorder=0); ax.set_axisbelow(True)
sch=["CKKS","BGV","BFV"]

# ---- Fig A: CKKS parameter experiment (precision) ----
cfg=[("current_40bit","[60,40,40,60]\nΔ=2⁴⁰"),("50bit","[60,50,50,60]\nΔ=2⁵⁰\n(adopted)"),
     ("current_40bit_N8192","[60,40,40,60]\nΔ=2⁴⁰, N=8192"),("current_40bit_holder_divides","[60,40,40,60]\nHolder divides by n")]
P=P.set_index("configuration")
fig,axs=plt.subplots(1,2,figsize=(8.6,3.5))
for ax,(col,title) in zip(axs,[("mean_rel_err_mean","Relative error of the mean"),("var_rel_err_mean","Relative error of the variance")]):
    vals=[P.loc[c,col] for c,_ in cfg]
    colors=[GREY,COL["CKKS"],GREY,GREY]
    bars=ax.bar(range(4),vals,color=colors,zorder=3,width=0.62)
    ax.set_yscale("log"); ax.set_ylim(1e-10,1e-4); grid(ax)
    ax.set_xticks(range(4)); ax.set_xticklabels([l for _,l in cfg],fontsize=6.6)
    ax.set_title(title); ax.set_ylabel("relative error (log scale)")
    for b,v in zip(bars,vals): ax.text(b.get_x()+b.get_width()/2,v*1.6,f"{v:.1e}".replace("e-0","e-"),ha="center",fontsize=7.5)
plt.tight_layout(); plt.savefig(OUT / "fig_ckks_precision.png",bbox_inches="tight"); plt.close()

# ---- Fig B: stage breakdown at 5,000 values ----
stages=[("encrypt_s","Encryption (Holder)","#7FB3D5"),("analyzer_load_s","Load public context (Analyzer)","#F5B041"),
        ("analyzer_compute_s","Computation (Analyzer)","#D35400"),("holder_load_secret_s","Load secret context (Holder)","#82C09A"),
        ("decrypt_s","Decryption (Holder)","#5D6D7E")]
fig,axs=plt.subplots(1,2,figsize=(9.2,3.1),gridspec_kw={"width_ratios":[1.65,1]})
ax=axs[0]; y=np.arange(3)[::-1]
left=np.zeros(3)
for key,lab,c in stages:
    v=np.array([S[s.lower()].loc[5000,key+"_mean"] for s in sch])
    ax.barh(y,v,left=left,color=c,label=lab,zorder=3,height=0.58)
    left+=v
for yi,t in zip(y,left): ax.text(t+0.2,yi,f"{t:.2f} s",va="center",fontsize=8.5,fontweight="bold")
ax.set_yticks(y); ax.set_yticklabels(sch); ax.set_xlabel("time per run (s), mean of 10 runs"); grid(ax,"x")
ax.set_xlim(0,max(left)*1.18); ax.set_title("Pipeline per analysis, 5,000 values")
hh,ll=ax.get_legend_handles_labels()
ax=axs[1]
w=0.36; xs=np.arange(3)
kg=np.array([S[s.lower()].loc[5000,"keygen_s_median"] for s in sch]); sk=np.array([S[s.lower()].loc[5000,"save_keys_s_median"] for s in sch])
ax.bar(xs,kg,width=0.55,color="#8E6BB0",label="Key generation",zorder=3)
ax.bar(xs,sk,width=0.55,bottom=kg,color="#C9B3DE",label="Saving keys",zorder=3)
for x,t in zip(xs,kg+sk): ax.text(x,t+0.15,f"{t:.1f} s",ha="center",fontsize=8.5,fontweight="bold")
ax.set_xticks(xs); ax.set_xticklabels(sch); ax.set_ylabel("time (s), median per stage"); grid(ax); ax.set_ylim(0,max(kg+sk)*1.22)
ax.set_title("One-off key setup"); ax.legend(fontsize=7,frameon=False,loc="upper left")
fig.legend(hh,ll,loc="lower left",ncol=5,fontsize=7,frameon=False,bbox_to_anchor=(0.01,-0.02),columnspacing=1.2,handlelength=1.2)
plt.tight_layout(rect=(0,0.07,1,1)); plt.savefig(OUT / "fig_stage_breakdown.png",bbox_inches="tight"); plt.close()

# ---- Fig C: analysis time vs dataset size (stacked load + compute) ----
sizes=[100,1000,5000,10000,50000]; lab=["100","1,000","5,000","10,000","50,000"]
fig,axs=plt.subplots(1,3,figsize=(9.6,3.3),sharey=True)
ymax=0
for ax,s in zip(axs,sch):
    d=S[s.lower()].loc[sizes]
    ld=d["analyzer_load_s_mean"].values; cp=d["analyzer_compute_s_mean"].values; sd=d["analyze_s_std"].values
    ax.bar(range(5),ld,color=GREY,label="Load public context",zorder=3,width=0.66)
    ax.bar(range(5),cp,bottom=ld,color=COL[s],label="Computation",zorder=3,width=0.66)
    ax.errorbar(range(5),ld+cp,yerr=sd,fmt="none",ecolor="#222",capsize=2.5,lw=0.9,zorder=4)
    for i,t in enumerate(ld+cp): ax.text(i,t+sd[i]+0.35,f"{t:.1f}",ha="center",fontsize=7.5)
    ymax=max(ymax,(ld+cp+sd).max())
    ax.set_xticks(range(5)); ax.set_xticklabels(lab,fontsize=7.5,rotation=20); ax.set_title(s); grid(ax)
    ax.set_xlabel("number of values")
axs[0].set_ylabel("Analyzer time (s)"); axs[0].set_ylim(0,ymax*1.12)
h=[plt.Rectangle((0,0),1,1,color=GREY),plt.Rectangle((0,0),1,1,color="#555")]
axs[0].legend(h,["Load public context","Computation (scheme colour)"],fontsize=7,frameon=False,loc="upper left")
plt.tight_layout(); plt.savefig(OUT / "fig_analysis_vs_size.png",bbox_inches="tight"); plt.close()

# ---- Fig D: data sizes (log) ----
MiB=1048576
items=[("public_material_bytes_mean","Public material\n(sent once)"),("enc_data_bytes_mean","Encrypted\ncolumn"),
       ("enc_result_bytes_mean","Encrypted\nresult"),("secret_key_bytes_mean","Holder's private\ndirectory")]
fig,ax=plt.subplots(figsize=(8.2,3.6)); w=0.26
for j,s in enumerate(sch):
    v=[S[s.lower()].loc[5000,k]/MiB for k,_ in items]
    b=ax.bar(np.arange(4)+(j-1)*w,v,width=w,color=COL[s],label=s,zorder=3)
    for xi,vi in zip(np.arange(4)+(j-1)*w,v): ax.text(xi,vi*1.12,f"{vi:.2f}" if vi<10 else f"{vi:.1f}",ha="center",fontsize=6.8)
ax.set_yscale("log"); ax.set_ylim(0.3,1500); ax.set_xticks(range(4)); ax.set_xticklabels([l for _,l in items],fontsize=8)
ax.set_ylabel("size (MiB, log scale)"); grid(ax); ax.legend(frameon=False,ncol=3,loc="upper right",fontsize=8)
ax.set_title("Mean file sizes, 5,000 values")
plt.tight_layout(); plt.savefig(OUT / "fig_data_sizes.png",bbox_inches="tight"); plt.close()

# ---- Fig E: sum of squares vs plaintext modulus (limit of exact schemes) ----
raw_bfv = pd.read_csv(BENCHMARK / "results" / "results_bfv" / "results_bfv_raw.csv")
sum_squares = raw_bfv.groupby("n_rows")["true_sum_sq"].first()
mean_square = sum_squares.loc[5000] / 5000
# The two moduli are indistinguishable at this scale. See report Section 7.3.
approx_modulus = 2 ** 44
sizes_for_curve = np.logspace(2, 6.3, 200)
limit = approx_modulus / mean_square

fig, ax = plt.subplots(figsize=(7.4, 3.5))
ax.plot(sizes_for_curve, sizes_for_curve * mean_square, color="#1B4F72", lw=2,
        label=f"Estimate using the full-column mean of x² ({mean_square:,.0f})", zorder=3)
ax.axhline(approx_modulus, color="#C0392B", lw=1.6, ls="--",
           label="Approximate BFV and BGV moduli (1.76 × 10¹³)", zorder=3)
ax.axvline(limit, color="#C0392B", lw=0.9, ls=":")
ax.annotate(f"Estimated crossing\n≈ {round(limit, -2):,.0f} values",
            xy=(limit, approx_modulus), xytext=(7, -13), textcoords="offset points",
            va="top", fontsize=8, color="#C0392B")
ax.scatter(sum_squares.index, sum_squares, color="#D35400", s=26,
           label="Benchmark inputs", zorder=4)
for size in (5000, 10000, 50000):
    ax.annotate(f"{size:,}", xy=(size, sum_squares.loc[size]), xytext=(-8, 11),
                textcoords="offset points", fontsize=8, color="#D35400", ha="right")
ax.set(xscale="log", yscale="log", xlabel="number of salaries n", ylabel="value",
       ylim=(2e9, 1e15), xlim=(80, 2e6), title="Sum of squares and the BFV/BGV plaintext moduli")
ax.fill_between(sizes_for_curve, approx_modulus, 1e16, color="#F5B7B1", alpha=0.35, zorder=1)
ax.legend(frameon=False, fontsize=7.8, loc="upper left")
grid(ax, "both")
plt.tight_layout()
plt.savefig(OUT / "fig_overflow_limit.png", bbox_inches="tight")
plt.close()
print("ok")
