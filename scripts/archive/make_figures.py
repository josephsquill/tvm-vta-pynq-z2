#!/usr/bin/env python3
"""Make the slide/report figures from logs/ into report/figures/ (PNG, 200 dpi).

Every number is parsed from the logs, nothing is typed in by hand. Figures whose data is not there yet
(e.g. the Ch 16 bitstream) are skipped with a message.
Colours: reference palette slot 1 (blue) = VTA, slot 2 (orange) = ARM CPU, grey = neutral.
"""
import csv
import json
import os
import re

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

P = os.path.expanduser("~/vta-project")
LOGS = os.path.join(P, "logs")
OUT = os.path.join(P, "report", "figures")
os.makedirs(OUT, exist_ok=True)

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GREY, LIGHT = "#9aa0a6", "#e8eaed"
TEXT, TEXT2 = "#191919", "#666666"
plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "text.color": TEXT, "axes.labelcolor": TEXT2,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.edgecolor": "#c4c7c5", "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": LIGHT, "grid.linewidth": 0.8,
    "axes.axisbelow": True, "axes.titleweight": "bold", "axes.titlesize": 13, "axes.titlelocation": "left",
    "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight", "figure.facecolor": "white",
})


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path)
    plt.close(fig)
    print("wrote", path)


def read(name):
    with open(os.path.join(LOGS, name), errors="replace") as f:
        return f.read().replace("\r", "\n")


# ---------------------------------------------------------------- data
def conv2d_gops(log):
    txt = read(log)
    cpu = [float(x) for x in re.findall(r"CPU CONV2D TEST PASSED: .*?, ([\d.]+) GOPS", txt)]
    vta = [float(x) for x in re.findall(r"VTA CONV2D TEST PASSED: .*?, ([\d.]+) GOPS", txt)]
    wl = re.findall(r"Conv2DWorkload\(batch=1, height=(\d+), width=\d+, in_filter=(\d+), out_filter=(\d+), "
                    r"hkernel=(\d+), wkernel=\d+, hpad=\d+, wpad=\d+, hstride=(\d+)", txt)
    labels = ["%sx%s %s→%s k%s s%s" % (h, h, i, o, k, s) for h, i, o, k, s in wl]
    return labels[:len(vta)], cpu, vta


def tuning(log):
    res = {}
    for t, best in re.findall(r"\[Task +(\d+)/10\]\s+Current/Best:\s+[\d.]+/\s+([\d.]+) GFLOPS.*?Done", read(log)):
        res[int(t)] = float(best)
    e2e = re.search(r"Mean inference time \(std dev\): ([\d.]+) ms", read(log))
    return [res[i] for i in sorted(res)], float(e2e.group(1)) if e2e else None


def ch15_ms(log):
    m = re.search(r"Performed inference in ([\d.]+)ms \(std = ([\d.]+)\)", read(log))
    return (float(m.group(1)), float(m.group(2))) if m else None


def profile(tag):
    path = os.path.join(LOGS, "profile_%s.json" % tag)
    if not os.path.exists(path):
        return None, None
    rows = list(csv.DictReader(open(os.path.join(LOGS, "profile_%s.csv" % tag))))
    return json.load(open(path)), rows


# ---------------------------------------------------------------- diagrams
def box(ax, x, y, w, h, text, fc, ec, fs=10, weight="normal", tc=TEXT):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.4))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, weight=weight, color=tc,
            linespacing=1.35)


def arrow(ax, x1, y1, x2, y2, text=None, both=False):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="<|-|>" if both else "-|>", color=TEXT2, lw=1.6))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, text, ha="center", va="bottom", fontsize=9, color=TEXT2)


