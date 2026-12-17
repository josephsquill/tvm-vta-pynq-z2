#!/usr/bin/env python3
"""Build slides/tvm_vta_pynq_z2.pptx (7 slides, 5-minute talk incl. the demo video) from logs/ and report/figures/.

Numbers come from the logs (via make_figures.py parsers); anything not measured yet prints as TBD.
Speaker-note budgets: 30, 30, 20, 90, 60, 40, 30 s (~150 words/min).
Run scripts/make_figures.py first. Usage: python3 scripts/make_slides.py [--names "A, B"] [--copy]
"""
import argparse
import os
import shutil
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_figures as mf  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--names", default="Joe Squillacioti")
ap.add_argument("--copy", action="store_true", help="also copy to C:\\Users\\jsqui\\Downloads")
args = ap.parse_args()

P = mf.P
FIG = mf.OUT
OUTDIR = os.path.join(P, "slides")
os.makedirs(OUTDIR, exist_ok=True)
OUTFILE = os.path.join(OUTDIR, "tvm_vta_pynq_z2.pptx")
GITHUB = "github.com/josephsquill/tvm-vta-pynq-z2"

BLUE = RGBColor(0x25, 0x7D, 0xE0)
ORANGE = RGBColor(0xF4, 0x72, 0x30)
TEXT = RGBColor(0x19, 0x19, 0x19)
TEXT2 = RGBColor(0x66, 0x66, 0x66)
GREEN = RGBColor(0x00, 0x8A, 0x17)
LIGHT = RGBColor(0xF1, 0xF3, 0xF4)

# ------------------------------------------------------------------ numbers from logs
vta, _ = mf.profile("vta")
cpu, _ = mf.profile("arm_cpu")
n50, e50 = mf.tuning("ch17_tune_n50.log")
n1000, e1000 = mf.tuning("ch17_tune_n1000.log")
ch15 = mf.ch15_ms("ch15_deploy_classification.log")
_, gops_cpu, gops_vta = mf.conv2d_gops("ch10_hw_conv2d.log")
ch16_path = os.path.join(mf.LOGS, "ch16_own100_ch15_deploy_classification.log")
ch16 = mf.ch15_ms("ch16_own100_ch15_deploy_classification.log") if os.path.exists(ch16_path) else None
oos_path = os.path.join(mf.LOGS, "ch16_oos120_ch15_deploy_classification.log")  # experiment only
oos = mf.ch15_ms("ch16_oos120_ch15_deploy_classification.log") if os.path.exists(oos_path) else None

first_conv = max(float(r["time_ms"]) for r in mf.profile("vta")[1] if r["unit"] == "ARM CPU")
speedup = cpu["end_to_end_ms"] / vta["end_to_end_ms"]
best_layer_gain = max(b / a for a, b in zip(n50, n1000))
f142 = ("%.0f ms vs %.0f ms" % (ch16[0], ch15[0])) if ch16 else "TBD (bitstream build in progress)"

# ------------------------------------------------------------------ helpers
prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
W, H = prs.slide_width, prs.slide_height


def add_text(slide, x, y, w, h, text, size=20, bold=False, color=TEXT, align=PP_ALIGN.LEFT):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if isinstance(line, tuple):
            line, lsize, lbold, lcolor = line
        else:
            lsize, lbold, lcolor = size, bold, color
        r = p.add_run()
        r.text = line
        r.font.size, r.font.bold, r.font.color.rgb, r.font.name = Pt(lsize), lbold, lcolor, "Calibri"
        p.alignment = align
        p.space_after = Pt(6)
    return tb


def new_slide(title, number):
    s = prs.slides.add_slide(BLANK)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.18), H)
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()
    if title:
        add_text(s, Inches(0.6), Inches(0.35), Inches(12), Inches(0.9), title, size=32, bold=True)
    add_text(s, Inches(11.9), Inches(6.95), Inches(1.2), Inches(0.4), "%d / 7" % number, size=11, color=TEXT2,
             align=PP_ALIGN.RIGHT)
    return s


