"""Per-operator profile of ResNet-18 on PYNQ-Z2, with VTA or CPU-only.

Same model, quantization, graph packing and build as vta/tutorials/frontend/deploy_classification.py (TVM v0.8.0),
then runs it with tvm.contrib.debugger.debug_executor over RPC (per-op timing is measured on the board).

Each fused operator is labelled VTA if its compiled LLVM IR issues VTA work (VTAPushGEMMOp, VTAPushALUOp,
VTALoadBuffer2D, VTAStoreBuffer2D or VTASynchronize), else ARM CPU. (Every op references VTABufferCPUPtr /
VTATLSCommandHandle because buffers live in VTA memory, so those calls do not count.)

Usage:  python3 scripts/profile_resnet18.py --device vta      # pre-built (or currently programmed) bitstream
        python3 scripts/profile_resnet18.py --device arm_cpu  # CPU-only baseline (tutorial's arm_cpu path: FP32)
Outputs: logs/profile_<device>.csv and logs/profile_<device>.json (summary).
"""
import argparse
import csv
import json
import os
import re
import time
from collections import defaultdict
from os.path import join

import numpy as np
from mxnet.gluon.model_zoo import vision
from PIL import Image

import tvm
from tvm import autotvm, relay, rpc
from tvm.contrib import graph_executor, utils
from tvm.contrib.debugger import debug_executor

import vta
from vta.top import graph_pack

parser = argparse.ArgumentParser()
parser.add_argument("--device", choices=["vta", "arm_cpu"], default="vta")
parser.add_argument("--bitstream", default=None, help="absolute path; default = pre-built (bitstream=None)")
parser.add_argument("--tag", default="", help="suffix for output file names")
parser.add_argument("--number", type=int, default=10, help="runs per op for the per-op timing")
args = parser.parse_args()

PROJ = os.path.expanduser("~/vta-project")
TVM = os.environ["TVM_PATH"]
tag = args.device + (("_" + args.tag) if args.tag else "")
env = vta.get_env()
device = args.device
target = env.target if device == "vta" else env.target_vta_cpu
model = "resnet18_v1"
start_pack, stop_pack = "nn.max_pool2d", "nn.global_avg_pool2d"

remote = rpc.connect(os.environ.get("VTA_RPC_HOST", "192.168.2.99"), int(os.environ.get("VTA_RPC_PORT", "9091")))
if device == "vta":
    vta.reconfig_runtime(remote)
    vta.program_fpga(remote, bitstream=args.bitstream)
    print("Programmed FPGA with", args.bitstream or "pre-built bitstream (bitstream=None)")
ctx = remote.ext_dev(0) if device == "vta" else remote.cpu(0)

with autotvm.tophub.context(target):
    shape_dict = {"data": (env.BATCH, 3, 224, 224)}
    gluon_model = vision.get_model(model, pretrained=True)
    t0 = time.time()
    mod, params = relay.frontend.from_mxnet(gluon_model, shape_dict)
    if target.device_name == "vta":
        with tvm.transform.PassContext(opt_level=3):
            with relay.quantize.qconfig(global_scale=8.0, skip_conv_layers=[0]):
                mod = relay.quantize.quantize(mod, params=params)
            relay_prog = graph_pack(mod["main"], env.BATCH, env.BLOCK_OUT, env.WGT_WIDTH,
                                    start_name=start_pack, stop_name=stop_pack)
        with vta.build_config(opt_level=3, disabled_pass={"AlterOpLayout"}):
            graph, lib, params = relay.build(
                relay_prog, target=tvm.target.Target(target, host=env.target_host), params=params)
    else:
        relay_prog = mod["main"]
        with tvm.transform.PassContext(opt_level=3, disabled_pass={"AlterOpLayout"}):
            graph, lib, params = relay.build(
                relay_prog, target=tvm.target.Target(target, host=env.target_host), params=params)
    print("graph built in %.2fs" % (time.time() - t0))

# Which fused functions call into the VTA runtime?
ll = lib.get_source("ll")
func_bodies = {}
for m in re.finditer(r"^define [^@]*@\"?([\w.]+)\"?\(.*?^}", ll, re.M | re.S):
    func_bodies[m.group(1)] = m.group(0)


# Every op touches VTA-allocated buffers (VTABufferCPUPtr / VTATLSCommandHandle), so only ops that issue
# accelerator work (load/store/GEMM/ALU instructions or a sync) count as running on VTA.
VTA_EXEC = re.compile(r"@\"?(VTAPushGEMMOp|VTAPushALUOp|VTALoadBuffer2D|VTAStoreBuffer2D|VTASynchronize)\b")


