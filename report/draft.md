# Deploying the TVM-VTA Deep-Learning Accelerator on a PYNQ-Z2 FPGA

*EECE 451/573 Digital System Design II, Project Option 4. Draft, December 7, 2026. Authors: TBD.*

## Abstract

We deployed the Apache TVM v0.8.0 compiler stack and its Versatile Tensor Accelerator (VTA) on a PYNQ-Z2 board
(Zynq XC7Z020), with a Windows 11 + WSL2 Ubuntu 20.04 host. The full tutorial flow ran: VTA functional simulator,
board runtime, RPC, the pre-built 100 MHz bitstream, the VTA tutorials, end-to-end ResNet-18 ImageNet
classification and AutoTVM tuning. On the FPGA, all ten ResNet-18 conv2d workloads are correct and reach 8.2–45.6 GOPS,
against 0.76–1.05 GOPS on the board's ARM CPU. ResNet-18 classifies the test image as a tiger cat in 841 ms with VTA,
against 6666 ms CPU-only (7.9×). Auto-tuning with 1000 trials per task made individual layers up to 5× faster than a
50-trial run, yet end-to-end time did not change. A per-operator profile shows why: the first 7×7 convolution
runs in FP32 on the ARM CPU and takes 707 ms (84%), while all 19 VTA layers take 99 ms. One tutorial (blocked matrix
multiply) gives wrong results on the hardware but passes in simulation. Our own 142 MHz bitstream built with Vivado
2020.1 is TBD.

## 1. Introduction

Accelerators for deep learning need a compiler that maps networks onto their instructions. TVM [1] is an open
deep-learning compiler; VTA [2] is an open, parameterizable accelerator with a TVM back-end. It has a GEMM core
(16×16 int8 in the default configuration), a vector ALU, and decoupled load / compute / store modules synchronised
by dependency queues. Project Option 4 asks us to bring up the TVM-VTA flow on a PYNQ board, run the provided
examples and an end-to-end network, auto-tune it, and build our own VTA bitstream.

## 2. System setup

![System](figures/fig_architecture.png)

*Figure 1. Host and board. The host compiles and cross-compiles; the board runs the TVM runtime on the ARM and
VTA in the programmable logic.*

| Item | Value |
|---|---|
| Host | Windows 11, WSL2 Ubuntu 20.04, Python 3.8.10, LLVM 10.0.0 |
| TVM | v0.8.0; `USE_LLVM`, `USE_RPC`, `USE_GRAPH_EXECUTOR`, `USE_PROFILER`, `USE_VTA_FSIM` ON |
| Board | PYNQ-Z2, XC7Z020-1CLG400C, 2× Cortex-A9, 512 MB, PYNQ v2.5 image (Python 3.6) |
| VTA configuration | `pynq_sample.json`: 1×16×16 GEMM, int8 inputs/weights, int32 accumulators, buffers 2^15/2^15/2^18/2^17 B |
| Link | Ethernet, host 192.168.2.1 (WSL mirrored networking), board 192.168.2.99; RPC :9091, tracker :9190 |
| FPGA tools | Vivado / Vivado HLS 2020.1 in WSL (TBD: install and build in progress) |

The PYNQ-Z2 has the same Zynq part as the PYNQ-Z1 the tutorial targets, so VTA's `pynq` target, configuration and
pre-built bitstreams apply unchanged.

## 3. Method

![Workflow](figures/fig_workflow.png)

*Figure 2. Workflow.*

- **Ch 1–3, host.** Static link to the board; TVM v0.8.0 built with the options above.
- **Ch 4, environment.** Python packages pinned for TVM 0.8 on Python 3.8. Because non-interactive shells skip
  `~/.bashrc`, the environment lives in `~/vta_env.sh`.
- **Ch 5–6, simulator.** `TARGET=sim`; conv2d benchmark and vector add on the functional simulator.
- **Ch 7–8, board runtime.** Board clock set from the host (no NTP), source tree copied with `rsync`, and the
  tutorial's two-pass `make runtime vta -j2` (about 14 + 13 min).