def picture(slide, name, x, y, w=None, h=None):
    path = os.path.join(FIG, name)
    return slide.shapes.add_picture(path, x, y, width=w, height=h)


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


# ------------------------------------------------------------------ 1. title + goal (30 s)
s = new_slide(None, 1)
add_text(s, Inches(0.8), Inches(1.6), Inches(11.5), Inches(1.4),
         "Running deep learning on an FPGA accelerator: TVM-VTA on the PYNQ-Z2", size=40, bold=True)
add_text(s, Inches(0.8), Inches(3.25), Inches(11.5), Inches(0.6),
         "Goal: compile CNNs with TVM, run them on the VTA accelerator in the FPGA, and build our own VTA bitstream",
         size=22, color=TEXT2)
add_text(s, Inches(0.8), Inches(4.7), Inches(11.5), Inches(1.6),
         [(args.names, 22, True, TEXT), ("EECE 451/573 Digital System Design II · Project Option 4 · December 8, 2026",
                                         18, False, TEXT2)])
notes(s, "(30 s) Our project is Option 4: deploying the TVM compiler and its VTA deep-learning accelerator on a "
         "PYNQ-Z2 FPGA board. TVM takes a neural network, quantizes it to 8 bits and compiles it; VTA is an open "
         "accelerator with a 16-by-16 matrix-multiply core that lives in the FPGA fabric. Our goal was to follow the "
         "whole flow: simulator, board runtime, pre-built bitstream, a real ResNet-18, auto-tuning, and finally a "
         "bitstream we build ourselves at a higher clock.")

# ------------------------------------------------------------------ 2. system diagram (30 s)
s = new_slide("System", 2)
picture(s, "fig_architecture.png", Inches(0.6), Inches(1.4), w=Inches(12.1))
notes(s, "(30 s) On the left is the host: WSL2 Ubuntu 20.04 on Windows, running TVM 0.8 with LLVM. It compiles the "
         "model, cross-compiles ARM code and sends it over Ethernet with TVM's RPC protocol. On the right is the "
         "PYNQ-Z2. Its ARM cores run the TVM runtime and an RPC server; the operators TVM offloads run on VTA in the "
         "FPGA, which reads and writes DRAM over AXI. The host also programs the FPGA bitstream over the same link.")

# ------------------------------------------------------------------ 3. requirements checklist (20 s)
s = new_slide("Requirements checklist", 3)
ok, part, todo = "✔", "◐", "…"
rows = [
    ("Host TVM build + VTA simulator", ok, "simulator tests pass"),
    ("Board runtime + RPC server", ok, "PYNQ-Z2, PYNQ v2.5 image"),
    ("Pre-built bitstream on hardware", ok, "10/10 conv2d layers correct"),
    ("VTA tutorials (Ch 11–14)", part, "3/4 pass; blocked GEMM mismatches on HW"),
    ("ResNet-18 end to end", ok, "tiger cat, %.0f ms" % vta["end_to_end_ms"]),
    ("Auto-tuning", ok, "50 and 1000 trials/task"),
    ("Own bitstream (Vivado 2020.1)", ok if ch16 else todo, ("100 MHz, timing met" if ch16 else "TBD") + "; 142/120 MHz failed timing"),
    ("Report · code · GitHub · video", todo, "in progress"),
]
tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(0.6), Inches(1.45), Inches(12.1), Inches(5.2)).table
tbl.columns[0].width, tbl.columns[1].width, tbl.columns[2].width = Inches(5.2), Inches(1.2), Inches(5.7)
for j, head in enumerate(["Requirement", "Status", "Evidence"]):
    c = tbl.cell(0, j)
    c.text = head
    c.text_frame.paragraphs[0].runs[0].font.size = Pt(16)
    c.text_frame.paragraphs[0].runs[0].font.bold = True
    c.fill.solid()
    c.fill.fore_color.rgb = BLUE
