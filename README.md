# TVM-VTA on the PYNQ-Z2

EECE 451/573 Digital System Design II, Project Option 4.

We compile convolutional networks with **Apache TVM v0.8.0** and run them on the **VTA** deep-learning
accelerator in the FPGA of a **PYNQ-Z2** board. The work follows the course tutorial
(*TVM_VTA_PYNQ_Z1_Complete_Tutorial_v2*): simulator, board runtime, RPC, the pre-built bitstream, the VTA
tutorials, ResNet-18, auto-tuning, and our own VTA bitstream built with Vivado 2020.1.

This repo holds our scripts, logs, patches, figures, slides and report. It does **not** contain TVM. Use the
upstream release: <https://github.com/apache/tvm/tree/v0.8.0>.

## Results (all numbers from `logs/`)

| What | Result |
|---|---|
| VTA simulator (host) | 10/10 conv2d layers pass, `Successful vector add test!` |
| conv2d layers on the FPGA (pre-built 100 MHz) | 10/10 correct, **8.2–45.6 GOPS** on VTA vs 0.76–1.05 GOPS on the ARM CPU |
| Tutorials on hardware | vector add ✔, matrix multiply ✔, 2D convolution ✔, **blocked matrix multiply ✘** (wrong results on the FPGA, passes in the simulator; see Known issues) |
| ResNet-18 (ImageNet), `deploy_classification.py` | top-1 **tiger cat**, **835.74 ms** per image |
| ResNet-18, ARM CPU only (FP32) vs VTA | **6665.62 ms vs 841.35 ms → 7.9×** (`scripts/profile_resnet18.py`) |
| Where the VTA time goes (per-operator profile) | first 7×7 conv in FP32 on the ARM: **707.50 ms**; other ARM ops 36.5 ms; 19 conv layers on VTA: **99.14 ms** |
| Auto-tuning, best GFLOPS per conv task | 50 trials: 2.9–33.0 · 1000 trials: 10.2–45.9 (up to 5× per layer) |
| ResNet-18 after tuning | 837.61 ms (50 trials), 840.25 ms (1000 trials): unchanged, because the CPU-side first conv dominates |
| Own bitstream (Ch 16, Vivado 2020.1) | 142, 120 and stock 100 MHz builds missed timing; **100 MHz with a 6 ns HLS target met it (WNS +0.061 ns)**. On the board: Ch 11/12/14 pass, ResNet-18 **821.01 ms** (pre-built: 835.74 ms), same top-5. See `bitstreams/README.md` |

## Setup

| | Version |
|---|---|
| Host | Windows 11 + WSL2 **Ubuntu 20.04**, Python 3.8.10, LLVM 10.0.0 (apt) |
| TVM | v0.8.0 (recursive clone), `USE_LLVM`, `USE_RPC`, `USE_GRAPH_EXECUTOR`, `USE_PROFILER`, `USE_VTA_FSIM` ON |
| Board | **PYNQ-Z2** (XC7Z020-1CLG400C), PYNQ v2.5 image, Python 3.6. Same part as the PYNQ-Z1, so VTA's `pynq` target and bitstreams apply unchanged |
| Network | board 192.168.2.99, host 192.168.2.1 (Windows owns the NIC, WSL `networkingMode=mirrored`) |
| FPGA tools | Vivado / Vivado HLS **2020.1** (installed in WSL) |
| Python packages | `numpy<1.24 decorator attrs scipy<1.11 synr==0.5.0 tornado psutil xgboost==1.5.2 cloudpickle pytest<8 mxnet==1.9.1 requests matplotlib Pillow<7` |

## How to reproduce

Follow the tutorial chapter by chapter. Where we deviated, it is noted below.

1. **Host build (Ch 2–3).** `git clone --recursive --branch v0.8.0 https://github.com/apache/tvm ~/tvm`, enable the
   options above in `build/config.cmake`, then `cmake .. && make -j`.
2. **Environment (Ch 4).** Non-interactive shells skip `~/.bashrc`, so the exports live in `~/vta_env.sh`:
   ```bash
   export TVM_PATH=$HOME/tvm TVM_HOME=$HOME/tvm VTA_HW_PATH=$HOME/tvm/3rdparty/vta-hw
   export PYTHONPATH=$TVM_PATH/python:$TVM_PATH/vta/python:$PYTHONPATH LD_LIBRARY_PATH=$TVM_PATH/build:$LD_LIBRARY_PATH
   export VTA_RPC_HOST=192.168.2.99 VTA_RPC_PORT=9091 MPLBACKEND=Agg
   ```
3. **Simulator (Ch 5–6).** With `TARGET=sim`: `python3 vta/tests/python/integration/test_benchmark_topi_conv2d.py`
   and `python3 vta/tutorials/vta_get_started.py`.
4. **Board (Ch 7–8).** Set the board clock (it has no NTP), copy the tree with
   `rsync -a --exclude .git --exclude build ~/tvm/ pynq:/home/xilinx/tvm/`, then run
   `scripts/pynq_build_runtime.sh` on the board (the two-pass `make runtime vta`).
5. **RPC server (Ch 9).** On the board: `cd /home/xilinx/tvm && sudo ./apps/vta_rpc/start_rpc_server.sh`.
   The board needs `cloudpickle`. It has no internet, so copy a py3-none-any wheel over and `pip3 install --no-index`.
