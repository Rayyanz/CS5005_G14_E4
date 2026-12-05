"""Recreate report figures from results/measurements.csv.  Joint work.

Usage (from the ZIP root):  python code/plots.py
Writes the plotted numeric values to results/plots/<figure>.csv, a PNG copy to
results/plots/, and the PDF used by LaTeX to report/figures/.
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLOT_DIR = os.path.join(ROOT, "results", "plots")
FIG_DIR = os.path.join(ROOT, "report", "figures")
COLORS = {"rle": "#257de0", "lz77": "#f47230"}       # categorical slots 1, 2
LABELS = {"rle": "RLE", "lz77": "LZ77 (W=64, L=32)"}
TEXT, MUTED, GRID = "#191919", "#666666", "#e3e3e3"
SIZES = [1024, 4096, 16384]
FAMILIES = [("LR", "Long runs"), ("RB", "Repeated blocks"), ("WR", "Weak repetition")]

plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": TEXT,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlesize": 9.5,
                     "axes.titleweight": "bold", "font.family": "DejaVu Sans"})


def load():
    m = {}
    with open(os.path.join(ROOT, "results", "measurements.csv"), newline="") as f:
        for r in csv.DictReader(f):
            m[(r["case_id"], r["method"], r["metric"])] = float(r["value"])
    return m


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def save(fig, name, rows, header, in_report=True):
    """Save plotted values (CSV) and a PNG; the PDF goes to report/figures only if the report uses it."""
    with open(os.path.join(PLOT_DIR, name + ".csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    if in_report:
        # no timestamp, so a figure only changes in Git when its content changes
        fig.savefig(os.path.join(FIG_DIR, name + ".pdf"), bbox_inches="tight",
                    metadata={"CreationDate": None})
    fig.savefig(os.path.join(PLOT_DIR, name + ".png"), dpi=160, bbox_inches="tight")
    plt.close(fig)


def family_bars(m, metric, name, ylabel, log=False, ref=None, fmt="{:.2f}"):
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.15))
    rows, width = [], 0.36
    for ax, (fam, title) in zip(axes, FAMILIES):
        for j, method in enumerate(("rle", "lz77")):
            xs = [i + (j - 0.5) * (width + 0.04) for i in range(3)]
            vals = [m[(f"{fam}_{n}", method, metric)] for n in SIZES]
            bars = ax.bar(xs, vals, width, color=COLORS[method], label=LABELS[method],
                          edgecolor="white", linewidth=1)
            for b, v in zip(bars, vals):
                ax.annotate(fmt.format(v), (b.get_x() + b.get_width() / 2, v),
                            xytext=(0, 2), textcoords="offset points", ha="center",
                            fontsize=6.5, color=TEXT)
            rows += [[f"{fam}_{n}", method, metric, v] for n, v in zip(SIZES, vals)]
        if ref is not None and max(ax.get_ylim()) > ref:
            ax.axhline(ref, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
        ax.set_xticks(range(3), [str(n) for n in SIZES])
        ax.set_xlabel("input size n (bytes)", color=TEXT)
        ax.set_title(title, color=TEXT)
        if log:
            ax.set_yscale("log")
            ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
            ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.margins(y=0.15)
        style(ax)
    axes[0].set_ylabel(ylabel)
    h, lab = axes[0].get_legend_handles_labels()
    fig.legend(h, lab, frameon=False, fontsize=8, ncol=2, loc="upper center",
               bbox_to_anchor=(0.5, 1.07))
    fig.tight_layout()
    save(fig, name, rows, ["case_id", "method", "metric", "value"])


def challenge(m):
    cases = [("CH_D64", "blocks at\ndistance 64"), ("CH_D65", "blocks at\ndistance 65"),
             ("CH_SR", "short runs\n(1-3 bytes)"), ("CH_HDR16", "16-byte input\n(with header)")]
    fig, ax = plt.subplots(figsize=(7.2, 2.5))
    rows, width = [], 0.36
    for j, method in enumerate(("rle", "lz77")):
        xs = [i + (j - 0.5) * (width + 0.04) for i in range(len(cases))]
        vals = [m[(c, method, "compression_ratio")] for c, _ in cases]
        bars = ax.bar(xs, vals, width, color=COLORS[method], label=LABELS[method],
                      edgecolor="white", linewidth=1)
        for b, v in zip(bars, vals):
            ax.annotate(f"{v:.3f}", (b.get_x() + b.get_width() / 2, v), xytext=(0, 2),
                        textcoords="offset points", ha="center", fontsize=7, color=TEXT)
        rows += [[c, method, "compression_ratio", v] for (c, _), v in zip(cases, vals)]
    ax.axhline(1.0, color=MUTED, linewidth=1, linestyle=(0, (4, 3)))
    ax.annotate("ratio 1 =\nno saving", (1.5, 1.0), xytext=(0, 3), textcoords="offset points",
                ha="center", va="bottom", fontsize=7, color=MUTED)
    ax.set_xticks(range(len(cases)), [t for _, t in cases])
    ax.set_ylabel("modeled bits / 8n")
    ax.margins(y=0.15)
    ax.legend(frameon=False, fontsize=7.5, loc="upper right")
    style(ax)
    fig.tight_layout()
    save(fig, "fig_challenge_ratio", rows, ["case_id", "method", "metric", "value"], in_report=False)


def match_lengths():
    hist = {}
    with open(os.path.join(ROOT, "results", "structure.csv"), newline="") as f:
        for r in csv.DictReader(f):
            if r["method"] == "lz77" and r["kind"] == "match_length" and \
                    r["case_id"] in ("LR_4096", "RB_4096", "WR_4096"):
                hist.setdefault(r["case_id"], {})[int(r["value"])] = int(r["count"])
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.3), sharex=True)
    rows = []
    for ax, cid, title in zip(axes, ("LR_4096", "RB_4096", "WR_4096"),
                              ("Long runs, n=4096", "Repeated blocks, n=4096", "Weak repetition, n=4096")):
        h = hist.get(cid, {})
        ks = sorted(h)
        ax.bar(ks, [h[k] for k in ks], 0.8, color=COLORS["lz77"])
        rows += [[cid, "lz77", "match_length", k, h[k]] for k in ks]
        ax.set_title(title, color=TEXT)
        ax.set_xlabel("match length (bytes)", color=TEXT)
        style(ax)
    axes[0].set_ylabel("LZ77 match tokens")
    fig.tight_layout()
    save(fig, "fig_lz77_match_lengths", rows, ["case_id", "method", "kind", "value", "count"],
         in_report=False)


def slide_main(m, n=16384):
    """Values plotted on slide 7 (both methods' ratio per family at size n).
    The PowerPoint deck draws its own native chart from these numbers, so only the CSV is saved."""
    rows = [[f"{fam}_{n}", method, "compression_ratio", m[(f"{fam}_{n}", method, "compression_ratio")]]
            for method in ("rle", "lz77") for fam, _ in FAMILIES]
    with open(os.path.join(PLOT_DIR, "fig_slide_main.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case_id", "method", "metric", "value"])
        w.writerows(rows)


def main():
    os.makedirs(PLOT_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    m = load()
    family_bars(m, "compression_ratio", "fig_ratio_by_family",
                "modeled bits / 8n", ref=1.0, fmt="{:.3g}")
    family_bars(m, "comparisons_per_input_byte", "fig_work_by_family",
                "byte comparisons per input byte\n(log scale)", log=True, fmt="{:.3g}")
    challenge(m)
    match_lengths()
    slide_main(m)
    print("figures written to report/figures and results/plots")


if __name__ == "__main__":
    main()