- **Ch 9, RPC.** `start_rpc_server.sh` on the board. `cloudpickle` was missing and was installed from a wheel copied
  over from the host.
- **Ch 10, pre-built bitstream.** The host config is set to `pynq_sample.json` (sha256 checked against the board),
  then `test_program_rpc.py` and the conv2d benchmark.
- **Ch 11–15, tutorials and ResNet-18** on the FPGA.
- **Profiling.** `scripts/profile_resnet18.py` rebuilds ResNet-18 exactly as `deploy_classification.py` does and
  runs it with TVM's debug executor over RPC, so per-operator times are measured on the board. An operator counts as
  VTA if its compiled code issues VTA instructions (GEMM/ALU/load/store/sync), otherwise as ARM CPU. A CPU-only
  baseline uses the tutorial's `device="arm_cpu"` path (FP32, no VTA).
- **Ch 17, auto-tuning.** RPC tracker on the host, VTA RPC server as tracker worker on the board, random tuner.
  We ran 50 trials per task first, then 1000 trials per task.
- **Ch 16, own bitstream.** 142 MHz / 6 ns VTA from a staged copy of `vta-hw`, built with Vivado HLS + Vivado 2020.1
  (TBD).

## 4. Results

### 4.1 Checkpoints

| Ch | Checkpoint | Result |
|---|---|---|
| 4 | `import tvm, vta`: LLVM and RPC enabled | ✔ |
| 6 | Simulator: conv2d benchmark, vector add | ✔ 10/10 layers, `Successful vector add test!` |
| 8 | Board runtime two-pass build | ✔ second pass clean |
| 9 | `RPCServer: bind to 0.0.0.0:9091` | ✔ |
| 10 | Pre-built bitstream, conv2d on FPGA | ✔ 10/10 layers correct |
| 11 | Vector add | ✔ (4.5 s) |
| 12 | Matrix multiply | ✔ (3.6 s) |
| 13 | Blocked matrix multiply | ✘ on FPGA (43–45% of outputs wrong), ✔ in simulator |
| 14 | 2D convolution (virtual threads) | ✔ (5.4 s) |
| 15 | ResNet-18 classification | ✔ top-1 tiger cat, 835.74 ms |
| 16 | Own bitstream programs and runs | TBD |
| 17 | Tuning log produced | ✔ `vta.resnet18_v1.log`, 50 and 1000 trials |

### 4.2 Simulator vs FPGA, conv2d layers of ResNet-18

Simulator GOPS measure how fast the host simulates VTA, not hardware speed.

| Layer (H×W, Cin→Cout, kernel, stride) | Simulator VTA GOPS | FPGA VTA GOPS | FPGA ARM CPU GOPS |
|---|---|---|---|
| 56x56 64→64 k3 s1 | 3.72 | 38.41 | 1.03 |
| 56x56 64→128 k3 s2 | 3.88 | 36.58 | 1.01 |
| 56x56 64→128 k1 s2 | 3.53 | 8.23 | 0.82 |
| 28x28 128→128 k3 s1 | 3.77 | 42.97 | 1.05 |
| 28x28 128→256 k3 s2 | 3.69 | 41.36 | 1.01 |
| 28x28 128→256 k1 s2 | 3.70 | 11.31 | 0.85 |
| 14x14 256→256 k3 s1 | 3.84 | 45.62 | 1.01 |
| 14x14 256→512 k3 s2 | 3.85 | 28.16 | 0.85 |
| 14x14 256→512 k1 s2 | 3.59 | 11.13 | 0.76 |
| 7x7 512→512 k3 s1 | 3.65 | 30.98 | 0.85 |

![conv2d](figures/fig_conv2d_gops.png)

The 1×1 stride-2 layers reach only 8–11 GOPS. They do little arithmetic per byte loaded, so memory transfers
dominate.

### 4.3 ResNet-18: CPU-only vs VTA

