# Demo video script (60–90 s)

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

## Optional Ch 16 segment (about 15 s), record once the 142 MHz bitstream exists

`bash ~/vta-project/scripts/demo.sh --ch16` (or set `CH16_BIT=/absolute/path/vta.bit`), and keep only step 5:

| # | ~Time | Command | Expected output | Say |
|---|---|---|---|---|
| 5 | 15 s | vector add with `bitstream="/home/squill/vta-project/bitstreams/vta_142MHz/vta.bit"`, then `grep 'Program FPGA' rpc.log` | `Successful vector add test!`, `INFO:root:Program FPGA with vta.bit` | "This is our own VTA bitstream, built with Vivado 2020.1 at 142 MHz instead of 100. It programs and runs correctly." |

The ResNet-18 time on the 142 MHz bitstream goes on the results slide (TBD until measured), not in the video.