def uses_vta(func_name):
    return any(VTA_EXEC.search(func_bodies.get(n, "")) for n in (func_name, func_name + "_compute_"))


temp = utils.tempdir()
lib.export_library(temp.relpath("graphlib.tar"))
remote.upload(temp.relpath("graphlib.tar"))
rlib = remote.load_module("graphlib.tar")

# Input: the tutorial's cat image, same preprocessing.
image = Image.open(join(TVM, "cat.png")).resize((224, 224))
image = np.array(image) - np.array([123.0, 117.0, 104.0])
image /= np.array([58.395, 57.12, 57.375])
image = image.transpose((2, 0, 1))[np.newaxis, :]
image = np.repeat(image, env.BATCH, axis=0)
synset = eval(open(join(TVM, "synset.txt")).read())

# End-to-end time with the normal graph executor (tutorial settings: number=4, repeat=3).
m = graph_executor.create(graph, rlib, ctx)
m.set_input(**params)
m.set_input("data", image)
tcost = m.module.time_evaluator("run", ctx, number=4, repeat=3)()
e2e_ms, e2e_std = tcost.mean * 1000, np.std(tcost.results) * 1000
out = m.get_output(0, tvm.nd.empty((env.BATCH, 1000), "float32", remote.cpu(0))).numpy()[0]
top5 = [synset[i] for i in np.argsort(out)[::-1][:5]]
print("End-to-end: %.2f ms (std %.2f)" % (e2e_ms, e2e_std))
print("Top-5:", top5)
del m

# Per-operator timing with the debug executor (per-op times measured on the board).
dm = debug_executor.create(graph, rlib, ctx, dump_root=temp.relpath("debug"))
dm.set_input(**params)
dm.set_input("data", image)
times = [float(t) for t in dm.run_individual(args.number, 1, 1)]
nodes = json.loads(graph)["nodes"]
rows = []
for i, (node, t) in enumerate(zip(nodes, times)):
    if node["op"] == "null":
        continue
    fname = node["attrs"]["func_name"]
    unit = "VTA" if (device == "vta" and uses_vta(fname)) else "ARM CPU"
    rows.append({"idx": i, "node": node["name"], "func": fname, "unit": unit, "time_ms": t * 1000})

total = sum(r["time_ms"] for r in rows)
by_unit = defaultdict(float)
for r in rows:
    by_unit[r["unit"]] += r["time_ms"]


def kind(f):
    f = f.replace("tvmgen_default_", "").replace("fused_", "")
    for k in ["layout_transform", "conv2d", "dense", "max_pool2d", "global_avg_pool2d", "softmax", "add",
              "cast", "multiply", "round", "clip", "right_shift"]:
        if f.startswith(k) or f.startswith("nn_" + k):
            return k
    return f.split("_")[0] if "_" in f else f


by_kind = defaultdict(float)
for r in rows:
    by_kind[(r["unit"], kind(r["func"]))] += r["time_ms"]

os.makedirs(join(PROJ, "logs"), exist_ok=True)
with open(join(PROJ, "logs", "profile_%s.csv" % tag), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["idx", "node", "func", "unit", "time_ms"])
    w.writeheader()
    w.writerows(rows)
summary = {
    "device": device, "bitstream": args.bitstream or ("pre-built" if device == "vta" else None),
    "end_to_end_ms": e2e_ms, "end_to_end_std_ms": e2e_std, "top5": top5,
    "per_op_sum_ms": total, "by_unit_ms": dict(by_unit), "n_ops": len(rows),
    "n_ops_by_unit": {u: sum(1 for r in rows if r["unit"] == u) for u in by_unit},
    "by_kind_ms": {"%s | %s" % k: v for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1])},
}
json.dump(summary, open(join(PROJ, "logs", "profile_%s.json" % tag), "w"), indent=2)

print("\nPer-op sum: %.2f ms over %d ops" % (total, len(rows)))
for u, v in sorted(by_unit.items(), key=lambda kv: -kv[1]):
    print("  %-8s %8.2f ms  (%5.1f%%)  %d ops" % (u, v, 100 * v / total, summary["n_ops_by_unit"][u]))
print("\nBy operator kind:")
for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1]):
    print("  %-8s %-20s %8.2f ms (%5.1f%%)" % (k[0], k[1], v, 100 * v / total))
print("\nTop 15 ops:")
for r in sorted(rows, key=lambda r: -r["time_ms"])[:15]:
    print("  %8.2f ms  %-8s %s" % (r["time_ms"], r["unit"], r["func"]))