| Configuration | End-to-end (ms) | Top-1 |
|---|---|---|
| ARM Cortex-A9 only, FP32 (`device=arm_cpu`) | 6665.62 (std 6.28) | tiger cat |
| VTA, pre-built 100 MHz bitstream (profiling run) | 841.35 (std 31.69) | tiger cat |
| VTA, `deploy_classification.py` (Ch 15) | 835.74 (std 27.25) | tiger cat |

VTA is **7.9×** faster end to end.

![ResNet](figures/fig_resnet_cpu_vs_vta.png)

### 4.4 Per-operator profile (VTA build)

| Part | Time (ms) | Share | Ops |
|---|---|---|---|
| First 7×7 conv (`fused_nn_conv2d_add_nn_relu`), FP32 on ARM | 707.50 | 83.9% | 1 |
| Other ARM ops (max_pool 10.22, cast 12.14, multiply/round/clip 7.42, dense 3.91, reshape 2.61, …) | 36.49 | 4.3% | 17 |
| 19 conv layers (with fused residual add, shift, clip) on VTA | 99.14 | 11.8% | 19 |
| **Sum of per-operator times** | **843.13** | | 37 |

In the CPU-only run, the same 19 convolutions take 5973 ms (about 60× slower than on VTA), and the first
convolution takes 683.21 ms. In both builds the first layer is FP32 on the ARM. The tutorial's quantization keeps it
in floating point (`skip_conv_layers=[0]`), and graph packing for VTA starts after it (`start_pack = nn.max_pool2d`), so it is never offloaded. With 3 input channels it would also need padding to VTA's 16-channel blocks.

![Profile](figures/fig_profile_breakdown.png)

### 4.5 100 MHz vs 142 MHz bitstream

| Bitstream | Clock | ResNet-18 (ms) | WNS (ns) | Resources |
|---|---|---|---|---|
| Pre-built (vta-distro 0.0.2) | 100 MHz | 835.74 | n/a | n/a |
| Ours, Vivado 2020.1 | 142 MHz | TBD | TBD | TBD |

Expected: only the ~99 ms VTA share scales with the clock, so the best case is about 99 × (1 − 100/142) ≈ 29 ms
saved (about 3.5% end to end), less where VTA is memory-bound.

### 4.6 Auto-tuning: 50 vs 1000 trials per task

| Task | 50 trials (best GFLOPS) | 1000 trials (best GFLOPS) | Gain |
|---|---|---|---|
| 1 | 21.95 | 31.18 (whole space, 576) | 1.4× |
| 2 | 19.08 | 28.51 (whole space, 480) | 1.5× |
| 3 | 10.88 | 11.64 (whole space, 480) | 1.1× |
| 4 | 27.47 | 45.88 | 1.7× |
| 5 | 31.27 | 42.53 | 1.4× |
| 6 | 6.85 | 12.11 | 1.8× |
| 7 | 31.70 | 44.12 | 1.4× |
| 8 | 7.73 | 38.50 | 5.0× |
| 9 | 2.86 | 10.19 | 3.6× |
| 10 | 32.96 | 40.14 | 1.2× |
| **ResNet-18 end to end** | **837.61 ms** | **840.25 ms** | none |

Tuning took about 84 minutes on one board for 1000 trials (about 5 minutes for 50). The end-to-end time is
unchanged because tuning only affects the VTA layers (99 ms of ~841 ms); the CPU-side first convolution dominates
(Section 4.4).

![Tuning](figures/fig_tuning.png)

## 5. Deviations from the tutorial and why

