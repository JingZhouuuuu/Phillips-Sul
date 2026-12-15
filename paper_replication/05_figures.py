"""English journal figures. Use --source stata for native Stata exports."""

from pathlib import Path
import argparse
import os
import tempfile

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "yrd_mplcache"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import PercentFormatter, FormatStrFormatter

ROOT = Path(__file__).resolve().parent
BLUE = "#264b64"
RED = "#a34f32"
GRAY = "#606365"


def read(path, name):
    return pd.read_csv(path / (name + ".csv"), float_precision="round_trip")


def style():
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.labelsize": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.linewidth": 0.65,
            "xtick.labelsize": 8,
            "ytick.labelsize": 8,
            "legend.frameon": False,
            "figure.facecolor": "white",
            "pdf.fonttype": 42,
            "savefig.facecolor": "white",
        }
    )


def title(ax, letter, title):
    ax.set_title(f"({letter})  {title}", loc="left", fontsize=10, pad=8, fontweight="medium")


def output(fig, path, name):
    fig.savefig(path / (name + ".png"), dpi=350, bbox_inches="tight", pad_inches=0.08)
    fig.savefig(path / (name + ".pdf"), bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)


def main(source):
    work = ROOT / "results" / source
    if source == "stata" and not (work / "_SUCCESS.txt").is_file():
        raise SystemExit(
            "Native Stata files are pending. Run 02_empirical.do, or use --source python for the supplied replication."
        )
    dest = ROOT / "figures" / source
    dest.mkdir(parents=True, exist_ok=True)
    plan = read(ROOT / "prepared", "design")
    summary = read(work, "summary").merge(plan, on="run_id", validate="one_to_one")
    base = summary.loc[summary.family.eq("base")].iloc[0]
    members = read(work, "membership")
    style()
    if (ROOT / "prepared" / "base_index.csv").is_file():
        index = read(ROOT / "prepared", "base_index")
        fig, ax = plt.subplots(
            1, 2, figsize=(7.2, 3.05), layout="constrained", gridspec_kw={"width_ratios": [1, 1.18]}
        )
        ax[0].scatter(index.ew, index.en, s=6, alpha=0.38, color=BLUE, linewidths=0, rasterized=True)
        hi = 1.03 * index[["ew", "en"]].to_numpy().max()
        ax[0].plot([0, hi], [0, hi], color=GRAY, lw=0.7, ls="--")
        ax[0].set(
            xlabel="Equal-weight index",
            ylabel="Entropy-weight index",
            xlim=(0, hi),
            ylim=(0, hi),
            aspect="equal",
        )
        ax[0].text(
            0.045,
            0.95,
            f"Pooled Pearson = {base.pearson:.4f}\nMean annual Spearman = {base.spearman:.4f}",
            transform=ax[0].transAxes,
            va="top",
            fontsize=7.6,
        )
        title(ax[0], "a", "Index agreement")
        m = members.loc[members.run_id.eq(base.run_id)]
        assert len(m) == 41 and m.city_id.is_unique
        counts = pd.crosstab(m.final_ew, m.final_en).sort_index().sort_index(axis=1)
        ax[1].imshow(counts, cmap="Blues", vmin=0, vmax=counts.values.max(), interpolation="nearest")
        for (row, col), n in np.ndenumerate(counts.to_numpy()):
            ax[1].text(
                col,
                row,
                str(n),
                ha="center",
                va="center",
                fontsize=14,
                color="white" if n > counts.values.max() * 0.55 else BLUE,
            )
        ax[1].set(
            xticks=range(len(counts.columns)),
            xticklabels=[f"EN {k}" for k in counts.columns],
            yticks=range(len(counts.index)),
            yticklabels=[f"EW {k}" for k in counts.index],
            xlabel="Entropy-weight clubs",
            ylabel="Equal-weight clubs",
        )
        ax[1].set_xticks(np.arange(len(counts.columns) - 1) + 0.5, minor=True)
        ax[1].set_yticks(np.arange(len(counts.index) - 1) + 0.5, minor=True)
        ax[1].grid(which="minor", color="white", linewidth=1.5)
        ax[1].tick_params(which="both", length=0)
        title(ax[1], "b", "Final club membership (cities)")
        output(fig, dest, "figure1")
    else:
        print("Figure 1 retained. Its source index panel is not distributed.")
    g = summary[summary.family.eq("path")].sort_values("step")
    lam = g.step / 100
    if g.step.tolist() != list(range(101)):
        raise ValueError("Expected one result per baseline grid point, including both endpoints.")
    # Stacked panels correspond to the submitted manuscript. Also save a wide alternative.
    fig,ax=plt.subplots(2,1,figsize=(6.7,4.5),layout="constrained",sharex=True)
    ax[0].plot(lam,g.spearman,".",color=BLUE,ms=3.7)
    ax[0].yaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    ax[0].set(ylabel="Mean annual Spearman")
    title(ax[0],"a","Agreement in city rankings")
    ax[1].plot(lam,g.jaccard*100,".",color=RED,ms=4.2)
    ax[1].yaxis.set_major_formatter(PercentFormatter(xmax=100,decimals=0))
    ax[1].set(ylabel="Co-club Jaccard",xlabel="Weight-path parameter λ  (0 = equal, 1 = entropy)",
              ylim=(85,101.7),yticks=[85,90,95,100],xticks=np.linspace(0,1,11))
    for a in ax:
        a.grid(axis="y",lw=.45,color="#ddd")
        a.set_axisbelow(True)
        a.set_xlim(-.015,1.015)
    title(ax[1],"b","Agreement in co-club relationships")
    output(fig,dest,"figure2")
    fig, ax = plt.subplots(1, 2, figsize=(8, 2.85), sharex=True)
    fig.subplots_adjust(left=0.085, right=0.99, bottom=0.25, top=0.88, wspace=0.34)
    for a, values, col, heading, ylabel in [
        (
            ax[0],
            g.spearman,
            "#234f6c",
            "(a)  Agreement in city rankings",
            "Mean annual Spearman correlation",
        ),
        (
            ax[1],
            g.jaccard,
            "#a94728",
            "(b)  Agreement in co-club relationships",
            "City-pair Jaccard similarity",
        ),
    ]:
        a.scatter(lam, values, s=6, color=col, linewidth=0, zorder=3)
        a.set(xlim=(-0.025, 1.025), xticks=np.arange(0, 1.01, 0.2))
        a.set_ylabel(ylabel, fontsize=8)
        a.set_title(heading, loc="left", fontsize=9, pad=8)
        a.tick_params(length=3, width=0.6)
        a.grid(axis="y", color="#dddddd", linewidth=0.55)
    ax[0].set(ylim=(0.9961, 1.00024), yticks=np.arange(0.997, 1.0001, 0.001))
    ax[0].yaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    ax[1].set(ylim=(0.85, 1.009), yticks=[0.85, 0.9, 0.95, 1])
    ax[1].yaxis.set_major_formatter(PercentFormatter(1, 0))
    fig.supxlabel(
        "Weight-path parameter λ  (0 = equal weighting, 1 = entropy weighting)", y=0.06, fontsize=8
    )
    output(fig, dest, "figure2_horizontal")
    fig, ax = plt.subplots(figsize=(6.7, 3.15), layout="constrained")
    ax.scatter([2011], [100], c="black", s=23, marker="s", label="Full-period baseline", zorder=3)
    for fam, desc, col, mark, off in [
        ("window_fixed", "Full-period indices held fixed", BLUE, "o", -0.07),
        ("window_rebuilt", "Indices rebuilt in each window", RED, "^", 0.07),
    ]:
        g = summary[summary.family.eq(fam)].sort_values("start")
        ax.scatter(g.start + off, 100 * g.jaccard, color=col, marker=mark, s=33, label=desc, zorder=3)
    ax.set(
        xlabel="First year of window (last year = 2023)",
        ylabel="EW–EN co-club Jaccard",
        xticks=range(2011, 2017),
        yticks=[0, 20, 40, 60, 80, 100],
        ylim=(-1, 105),
        xlim=(2010.7, 2016.3),
    )
    ax.yaxis.set_major_formatter(PercentFormatter(xmax=100, decimals=0))
    ax.grid(axis="y", lw=0.45, color="#ddd")
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=8)
    output(fig, dest, "figure3")
    print("Figures written to", dest)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["stata", "python"], default="python")
    main(ap.parse_args().source)
