#!/usr/bin/env python3
"""Make the report's data figures (vector PDF, two-column REVTeX style) straight from the run logs.

Every number plotted here is parsed from files in logs/ and bitstreams/, so the figures can be regenerated
after any rerun:

    python3 scripts/make_report_figures.py                                 # -> report/figures/*.pdf
    python3 scripts/make_report_figures.py --out ../Report/latex/figures   # straight into the report source
    python3 scripts/make_report_figures.py -v                              # also print the per-layer table

Needs only numpy + matplotlib (no TVM). Project root = the folder above scripts/.
"""
import json
import os
import re
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LOGS = os.path.join(ROOT, "logs")
BITS = os.path.join(ROOT, "bitstreams")
OUT = os.path.join(ROOT, "report", "figures")
if "--out" in sys.argv:
    OUT = os.path.abspath(sys.argv[sys.argv.index("--out") + 1])
os.makedirs(OUT, exist_ok=True)

# Computer Modern, like the REVTeX text; standard matplotlib colours.
# Colour-blind-safe pair (ColorBrewer Dark2): VTA = teal, ARM CPU = purple; greys for reference series,
# dark red only for failed timing.
TEAL, PURPLE, DARKTEAL, RED, GRAY, DARK, LIGHT = "#1b9e77", "#7570b3", "#0d5c4a", "#b2182b", "#7f7f7f", "#4d4d4d", "#cfcfcf"
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["cmr10"], "mathtext.fontset": "cm",
    "axes.formatter.use_mathtext": True, "axes.unicode_minus": False,
    "font.size": 9, "axes.labelsize": 9, "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 7.5,
    "pdf.fonttype": 42, "axes.linewidth": 0.7, "xtick.direction": "in", "ytick.direction": "in",
    "xtick.top": True, "ytick.right": True, "legend.frameon": False, "figure.dpi": 150,
})


def read(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)
    print("wrote", path)


def panel(ax, letter):
    ax.text(-0.02, 1.04, f"({letter})", transform=ax.transAxes, fontsize=9, ha="right", va="bottom")


# ---------------------------------------------------------------- data
def conv2d_layers(log):
    """Shapes and (cpu_gops, vta_gops) per ResNet-18 conv2d workload, in benchmark order (C1..C10)."""
    txt = read(os.path.join(LOGS, log))
    wls = re.findall(r"Conv2DWorkload\(batch=\d+, height=(\d+), width=\d+, in_filter=(\d+), out_filter=(\d+), "
                     r"hkernel=(\d+), wkernel=\d+, hpad=\d+, wpad=\d+, hstride=(\d+)", txt)
    shapes = []
    for w in wls:
        if w not in shapes:
            shapes.append(w)
    cpu = [float(x) for x in re.findall(r"CPU CONV2D TEST PASSED: .*?, ([\d.]+) GOPS", txt)]
    vta = [float(x) for x in re.findall(r"VTA CONV2D TEST PASSED: .*?, ([\d.]+) GOPS", txt)]
    assert len(shapes) == len(cpu) == len(vta) == 10, (len(shapes), len(cpu), len(vta))
    return shapes, cpu, vta


def tuning(log):
    """Best GFLOPS per extracted task (extraction order) and the end-to-end mean/std (ms)."""
    txt = read(os.path.join(LOGS, log))
    shapes = re.findall(r"^\(1, (\d+), \d+, (\d+), (\d+), (\d), \d, \d, \d, (\d), \d\)$", txt, flags=re.M)[:10]
    best = [float(x) for x in re.findall(r"\[Task\s+\d+/10\].*?Best:\s+[\d.]+/\s+([\d.]+) GFLOPS.*Done", txt)]
    m = re.search(r"Mean inference time \(std dev\): ([\d.]+) ms \(([\d.]+) ms\)", txt)
    assert len(shapes) == 10 and len(best) == 10
    # tune_tasks() iterates over reversed(tasks): progress "Task 1" is the last extracted task.
    return shapes, list(reversed(best)), float(m.group(1)), float(m.group(2))


def e2e(log):
    m = re.search(r"Performed inference in ([\d.]+)ms \(std = ([\d.]+)\)", read(os.path.join(LOGS, log)))
    return float(m.group(1)), float(m.group(2))


def wns(folder):
    txt = read(os.path.join(BITS, folder, "vta_wrapper_timing_summary_routed.rpt"))
    m = re.search(r"Design Timing Summary.*?WNS\(ns\).*?\n\s*-+.*?\n\s*(-?[\d.]+)\s+(-?[\d.]+)\s+(\d+)", txt, flags=re.S)
    return float(m.group(1)), float(m.group(2)), int(m.group(3))