6. **Pre-built bitstream (Ch 10).** On the host, `cp 3rdparty/vta-hw/config/pynq_sample.json 3rdparty/vta-hw/config/vta_config.json`,
   then `python3 vta/tests/python/pynq/test_program_rpc.py` and `python3 vta/tests/python/integration/test_benchmark_topi_conv2d.py`.
   **If the first VTA run fails with `RecursionError` in `ext_dev_callback`:** the first `reconfig_runtime`
   replaced `build/libvta.so` with an incomplete JIT build. Run `make vta` in `/home/xilinx/tvm/build` and restart RPC
   (details in `PROGRESS.md`, Ch 10).
7. **Tutorials (Ch 11–15).** From `$TVM_PATH`: `vta/tutorials/vta_get_started.py`, `matrix_multiply.py`,
   `optimize/matrix_multiply_opt.py`, `optimize/convolution_opt.py`, `frontend/deploy_classification.py`.
8. **Profile.** `python3 scripts/profile_resnet18.py --device vta` and `--device arm_cpu` write `logs/profile_*.{csv,json}`.
9. **Auto-tuning (Ch 17).** Start the tracker on the host (`python3 -m tvm.exec.rpc_tracker --host=0.0.0.0 --port=9190`).
   Our Windows firewall blocked board→host 9190, so we used `ssh -N -R 9190:127.0.0.1:9190 pynq`, and on the board
   `scripts/start_vta_tracker_worker.sh` (VTA RPC server + `custom_addr`). Then
   `TVM_TRACKER_HOST=127.0.0.1 TVM_TRACKER_PORT=9190 TUNE_N_TRIAL=1000 python3 scripts/tune_relay_vta_short.py`.
10. **Own bitstream (Ch 16).** Copy `3rdparty/vta-hw` to a staging folder, apply
    `patches/ch16_pkg_config_100MHz_hls6ns.patch`, and run `STAGE=<folder> BITDIR=<name> scripts/ch16_build_bitstream.sh`
    (Vivado 2020.1; HLS runs under `faketime` for the Y2K22 bug). Then put the same config on host and board with
    `scripts/board_switch_config.sh`, and run `scripts/ch16_run_custom.sh /abs/path/vta.bit <tag>`.

**Demo:** `bash scripts/demo.sh` (see `VIDEO_SCRIPT.md`).
**Figures/slides:** `python3 scripts/make_figures.py && python3 scripts/make_slides.py`.

## Deviations from the tutorial

- **WSL networking:** Windows owns the Ethernet port with mirrored WSL networking, so the tutorial's `nmcli` steps don't apply.
- **Board copy:** `rsync` of the host tree instead of sshfs + clone.
- **Board runtime:** `cloudpickle` installed from a wheel; `libvta.so` relinked after the JIT-reconfig bug (Ch 10).
- **Auto-tuning worker:** VTA RPC server with `custom_addr` (`scripts/vta_tracker_worker.py`) instead of plain
  `tvm.exec.rpc_server`, which has no FPGA-programming hook. The tracker goes through an SSH reverse tunnel.
- **Auto-tuning budget:** a 50-trial run first, then the full 1000 trials per task.
- **Clock (Ch 16):** TVM 0.8's `pkg_config.py` hard-codes the pynq clock (100 MHz, 7 ns HLS target) and ignores
  `HW_FREQ`/`HW_CLK_TARGET` in `vta_config.json`, so clock changes need a patch. The tutorial's 142 MHz, then 120 MHz
  and even the stock 100 MHz / 7 ns settings missed timing with Vivado 2020.1 (chip 94 % BRAM, 100 % DSP); 100 MHz with
  a 6 ns HLS target met it. FCLK0 stays at 100 MHz; the design's clock wizard makes the VTA clock.
- **Y2K22:** AMD's patch zip was not available, so `make ip` ran under `faketime -f '@2021-12-31 12:00:00'`;
  HLS C simulation also needed `CPATH`/`LIBRARY_PATH` pointing at Ubuntu's multiarch folders.
- **Vivado:** 2020.1 installed in WSL; Vivado 2025.1 no longer has the `vivado_hls` flow that VTA 0.8 uses.

## Known issues

- **Blocked matrix multiply (Ch 13) on hardware:** 43–45% of outputs wrong on every run, for every size and
  blocking we tried. It passes in the simulator, and the other tutorials pass on the same bitstream. A TVM forum user
  reports the same problem with no fix: <https://discuss.tvm.apache.org/t/vta-tutorial-matrix-multiplication/7296>.

## Repo layout

```
PROGRESS.md          one row per chapter: status, evidence, timings, problems and fixes
VIDEO_SCRIPT.md      60–90 s demo script
logs/                full output of every checkpoint run, tuning logs, profiles
scripts/             helper, profiling, tuning, demo, figure and slide scripts
  win/               Windows packaging templates (unused in the end: the VM had only Vivado 2025.1)
patches/             pkg_config.py clock patches for the Ch 16 builds (100 MHz/6 ns is the one that met timing)
bitstreams/          timing and utilization reports of the four Ch 16 builds (the .bit files are not committed)
media/               demo recordings (asciinema casts, GIF, MP4)
report/figures/      figures made by scripts/make_figures.py
report/draft.md      report draft
slides/              presentation (made by scripts/make_slides.py)
```

## AI usage

We used Claude Code (an AI coding assistant) in the WSL terminal to run the tutorial's commands, keep the logs and
`PROGRESS.md`, diagnose failures (the `libvta.so` JIT bug, the 142 MHz config field, the tracker firewall) and write
the helper scripts, figures and slides. All measurements are from our own runs and are in `logs/`.

## License

MIT, see `LICENSE`. TVM itself is Apache-2.0 and is not included here.