for i, (req, st, ev) in enumerate(rows, start=1):
    for j, val in enumerate([req, st, ev]):
        c = tbl.cell(i, j)
        c.text = val
        run = c.text_frame.paragraphs[0].runs[0]
        run.font.size = Pt(16 if j != 1 else 18)
        run.font.color.rgb = TEXT if j != 1 else (GREEN if st == ok else ORANGE)
        if j == 1:
            c.text_frame.paragraphs[0].alignment = PP_ALIGN.CENTER
        c.fill.solid()
        c.fill.fore_color.rgb = LIGHT if i % 2 else RGBColor(0xFF, 0xFF, 0xFF)
notes(s, "(20 s) Here is where we stand. Everything on the hardware path works: simulator, board runtime, RPC, "
         "the pre-built bitstream and ResNet-18. One tutorial, the blocked matrix multiply, gives wrong results on "
         "the board though it passes in the simulator. Our own bitstream missed timing at 142 and 120 MHz, so the official one runs at 100 MHz; it is %s."
      % ("done" if ch16 else "still building"))

# ------------------------------------------------------------------ 4. demo video (90 s)
s = new_slide("Demo", 4)
ph = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.4), Inches(1.4), Inches(10.5), Inches(5.3))
ph.fill.solid()
ph.fill.fore_color.rgb = LIGHT
ph.line.color.rgb = TEXT2
tf = ph.text_frame
tf.text = "Demo video (insert recording here)"
tf.paragraphs[0].runs[0].font.size = Pt(28)
tf.paragraphs[0].runs[0].font.color.rgb = TEXT2
tf.paragraphs[0].alignment = PP_ALIGN.CENTER
notes(s, "(90 s, video ~75 s + lead-in) Lead-in: 'Here is the system running live.' Then play the video. "
         "If narrating over it: First, the board answers over SSH and the RPC server on the board is listening on "
         "port 9091. Next, the vector-add tutorial: TVM compiles it, programs the FPGA and VTA adds two vectors "
         "correctly. Then the 2D-convolution tutorial, which uses VTA's matrix unit with virtual threading for "
         "latency hiding, also verified against NumPy. Finally ResNet-18: TVM quantizes it to 8 bits, packs the "
         "layers for VTA, and the board classifies the test image as a tiger cat, in about %.0f milliseconds per "
         "image. (Separate 15 s clip: our own 100 MHz bitstream being programmed and running.) "
         "Wrap: 'Everything you saw ran on the PYNQ-Z2; the host only compiles and sends the code.'"
      % vta["end_to_end_ms"])

# ------------------------------------------------------------------ 5. results (60 s)
s = new_slide("Results", 5)
bul = [
    ("Correctness: 10/10 conv2d layers, 3/4 tutorials, ResNet-18 top-1 tiger cat", 17, False, TEXT),
    ("ResNet-18: %.0f ms with VTA vs %.0f ms CPU-only → %.1f×" % (vta["end_to_end_ms"], cpu["end_to_end_ms"], speedup),
     17, True, TEXT),
    ("Own bitstream vs pre-built (both 100 MHz): " + f142, 17, False, TEXT if ch16 else TEXT2),
    ("Auto-tuning: layers up to %.0f× faster, end to end unchanged (%.0f → %.0f ms)" % (best_layer_gain, e50, e1000),
     17, False, TEXT),
    ("Why: the first 7×7 conv runs FP32 on the ARM CPU = %.0f of %.0f ms; VTA layers only %.0f ms"
     % (first_conv, vta["per_op_sum_ms"], vta["by_unit_ms"]["VTA"]), 17, True, ORANGE),
]
add_text(s, Inches(0.6), Inches(1.35), Inches(5.3), Inches(5.6), bul)
picture(s, "fig_resnet_cpu_vs_vta.png", Inches(6.1), Inches(1.4), w=Inches(6.9))
picture(s, "fig_profile_breakdown.png", Inches(6.1), Inches(3.95), w=Inches(6.9))
notes(s, "(60 s) All ten ResNet-18 convolution layers give correct results on the FPGA, at 8 to 46 GOPS against "
         "about 1 GOPS on the ARM CPU. End to end, ResNet-18 takes %.0f ms with VTA versus %.0f ms on the CPU alone, "
         "%.1f times faster. %s Auto-tuning with 1000 trials made individual layers up to %.0f times faster than a "
         "50-trial run, yet the end-to-end time did not move. The profile explains it: the first 7-by-7 convolution "
         "is kept in floating point and runs on the ARM CPU, %.0f of the %.0f milliseconds. All 19 layers on VTA "
         "together take only %.0f. So the next win is moving that first layer off the CPU, not tuning VTA further."
      % (vta["end_to_end_ms"], cpu["end_to_end_ms"], speedup,
         ("Our own bitstream, built with Vivado 2020.1 at 100 MHz, gives %.0f ms versus %.0f for the pre-built one." % (ch16[0], ch15[0])) if ch16
         else "Our own bitstream result is still pending.",
         best_layer_gain, first_conv, vta["per_op_sum_ms"], vta["by_unit_ms"]["VTA"]))