# ---------------------------------------------------------------- figures
def fig_results():
    """(a) per-layer throughput, (b) where the time goes, (c) Amdahl's law."""
    shapes, cpu, vta = conv2d_layers("ch10_hw_conv2d.log")
    v = json.load(open(os.path.join(LOGS, "profile_vta.json")))
    c = json.load(open(os.path.join(LOGS, "profile_arm_cpu.json")))
    fig, axs = plt.subplots(1, 3, figsize=(7.05, 2.25), gridspec_kw={"wspace": 0.42, "width_ratios": [1.25, 1, 1]})

    ax = axs[0]
    x = np.arange(10)
    ax.bar(x - 0.2, vta, 0.4, color=TEAL, label="VTA (FPGA)")
    ax.bar(x + 0.2, cpu, 0.4, color=PURPLE, label="ARM CPU")
    ax.axhline(51.2, color="k", lw=0.7, ls="--")
    ax.text(9.6, 57, "VTA peak 51.2", fontsize=7, ha="right", va="bottom")
    ax.set_yscale("log")
    ax.set_ylim(0.4, 900)
    ax.set_xticks(x)
    ax.set_xticklabels([f"C{i + 1}" for i in x], fontsize=7)
    ax.set_xlabel("ResNet-18 conv2d layer")
    ax.set_ylabel("throughput (GOPS)")
    ax.legend(loc="upper left", ncol=1, handlelength=1.0, borderaxespad=0.3)
    ax.tick_params(axis="x", which="both", top=False)
    panel(ax, "a")

    ax = axs[1]
    cpu_conv_total = c["by_kind_ms"]["ARM CPU | conv2d"]
    cpu_other = c["per_op_sum_ms"] - cpu_conv_total
    first_cpu = first_conv_ms(os.path.join(LOGS, "profile_arm_cpu.csv"))
    first_vta = v["by_kind_ms"]["ARM CPU | conv2d"]
    other_arm = v["by_unit_ms"]["ARM CPU"] - first_vta
    on_vta = v["by_unit_ms"]["VTA"]
    cats = ["first\nconv", "other 19\nconvs", "other\nops", "total"]
    arm = [first_cpu, cpu_conv_total - first_cpu, cpu_other, c["per_op_sum_ms"]]
    wv = [first_vta, on_vta, other_arm, v["per_op_sum_ms"]]
    x = np.arange(4)
    ax.bar(x - 0.2, arm, 0.4, color=PURPLE, label="ARM only")
    ax.bar(x + 0.2, wv, 0.4, color=TEAL, label="with VTA")
    for i in range(4):
        ax.text(i - 0.2, arm[i] * 1.15, f"{arm[i]:.0f}", ha="center", fontsize=5.8, rotation=90, va="bottom")
        ax.text(i + 0.2, wv[i] * 1.15, f"{wv[i]:.0f}", ha="center", fontsize=5.8, rotation=90, va="bottom")
    ax.set_yscale("log")
    ax.set_ylim(8, 2e5)
    ax.set_xticks(x)
    ax.set_xticklabels(cats, fontsize=6.5)
    ax.tick_params(axis="x", which="both", top=False)
    ax.set_ylabel("time per image (ms)")
    ax.legend(loc="upper left", ncol=1, handlelength=1.0, borderaxespad=0.3, fontsize=7)
    panel(ax, "b")

    ax = axs[2]
    cpu_ms, vta_ms = v["by_unit_ms"]["ARM CPU"], v["by_unit_ms"]["VTA"]
    s = np.logspace(0, 2, 200)
    ax.plot(s, cpu_ms + vta_ms / s, color=TEAL, lw=1.4, label="$T_{\\rm CPU}+T_{\\rm VTA}/s$")
    ax.axhline(cpu_ms, color=PURPLE, lw=0.9, ls=":", label=f"$T_{{\\rm CPU}}$ = {cpu_ms:.0f} ms")
    for xs, lab in [(1.0, "100 MHz"), (1.42, "142 MHz")]:
        y = cpu_ms + vta_ms / xs
        ax.plot([xs], [y], "o", ms=3.5, color=DARK)
        ax.text(xs * 1.18, y - 3, f"{lab}: {y:.0f}", fontsize=7, va="center")
    ax.set_xscale("log")
    ax.set_xlabel("speed-up $s$ of the VTA part")
    ax.set_ylabel("ResNet-18 (ms)")
    ax.set_ylim(730, 860)
    ax.legend(loc="center right", fontsize=6.8, handlelength=1.4, borderaxespad=0.3)
    panel(ax, "c")
    save(fig, "fig_results.pdf")


def first_conv_ms(csv_path):
    """Time of fused_nn_conv2d_add_nn_relu (the first 7x7 conv) in a profile CSV."""
    best = None
    for line in read(csv_path).splitlines()[1:]:
        parts = line.split(",")
        if len(parts) >= 5 and parts[2].endswith("fused_nn_conv2d_add_nn_relu"):
            best = float(parts[4])
    assert best is not None, csv_path
    return best