def fig_architecture():
    fig, ax = plt.subplots(figsize=(13, 5.2))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 5.2)
    ax.axis("off")
    # Host
    box(ax, 0.2, 0.3, 5.2, 4.6, "", "#f8f9fa", "#c4c7c5")
    ax.text(0.45, 4.6, "Host: Windows 11 + WSL2 Ubuntu 20.04", fontsize=11, weight="bold", va="center")
    box(ax, 0.5, 3.15, 4.6, 1.0, "TVM v0.8.0 compiler (Python 3.8, LLVM 10)\nRelay → quantize → graph_pack → VTA schedules",
        "white", GREY, fs=9)
    box(ax, 0.5, 1.95, 4.6, 0.9, "AutoTVM tuner + RPC tracker :9190\nVTA functional simulator (fsim)", "white", GREY, fs=9)
    box(ax, 0.5, 0.6, 4.6, 1.05, "RPC client · 192.168.2.1\ncross-compiles ARMv7 code, uploads\nmodules + bitstream (.bit)",
        "white", BLUE, fs=9)
    # Link
    arrow(ax, 5.15, 1.1, 7.85, 1.1, both=True)
    ax.text(6.5, 1.3, "Ethernet, TVM RPC :9091", ha="center", fontsize=10, color=TEXT2)
    ax.text(6.5, 0.75, "(WSL mirrored networking)", ha="center", fontsize=8.5, color=TEXT2)
    # Board
    box(ax, 7.6, 0.3, 5.2, 4.6, "", "#f8f9fa", "#c4c7c5")
    ax.text(7.85, 4.6, "PYNQ-Z2 (Zynq XC7Z020), PYNQ v2.5 image", fontsize=10.5, weight="bold", va="center")
    box(ax, 7.9, 2.65, 4.6, 1.55,
        "ARM Cortex-A9 (PS) · 192.168.2.99\nvta.exec.rpc_server · libtvm_runtime.so\nlibvta.so (JIT runtime, CMA buffers)\n"
        "runs the non-offloaded operators", "white", ORANGE, fs=9)
    box(ax, 7.9, 0.6, 4.6, 1.6, "FPGA fabric (PL): VTA accelerator\nfetch → load → compute → store\n"
        "GEMM 16×16 + ALU · int8 in, int32 acc", "white", BLUE, fs=9)
    arrow(ax, 10.2, 2.62, 10.2, 2.23, both=True)
    ax.text(10.32, 2.42, "AXI + DRAM (DMA)", fontsize=8.5, color=TEXT2, va="center")
    save(fig, "fig_architecture.png")


def fig_workflow():
    fig, ax = plt.subplots(figsize=(12, 2.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 2.6)
    ax.axis("off")
    steps = [("1  Simulator", "TARGET=sim\nfsim on the host\n(Ch 4–6)"),
             ("2  Board runtime", "copy tree, build\nlibtvm_runtime + libvta\n(Ch 7–8)"),
             ("3  RPC", "vta.exec.rpc_server\n:9091 on the board\n(Ch 9)"),
             ("4  Pre-built bitstream", "100 MHz VTA, tests\n+ tutorials + ResNet-18\n(Ch 10–15, 17)"),
             ("5  Our bitstream", "Vivado HLS 2020.1\n100 MHz, timing met\n(Ch 16)")]
    w, gap = 2.1, 0.3
    for i, (t, d) in enumerate(steps):
        x = 0.15 + i * (w + gap)
        ec = BLUE if i < 4 else ORANGE
        box(ax, x, 0.25, w, 2.0, "", "white", ec)
        ax.text(x + w / 2, 1.85, t, ha="center", va="center", fontsize=10.5, weight="bold")
        ax.text(x + w / 2, 0.95, d, ha="center", va="center", fontsize=9, color=TEXT2, linespacing=1.35)
        if i < len(steps) - 1:
            arrow(ax, x + w + 0.02, 1.25, x + w + gap - 0.02, 1.25)
    save(fig, "fig_workflow.png")


# ---------------------------------------------------------------- charts
def fig_conv2d():
    labels, cpu, vta = conv2d_gops("ch10_hw_conv2d.log")
    if not vta:
        print("skip conv2d: no data")
        return
    fig, ax = plt.subplots(figsize=(10, 4.6))
    y = range(len(vta))
    h = 0.36
    ax.barh([i - h / 2 for i in y], vta, height=h, color=BLUE, label="VTA (FPGA, 100 MHz)")
    ax.barh([i + h / 2 for i in y], cpu[:len(vta)], height=h, color=ORANGE, label="ARM Cortex-A9 CPU")
    for i, v in enumerate(vta):
        ax.text(v + 0.5, i - h / 2, "%.1f" % v, va="center", fontsize=8.5, color=TEXT2)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlabel("GOPS (higher is better)")
    ax.grid(axis="y", visible=False)
    ax.set_title("ResNet-18 conv2d layers on PYNQ-Z2: VTA vs ARM CPU (test_benchmark_topi_conv2d)")
    ax.legend(loc="lower right")
    save(fig, "fig_conv2d_gops.png")


def fig_resnet():
    vta, _ = profile("vta")
    cpu, _ = profile("arm_cpu")
    if not (vta and cpu):
        print("skip resnet: no profile")
        return
    fig, ax = plt.subplots(figsize=(10, 2.8))
    vals = [cpu["end_to_end_ms"], vta["end_to_end_ms"]]
    names = ["ARM CPU only (FP32)", "VTA, pre-built 100 MHz"]
    ax.barh(names, vals, color=[ORANGE, BLUE], height=0.5)
    for i, v in enumerate(vals):
        ax.text(v + 60, i, "%.0f ms" % v, va="center", fontsize=11, weight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, max(vals) * 1.15)
    ax.set_xlabel("ResNet-18 inference time per image, ms (lower is better)")
    ax.grid(axis="y", visible=False)
    ax.set_title("ResNet-18 end to end: %.1f× faster with VTA" % (vals[0] / vals[1]))
    save(fig, "fig_resnet_cpu_vs_vta.png")


def fig_profile():
    vta, rows = profile("vta")
    if not vta:
        print("skip profile: no data")
        return
    first = max((r for r in rows if r["unit"] == "ARM CPU"), key=lambda r: float(r["time_ms"]))
    first_ms = float(first["time_ms"])
    other_cpu = vta["by_unit_ms"]["ARM CPU"] - first_ms
    vta_ms = vta["by_unit_ms"]["VTA"]
    total = first_ms + other_cpu + vta_ms
    parts = [("First 7×7 conv, FP32 on ARM", first_ms, ORANGE),
             ("Other ARM ops (pool, cast, dense, …)", other_cpu, "#f9b48f"),
             ("19 conv layers on VTA", vta_ms, BLUE)]
    fig, ax = plt.subplots(figsize=(11, 2.6))
    left = 0
    for name, v, c in parts:
        label = "%.0f ms (%.0f%%)" % (v, 100 * v / total)
        inside = v / total > 0.25
        # Narrow blocks print no label; their value goes beside their name in the legend.
        ax.barh([0], [v], left=left, color=c, height=0.55, edgecolor="white", linewidth=2,
                label=name if inside else "%s: %s" % (name, label))
        if inside:
            ax.text(left + v / 2, 0, label, ha="center", va="center", color="white", fontsize=10.5, weight="bold")
        left += v
    ax.set_yticks([])
    ax.set_xlim(0, total)
    ax.set_xlabel("Per-operator time on the board (debug executor), ms; sum = %.0f ms" % total)
    ax.grid(False)
    ax.set_title("Where ResNet-18 time goes with VTA: the first conv on the CPU dominates")
    ax.set_ylim(-0.4, 0.4)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.45), ncol=2, fontsize=9.5)
    save(fig, "fig_profile_breakdown.png")