| Deviation | Why |
|---|---|
| No `nmcli`; Windows owns the NIC, WSL mirrored networking | WSL2 host instead of native Ubuntu |
| `~/vta_env.sh` instead of `~/.bashrc` exports | non-interactive shells return early from `.bashrc` |
| `rsync` instead of sshfs + clone | faster; the board has no internet |
| `cloudpickle` wheel installed on the board | the RPC server imports it; the board Python 3.6 lacked it |
| `make vta` relink on the board after the first `test_program_rpc.py` | the first `reconfig_runtime` overwrote `libvta.so` with a 13 KB JIT build without the v0.8 runtime (`vta/runtime/*.cc`); `device_api.ext_dev` was then missing, causing a `RecursionError` |
| VTA RPC server + `custom_addr` as tracker worker, SSH reverse tunnel | plain `tvm.exec.rpc_server` cannot program the FPGA; the Windows firewall blocked board→host 9190 |
| 50-trial run before the 1000-trial run | check the setup quickly before the long run |
| `pkg_config.py` patch for 142 MHz / 6 ns | TVM 0.8 hard-codes the pynq clock and ignores `HW_FREQ`/`HW_CLK_TARGET` |
| FCLK0 stays at 100 MHz | VTA's block design makes its clock with a clock wizard from the 100 MHz FCLK0 |
| Vivado 2020.1 in WSL, not 2025.1 on a VM | Vivado 2025.1 no longer has `vivado_hls`, which VTA 0.8's `hls.tcl` uses |
| Y2K22 patch (AMD AR 76960) | Vivado HLS 2020.1 IP export fails for dates after 2021 |

## 6. Known issue: blocked matrix multiply on hardware (Ch 13)

`matrix_multiply_opt.py` runs to completion on the FPGA, but 43–45% of the 1024 outputs differ from the NumPy
reference on every run. Hardware outputs include unsaturated values (e.g. 61, 83) where the reference saturates
to 0 or 127. The same script passes on the functional simulator. A parameterized copy (`scripts/mm_opt_sweep.py`)
fails for all sizes (256–1024) and block sizes (64–1024), including a single 256×256 block. So this is not
accumulation across blocks. The vector add, the GEMM-only matrix multiply, and the 2D convolution (which uses the
same shift/max/min ALU stages with virtual threads) all pass on the same bitstream, and so do all ten conv2d layers.
The same symptom is reported upstream with no fix [5]. We will retest it on our own bitstream (TBD).

## 7. AI usage

We used Claude Code, an AI coding assistant, in the WSL terminal. It ran the tutorial commands, kept the logs and
`PROGRESS.md`, diagnosed failures (the `libvta.so` JIT bug, the ignored 142 MHz field, the tracker firewall, the
profiler's VTA/CPU labelling), and wrote the helper scripts, figures and slides. We made the decisions that needed
judgement (trial counts, the `pkg_config.py` patch, the Vivado route), ran the steps that needed our credentials,
and checked the results. Every number in this report comes from the logs in our repository.

## 8. Conclusion

The TVM-VTA flow works on the PYNQ-Z2 with a WSL2 host. VTA runs ResNet-18 7.9× faster than the ARM CPU alone, and its
conv2d layers are 10–45× faster than on the CPU. Profiling changed our view of the system: once the 19 convolutions
are on VTA, the bottleneck is the first FP32 convolution on the CPU (84% of the time). That is why 1000-trial
auto-tuning, which made layers up to 5× faster, did not change end-to-end latency, and why a faster VTA clock can
help only a little. The next step would be to quantize the first layer or pad it to 16 channels so it also runs on
VTA. Our own 142 MHz bitstream: TBD.

## References

1. T. Chen et al., "TVM: An Automated End-to-End Optimizing Compiler for Deep Learning," *OSDI*, 2018.
2. T. Moreau et al., "A Hardware–Software Blueprint for Flexible Deep Learning Specialization," *IEEE Micro*, 2019.
3. Apache TVM v0.8.0 documentation, VTA install guide and tutorials, <https://tvm.apache.org/docs/v0.8.0/>.
4. AMD, Answer Record 76960, "Vivado HLS and Vitis HLS: Y2K22 bug in export_ip," <https://docs.amd.com/r/en-US/76960>.
5. TVM Discuss, "VTA tutorial: matrix multiplication," <https://discuss.tvm.apache.org/t/vta-tutorial-matrix-multiplication/7296>.
6. Course tutorial, *TVM_VTA_PYNQ_Z1_Complete_Tutorial_v2* (EECE 451/573).