def fig_tuning_timing():
    """(a) tuning per layer, (b) WNS of the four builds, (c) end-to-end latency of every configuration."""
    shapes, _, tophub = conv2d_layers("ch10_hw_conv2d.log")
    sh50, b50, m50, s50 = tuning("ch17_tune_n50.log")
    sh1k, b1k, m1k, s1k = tuning("ch17_tune_n1000.log")
    assert sh50 == sh1k
    # align tuning tasks with the benchmark layers C1..C10 by (H, Cin, Cout, k, stride)
    idx = {sh: i for i, sh in enumerate(sh1k)}
    order = [idx[(h, ci, co, k, s)] for (h, ci, co, k, s) in shapes]
    fig, axs = plt.subplots(1, 3, figsize=(7.05, 2.25), gridspec_kw={"wspace": 0.42, "width_ratios": [1.3, 0.95, 1]})

    ax = axs[0]
    x = np.arange(10)
    w = 0.27
    ax.bar(x - w, [b50[i] for i in order], w, color=LIGHT, label="50 trials")
    ax.bar(x, [b1k[i] for i in order], w, color=TEAL, label="1000 trials")
    ax.bar(x + w, tophub, w, color=DARK, label="TopHub default")
    ax.set_xticks(x)
    ax.set_xticklabels([f"C{i + 1}" for i in x], fontsize=7)
    ax.tick_params(axis="x", which="both", top=False)
    ax.set_xlabel("ResNet-18 conv2d layer")
    ax.set_ylabel("best throughput (GOPS)")
    ax.set_ylim(0, 70)
    ax.legend(loc="upper left", ncol=2, handlelength=1.0, columnspacing=0.7, borderaxespad=0.2, fontsize=7)
    panel(ax, "a")

    ax = axs[1]
    builds = [("142/6", "vta_142MHz"), ("120/6", "vta_120MHz"), ("100/7", "vta_100MHz"), ("100/6", "vta_100MHz_hls6")]
    vals = [wns(f)[0] for _, f in builds]
    ax.bar(range(4), vals, 0.6, color=[RED if w_ < 0 else TEAL for w_ in vals])
    for i, w_ in enumerate(vals):
        ax.text(i, w_ + (0.06 if w_ >= 0 else -0.06), f"{w_:+.2f}" if abs(w_) >= 0.1 else f"{w_:+.3f}",
                ha="center", va="bottom" if w_ >= 0 else "top", fontsize=7)
    ax.axhline(0, color="k", lw=0.7)
    ax.set_xticks(range(4))
    ax.set_xticklabels([b[0] for b in builds], fontsize=7)
    ax.tick_params(axis="x", which="both", top=False)
    ax.set_xlabel("MHz / HLS target (ns)")
    ax.set_ylabel("WNS (ns)")
    ax.set_ylim(-1.9, 0.5)
    panel(ax, "b")

    ax = axs[2]
    cfgs = [("pre-built", e2e("ch15_deploy_classification.log"), TEAL),
            ("tuned 50", (m50, s50), TEAL),
            ("tuned 1000", (m1k, s1k), TEAL),
            ("own 100", e2e("ch16_own100_ch15_deploy_classification.log"), DARKTEAL),
            ("120 (OOS)", e2e("ch16_oos120_ch15_deploy_classification.log"), LIGHT)]
    for i, (lab, (m, sd), col) in enumerate(cfgs):
        ax.bar(i, m, 0.6, color=col, yerr=sd, capsize=2, error_kw={"lw": 0.7})
    ax.set_xticks(range(len(cfgs)))
    ax.set_xticklabels([c_[0] for c_ in cfgs], rotation=30, ha="right", fontsize=7)
    ax.tick_params(axis="x", which="both", top=False)
    ax.set_ylim(700, 900)
    ax.set_ylabel("ResNet-18 (ms)")
    panel(ax, "c")
    save(fig, "fig_tuning_timing.pdf")
    return shapes, order, b50, b1k, tophub, m50, m1k


if __name__ == "__main__":
    fig_results()
    res = fig_tuning_timing()
    if "-v" in sys.argv:
        shapes, order, b50, b1k, tophub, m50, m1k = res
        for n, (sh, i, t) in enumerate(zip(shapes, order, tophub)):
            print(f"C{n + 1:<3} {sh}  50:{b50[i]:6.2f} 1000:{b1k[i]:6.2f} tophub:{t:6.2f}  "
                  f"1000/50:{b1k[i] / b50[i]:4.2f}x  1000/tophub:{(b1k[i] / t - 1) * 100:+5.1f}%")
        print("end-to-end 50:", m50, "1000:", m1k)