def fig_tuning():
    n50, e50 = tuning("ch17_tune_n50.log")
    n1000, e1000 = tuning("ch17_tune_n1000.log")
    if len(n50) != 10 or len(n1000) != 10:
        print("skip tuning: incomplete")
        return
    fig, ax = plt.subplots(figsize=(10, 4))
    x = list(range(1, 11))
    w = 0.38
    ax.bar([i - w / 2 for i in x], n50, width=w, color=GREY, label="50 trials / task")
    ax.bar([i + w / 2 for i in x], n1000, width=w, color=BLUE, label="1000 trials / task")
    for i, v in zip(x, n1000):
        ax.text(i + w / 2, v + 0.6, "%.0f" % v, ha="center", fontsize=8.5, color=TEXT2)
    ax.set_xticks(x)
    ax.set_xlabel("AutoTVM task (ResNet-18 conv2d workload, tuning order)")
    ax.set_ylabel("Best GFLOPS on VTA")
    ax.grid(axis="x", visible=False)
    ax.set_title("Auto-tuning: per-layer speed-up, but end-to-end %.0f → %.0f ms (unchanged)" % (e50, e1000))
    ax.legend(loc="upper left")
    save(fig, "fig_tuning.png")


def fig_freq():
    """Pre-built vs our own 100 MHz bitstream (timing met), only once the Ch 16 run exists.
    The out-of-spec 120 MHz experiment is deliberately not plotted (not an official result)."""
    base = ch15_ms("ch15_deploy_classification.log")
    path = os.path.join(LOGS, "ch16_own100_ch15_deploy_classification.log")
    if not os.path.exists(path):
        print("skip freq: Ch 16 not run yet")
        return
    new = ch15_ms("ch16_own100_ch15_deploy_classification.log")
    if not (base and new):
        print("skip freq: no timing")
        return
    fig, ax = plt.subplots(figsize=(10, 2.6))
    ax.barh(["Pre-built bitstream, 100 MHz", "Our Vivado 2020.1 build, 100 MHz"], [base[0], new[0]], xerr=[base[1], new[1]],
            color=[GREY, BLUE], height=0.5, ecolor=TEXT2)
    for i, v in enumerate([base[0], new[0]]):
        ax.text(v + 30, i, "%.1f ms" % v, va="center", fontsize=11, weight="bold")
    ax.invert_yaxis()
    ax.set_xlim(0, max(base[0], new[0]) * 1.2)
    ax.set_xlabel("ResNet-18 inference time (deploy_classification.py), ms")
    ax.grid(axis="y", visible=False)
    ax.set_title("ResNet-18 per image: pre-built vs our own bitstream (both 100 MHz)")
    save(fig, "fig_own_vs_prebuilt.png")


if __name__ == "__main__":
    fig_architecture()
    fig_workflow()
    fig_conv2d()
    fig_resnet()
    fig_profile()
    fig_tuning()
    fig_freq()
