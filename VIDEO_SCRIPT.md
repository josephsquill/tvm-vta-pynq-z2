# Demo video script (60–90 s)

## Recorded version (2026-12-07): `media/vta_demo.gif` (68.5 s), MP4 once ffmpeg is installed

Recorded unattended with `scripts/record_demo.sh`: asciinema, inside a tmux split with `scripts/demo.sh`
(recording mode: commands typed out, one green caption per step) on the left and
`ssh pynq tail -f /home/xilinx/rpc.log` on the right. Waits longer than 1 s are cut (`asciinema rec -i 1`;
applied when rendering). Each step's real time is shown in the pane title. Rendered with
`scripts/cast_to_video.py media/vta_demo.cast --until "Demo done" --hold 4 --gif media/vta_demo.gif --mp4 media/vta_demo.mp4`.
Results in this take: `Successful vector add test!`, `Successful 2D convolution test!`,
`Performed inference in 834.28ms`, top-1 tiger cat (#5 is weasel, so don't say "all cats").

Narration cues (video time):
| Time | On screen | Say |
|---|---|---|
| 0:00 | title line, step 1: board answers, `bind to 0.0.0.0:9091` | "This is our PYNQ-Z2. Its ARM core runs the TVM RPC server, and the host reaches it over Ethernet." |
| 0:17 | step 2: `Successful vector add test!`; right pane: `Program FPGA`, `load_module vadd.o` | "TVM compiles a vector add on the host, ships it to the board, and runs it on VTA in the FPGA." |
| 0:29 | step 3: `Successful 2D convolution test!` | "A full ResNet convolution layer on VTA's 16-by-16 GEMM core, tiled for its on-chip buffers." |
| 0:43 | step 4: ResNet-18 (host compile of ~20 s is cut) | "ResNet-18, quantized to 8 bits: 19 of 20 convolutions run on VTA." |
| 0:56 | `Performed inference in 834.28ms`, top-5 | "About 0.83 s per image, and the answer is tiger cat. Most of that time is the first convolution, which stays in float on the ARM CPU." |
| 1:05 | `Demo done.` (held 4 s) | — |

## Live version (presenter presses Enter)

Runs on the **pre-built 100 MHz bitstream**. Record the VS Code terminal (Ubuntu-20.04), optionally with a
second terminal showing the board log: `ssh pynq tail -f /home/xilinx/rpc.log`.

**Before recording**
- The RPC server is running on the board: `ssh pynq "grep -m1 'bind to' /home/xilinx/rpc.log"` prints
  `INFO:RPCServer:bind to 0.0.0.0:9091`. If not, start it (README, "RPC server").
- Nothing else is using the board (no tuning, profiling or test run).
- Do one dry run first, so the MXNet model and image are cached and every step is warm.

Start: `bash ~/vta-project/scripts/demo.sh`. It shows each command and waits for Enter.

| # | ~Time | Command (`demo.sh` runs it) | Expected output | Say |
|---|---|---|---|---|
| 1 | 10 s | `ssh pynq 'hostname; uname -m'` · `grep 'bind to' rpc.log` · `nc -vz 192.168.2.99 9091` | `pynq`, `armv7l`, `INFO:RPCServer:bind to 0.0.0.0:9091`, `succeeded!` | "This is our PYNQ-Z2. Its ARM core runs the TVM RPC server on port 9091, and the host reaches it over Ethernet." |
| 2 | 10 s | `python3 vta/tutorials/vta_get_started.py` | `Successful vector add test!` (about 4 s) | "TVM compiles a vector add, programs the FPGA and runs it on VTA. The result matches NumPy." |
| 3 | 10 s | `python3 vta/tutorials/optimize/convolution_opt.py` | `Successful 2D convolution test!` (about 6 s) | "Now a 2D convolution on VTA's 16-by-16 matrix unit, with virtual threads to hide memory latency. Also correct." |
| 4 | 30–45 s | `python3 -u vta/tutorials/frontend/deploy_classification.py` | `Reconfigured FPGA…`, `resnet18_v1 inference graph built in ~15–20s`, `Performed inference in ~836–841ms`, `#1: tiger cat`, `#2: Egyptian cat`, `#3: tabby, tabby cat` | "Finally ResNet-18: TVM quantizes it to 8 bits and packs it for VTA. The board needs about 0.84 seconds per image and finds the cat." |

**Trim point:** in step 4, cut the wait between `Reconfigured FPGA and RPC runtime` and
`inference graph built` (about 15–20 s of host compile with no output). Keep the line that follows it.

**Total:** about 60–75 s after trimming.

## Ch 16 clip (recorded 2026-12-07): `media/vta_ch16_clip.mp4` / `.gif` (19.4 s incl. 3 s hold)

Our own bitstream (build 4: Vivado 2020.1, 100 MHz VTA clock, 6 ns HLS target, timing met with WNS +0.061 ns).
Recorded with `DEMO_ARGS=--ch16-only TYPE_CMD=0.02 TYPE_CAP=0.045 scripts/record_demo.sh media/vta_ch16_clip.cast`
(`demo.sh --ch16-only`: programs `bitstreams/vta_100MHz_hls6/vta.bit` by absolute path and runs the vector add).

| Time | On screen | Say |
|---|---|---|
| 0:00 | header, typed command | "This is our own VTA bitstream, built with Vivado 2020.1 in WSL." |
| 0:08 | `Successful vector add test!`, `Program FPGA with vta.bit` (also in the board log on the right) | "The board loads it and the vector add passes. 142 and 120 MHz missed timing on this nearly full chip; 100 MHz with a tighter HLS target met it." |

ResNet-18 on this bitstream: 821.01 ms vs 835.74 ms pre-built (same clock, same top-5); results slide, not the clip.