# ------------------------------------------------------------------ 6. challenges and fixes (40 s)
s = new_slide("Challenges and fixes", 6)
items = [
    ("WSL networking", "Mirrored networking instead of nmcli; firewall blocked the tracker → SSH reverse tunnel"),
    ("Runtime JIT bug", "First reconfig built an incomplete libvta.so → relink with CMake, no source change"),
    ("Timing closure", "142 / 120 / stock 100 MHz all missed timing (chip 94% BRAM, 100% DSP) → 100 MHz with a 6 ns HLS target: met"),
    ("Y2K22", "Vivado HLS 2020.1 IP export fails after 2021 → run HLS with faketime set to 2021-12-31"),
    ("Why not Vivado 2025.1", "VTA 0.8 needs the old vivado_hls flow, removed in newer Vivado → install 2020.1 in WSL"),
]
y = Inches(1.45)
for head, body in items:
    add_text(s, Inches(0.6), y, Inches(3.6), Inches(0.9), head, size=19, bold=True, color=BLUE)
    add_text(s, Inches(4.2), y, Inches(8.6), Inches(0.9), body, size=17)
    y += Inches(1.05)
notes(s, "(40 s) A few problems cost us time. The Windows firewall blocked the tuning tracker, so we tunnelled "
         "it over SSH. TVM's runtime rebuild produced an incomplete library; we relinked it. TVM 0.8 ignores the "
         "tutorial's 142 MHz setting, so we patched our build copy, but 142, 120 and even the stock 100 MHz "
         "settings missed timing on this nearly full chip. 100 MHz with a tighter 6 ns HLS target met it. HLS 2020.1 "
         "fails after 2021, so it ran with a faked 2021 date, and Vivado 2025.1 lacks the HLS flow VTA needs.")

# ------------------------------------------------------------------ 7. conclusion (30 s)
s = new_slide("Conclusion", 7)
add_text(s, Inches(0.6), Inches(1.45), Inches(12), Inches(4.2), [
    ("Full TVM → VTA flow works on the PYNQ-Z2: %.1f× faster ResNet-18 than the CPU" % speedup, 22, False, TEXT),
    ("Profile before tuning: the bottleneck was on the CPU, not the accelerator", 22, False, TEXT),
    ("Old toolchains need care: versions, date bugs, and hidden config fields", 22, False, TEXT),
    ("AI assistant (Claude Code) ran commands and diagnosed issues; all results come from our logs", 18, False, TEXT2),
])
add_text(s, Inches(0.6), Inches(5.7), Inches(12), Inches(0.8), GITHUB, size=26, bold=True, color=BLUE)
notes(s, "(30 s) To sum up: the full TVM-to-VTA flow runs on our PYNQ-Z2, and ResNet-18 is %.1f times faster with "
         "the accelerator than on the ARM CPU alone. The main lesson is to profile before optimizing: tuning the "
         "accelerator could not help because the bottleneck was on the CPU. We used Claude Code as an assistant to "
         "run and debug the setup; every number here comes from our own logs. Code, logs and scripts are on GitHub. "
         "Thank you, we are happy to take questions." % speedup)

prs.save(OUTFILE)
print("wrote", OUTFILE)
if args.copy:
    dst = "/mnt/c/Users/jsqui/Downloads/tvm_vta_pynq_z2.pptx"
    shutil.copy(OUTFILE, dst)
    print("copied to", dst)
