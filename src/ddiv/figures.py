"""Figures for the paper, drawn from run outputs only.
Usage: python -m ddiv.figures <day1_run_dir> <versions_dir> <out_dir>
"""
import datetime as dt
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from . import labels as L

INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
HATCH = ["", "//", "..", "\\\\", "xx", "--", "oo"]
RELEASES = {"20.0.0": "2023-12-07", "23.0.0": "2024-03-18", "25.0.0": "2024-06-05", "26.0.0": "2024-12-10",
            "27.0.0": "2025-07-07", "28.0.0": "2025-11-17", "29.0.0": "2026-02-23", "30.0.0": "2026-03-16",
            "30.39.0": "2026-12-08"}  # PyPI upload dates

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
                     "font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "pdf.fonttype": 42})


def versions(vdir, out):
    tab = json.load(open(os.path.join(vdir, "versions_summary.json")))
    vers = sorted(tab, key=lambda v: RELEASES[v])
    x = [dt.date.fromisoformat(RELEASES[v]) for v in vers]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 2.4), sharex=True)
    for ax, t, name in zip(axes, ["duckdb", "sqlite"], ["DuckDB", "SQLite"]):
        for key, color, marker, label in [("silent", SERIES[0], "o", "silent wrong answers"),
                                          ("loud", SERIES[1], "s", "loud failures")]:
            y = [tab[v][t][key] for v in vers]
            ax.plot(x, y, color=color, lw=2, marker=marker, ms=4, mec="white", mew=1)
            ax.annotate(f"{label} ({y[-1]})", (x[-1], y[-1]), xytext=(4, 0), textcoords="offset points",
                        va="center", fontsize=7, color=INK)
        ax.set_title(name, fontsize=8, color=INK, loc="left")
        ax.set_ylim(0, None)
        ax.grid(axis="y", color=GRID, lw=0.6)
        ax.set_ylabel("queries (of 576)")
        ax.tick_params(axis="x", labelrotation=0)
        ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%Y"))
        ax.xaxis.set_major_locator(matplotlib.dates.YearLocator())
        ax.set_xlim(dt.date(2023, 10, 1), dt.date(2027, 9, 1))
    axes[1].set_ylabel("")
    fig.text(0.5, 0.0, "sqlglot release date (plain translation, no schema)", ha="center", fontsize=7, color=INK2)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def causes(run_dir, out):
    s = json.load(open(os.path.join(run_dir, "summary.json")))["silent_by_cause"]
    targets = [("duckdb", "DuckDB"), ("duckdb+schema", "DuckDB + schema"), ("sqlite", "SQLite"),
               ("sqlite+schema", "SQLite + schema"), ("datafusion", "DataFusion (no translation)")]
    fig, ax = plt.subplots(figsize=(6.6, 2.6))
    for yi, (t, name) in enumerate(targets):
        left = 0
        for ci, c in enumerate(L.CAUSES):
            n = s[c][t]
            if n:
                ax.barh(yi, n, left=left, height=0.6, color=SERIES[ci], hatch=HATCH[ci], edgecolor="white",
                        linewidth=1.5)
                left += n
        ax.text(left + 0.8, yi, str(left), va="center", fontsize=7, color=INK)
    ax.set_yticks(range(len(targets)), [n for _, n in targets])
    ax.invert_yaxis()
    ax.set_xlabel("queries with a silent wrong answer (of 576)")
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    handles = [matplotlib.patches.Patch(facecolor=SERIES[i], hatch=HATCH[i], edgecolor="white",
                                        label=c.replace("_", " ")) for i, c in enumerate(L.CAUSES)]
    ax.legend(handles=handles, ncol=4, fontsize=6.5, frameon=False, loc="upper center",
              bbox_to_anchor=(0.45, -0.22))
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    run_dir, vdir, out_dir = sys.argv[1:4]
    os.makedirs(out_dir, exist_ok=True)
    causes(run_dir, os.path.join(out_dir, "Fig1.pdf"))
    versions(vdir, os.path.join(out_dir, "Fig2.pdf"))
    for f in ("Fig1.pdf", "Fig2.pdf"):
        print(os.path.join(out_dir, f))
