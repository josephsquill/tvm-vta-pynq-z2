# Apache TVM + VTA on a PYNQ-Z2 FPGA

**EECE 573 Digital Systems Design II, Class Project Option 4**
Joseph Squillacioti · Instructor: Dr. Yukui Luo · December 16, 2026
**Final report:** [`report/Squillacioti_EECE573_TVM-VTA_Report.pdf`](report/Squillacioti_EECE573_TVM-VTA_Report.pdf) ·
**Slides:** [`presentation/`](presentation/) · **Demo videos:** [`media/vta_demo.mp4`](media/vta_demo.mp4), [`media/vta_ch16_clip.mp4`](media/vta_ch16_clip.mp4)

I brought up the complete **Apache TVM v0.8.0 + VTA** flow on a **PYNQ-Z2** (Zynq XC7Z020), ran every chapter of
the course tutorial (simulator, board runtime, RPC, pre-built bitstream, the VTA tutorials, ResNet-18, AutoTVM), and
generated **my own VTA bitstream with the Vivado 2020.1 HLS flow** (100 MHz, 6 ns HLS target, timing met).

---

## 1. What is in this repository

| Folder | Contents |
|---|---|
Clone it to **`~/vta-project`** on the host: the scripts expect that path
(`git clone https://github.com/josephsquill/tvm-vta-pynq-z2 ~/vta-project`).


| Path | What it is |
|---|---|
| `report/` | **Final report (PDF, two-column REVTeX)** and its LaTeX source in `report/latex/` (`pdflatex main.tex` twice; needs REVTeX 4.2) |
| `presentation/` | Final presentation (PDF); the videos are in `media/` |
| `scripts/run_tests.sh` | **One-command test runner**: simulator, or FPGA with the pre-built or a custom bitstream. Prints PASS/FAIL per test |
| `scripts/` | Board runtime build, RPC/tracker helpers, profiler, tuning script, Ch 16 staging/build/run scripts, demo and figure scripts (index in section 7) |
| `env/` | `vta_env.sh` (environment), `requirements-host.txt` (pinned Python packages), `ssh_config.example` |
| `patches/` | The `pkg_config.py` clock patches for the Ch 16 builds (`ch16_pkg_config_100MHz_hls6ns.patch` = the timing-clean build) |
| `bitstreams/` | Routed timing and utilisation reports of the four Vivado 2020.1 builds; `README.md` with the summary |
| `logs/` | The complete output of every checkpoint run: all numbers in the report come from these files |
| `PROGRESS.md` | One row per tutorial chapter: status, evidence, timings, problems and fixes |
| `media/` | Demo recordings (asciinema `.cast`, GIF, MP4) |
| `docs/AI_WORKFLOW_CLAUDE.md` | The instructions file used with the AI coding assistant (see "AI usage") |
| `scripts/archive/` | Superseded helpers (Windows-VM packaging, first-draft figure and slide generators), kept for completeness |

## 2. Results at a glance (from `logs/`)

| What | Result |
|---|---|
| VTA functional simulator | 10/10 conv2d layers and vector add pass |
| conv2d layers on the FPGA (pre-built 100 MHz) | 10/10 correct; **8.2–45.6 GOPS on VTA** vs 0.76–1.05 GOPS on the ARM CPU (best layer = 89 % of the 51.2 GOPS peak) |
| Tutorials on the FPGA | vector add ✔, matrix multiply ✔, 2D convolution ✔, ResNet-18 ✔, **blocked matrix multiply ✘** (known issue, see 6) |
| ResNet-18, VTA vs ARM CPU only | **841 ms vs 6666 ms → 7.9×**, top-1 *tiger cat* |
| Where the time goes (VTA build) | first 7×7 conv in FP32 on the ARM: **707.5 ms (84 %)**; 19 conv layers on VTA: 99.1 ms |
| AutoTVM, 1000 trials/layer | up to 5× vs 50 trials, only 0.6–24 % vs TVM's defaults; end to end unchanged (835.7 → 840.3 ms) |
| My bitstream (Vivado 2020.1) | 142, 120 and stock 100 MHz builds missed timing; **100 MHz + 6 ns HLS target: WNS +0.061 ns**; on the board 821 ms, same top-5 |

---

## 3. Quick start: run and test **without a board** (functional simulator)

Requirements: Ubuntu 20.04 (native or WSL2), Python 3.8, about 10 GB of disk. Building TVM takes 30–60 minutes.

```bash
# 3.1  Install the code package and the host prerequisites
git clone https://github.com/josephsquill/tvm-vta-pynq-z2 ~/vta-project
sudo apt-get update
sudo apt-get install -y python3 python3-dev python3-pip python3-setuptools gcc build-essential cmake \
     libtinfo-dev zlib1g-dev libedit-dev libxml2-dev llvm git rsync netcat-openbsd

# 3.2  Build TVM v0.8.0 with LLVM, RPC, graph executor, profiler and the VTA functional simulator (tutorial Ch 2-3)
git clone --recursive --branch v0.8.0 https://github.com/apache/tvm ~/tvm
cd ~/tvm && mkdir -p build && cp cmake/config.cmake build/
for o in LLVM RPC GRAPH_EXECUTOR PROFILER VTA_FSIM; do echo "set(USE_$o ON)" >> build/config.cmake; done
cd build && cmake .. && make -j"$(nproc)"

# 3.3  Environment and Python packages (tutorial Ch 4)
cp ~/vta-project/env/vta_env.sh ~/vta_env.sh && echo 'source ~/vta_env.sh' >> ~/.bashrc && source ~/vta_env.sh
pip3 install --user -r ~/vta-project/env/requirements-host.txt
python3 -c "import tvm, vta; print(tvm.__version__, tvm.runtime.enabled('llvm'), tvm.runtime.enabled('rpc'))"
#   expected: 0.8.0 True True  (or 1 1)

# 3.4  Test everything on the simulator (switches vta_config.json to TARGET=sim temporarily and restores it)
~/vta-project/scripts/run_tests.sh sim
```

Expected output (about 2 minutes):

```
conv2d_benchmark_10_layers         PASS
    10/10 VTA conv2d layers passed
ch11_vector_add                    PASS
ch12_matrix_multiply               PASS
ch13_blocked_matrix_multiply       PASS
ch14_2d_convolution                PASS
passed: 5   failed: 0   known issues: 0
```

Add `--resnet` to also classify the cat image with ResNet-18 on the simulator (slow: several minutes).
Simulator GOPS measure how fast the host runs the VTA model, not hardware speed.

`run_tests.sh` was added for this submission: it bundles the exact tutorial commands I ran chapter by chapter, and
the reference outputs of those runs are the files in `logs/` (e.g. `ch06_sim_conv2d.log`, `ch10_hw_conv2d.log`,
`ch15_deploy_classification.log`, `ch16_own100_*.log`). Each test can also be run by hand from `$TVM_PATH`, e.g.
`python3 vta/tutorials/vta_get_started.py` → `Successful vector add test!`.

---

## 4. Deploy to the PYNQ board and test on the FPGA

Hardware: PYNQ-Z1 or PYNQ-Z2 (same XC7Z020) with the **PYNQ v2.5** image on an 8 GB+ microSD card, 12 V supply,
direct Ethernet cable. Board address **192.168.2.99** (user/password `xilinx`/`xilinx`); host **192.168.2.1/24**.

```bash
# 4.1  Network (tutorial Ch 1). Native Ubuntu: give the wired interface 192.168.2.1/24 (nmcli, as in the tutorial).
#      Windows + WSL2 (my setup): set the static IP on the Windows Ethernet adapter and put
#      networkingMode=mirrored under [wsl2] in %USERPROFILE%\.wslconfig.
cat ~/vta-project/env/ssh_config.example >> ~/.ssh/config
ping -c 3 192.168.2.99 && ssh pynq hostname                 # expected: pynq

# 4.2  Set the board clock (no NTP) and copy the TVM tree to the board (Ch 7)
ssh pynq "echo xilinx | sudo -S date -u -s '$(date -u '+%Y-%m-%d %H:%M:%S')'"
rsync -a --exclude .git --exclude build ~/tvm/ pynq:/home/xilinx/tvm/
scp ~/vta-project/scripts/{pynq_build_runtime.sh,pynq_rebuild_runtime.sh,vta_tracker_worker.py,start_vta_tracker_worker.sh} pynq:/home/xilinx/

# 4.3  Build the TVM runtime + VTA driver on the board: the tutorial's two-pass build (Ch 8, ~30 min)
ssh pynq "sh /home/xilinx/pynq_build_runtime.sh > /home/xilinx/build_rt.log 2>&1; tail -3 /home/xilinx/build_rt.log"
#   expected: "=== SECOND PASS OK ..." and libtvm_runtime.so (1.5 MB) + libvta.so (94 KB)

# 4.4  The board's RPC server needs cloudpickle; the board has no internet, so copy a wheel over (Ch 9 fix)
pip3 download cloudpickle==2.2.1 --no-deps -d /tmp/board_wheels
scp /tmp/board_wheels/cloudpickle-2.2.1-py3-none-any.whl pynq:/home/xilinx/
ssh pynq "echo xilinx | sudo -S -H pip3 install --no-index /home/xilinx/cloudpickle-2.2.1-py3-none-any.whl"

# 4.5  Start the RPC server on the board (Ch 9). Keep it running (or start it detached, as below).
ssh pynq "cd /home/xilinx/tvm && echo xilinx | sudo -S sh -c 'nohup ./apps/vta_rpc/start_rpc_server.sh > /home/xilinx/rpc.log 2>&1 < /dev/null &'"
ssh pynq "grep -m1 'bind to' /home/xilinx/rpc.log"          # expected: INFO:RPCServer:bind to 0.0.0.0:9091

# 4.6  Point the host at the PYNQ target and program the pre-built bitstream (Ch 10)
cp $TVM_PATH/3rdparty/vta-hw/config/pynq_sample.json $TVM_PATH/3rdparty/vta-hw/config/vta_config.json
cd $TVM_PATH && python3 vta/tests/python/pynq/test_program_rpc.py
#   If the first VTA run later fails with "RecursionError ... ext_dev_callback", see Troubleshooting (section 6).

# 4.7  Test on the FPGA with TVM's pre-built 100 MHz bitstream (Ch 10-15)
~/vta-project/scripts/run_tests.sh fpga --resnet
```

Expected (about 3 minutes):

```
conv2d_benchmark_10_layers         PASS
    10/10 VTA conv2d layers passed
    VTA GOPS per layer: 38.4 36.6 8.2 43.0 41.4 11.3 45.6 28.2 11.1 31.0
ch11_vector_add                    PASS
ch12_matrix_multiply               PASS
ch13_blocked_matrix_multiply       FAIL (known issue: wrong on PYNQ with TVM 0.8, passes in sim; report Sec. 5.7)
ch14_2d_convolution                PASS
ch15_resnet18_classification       PASS
    Performed inference in ~835 ms (std ~27) for 1 samples   #1: tiger cat ... #5: weasel
passed: 5   failed: 0   known issues: 1
```

### 4.8 Test with my bitstream (Chapter 16)

My timing-clean bitstream uses the same VTA configuration as `pynq_sample.json`, so no configuration change is
needed: pass its absolute path and the runner uses tutorial copies with `bitstream=None` replaced by that path
(exactly what the tutorial's Ch 16 asks for). If `bitstreams/vta_100MHz_hls6/vta.bit` is not in your copy (bitstreams are not committed to git),
rebuild it with section 5 (the timing reports of all four builds are included).

```bash
~/vta-project/scripts/run_tests.sh fpga ~/vta-project/bitstreams/vta_100MHz_hls6/vta.bit --resnet
ssh pynq "grep 'Program FPGA' /home/xilinx/rpc.log | tail -1"    # expected: Program FPGA with vta.bit
```

Expected: the same PASS/FAIL pattern; ResNet-18 ≈ 821 ms, same top-5. (The script I used for the report,
`scripts/ch16_run_custom.sh <vta.bit> <tag>`, also reads FCLK0 on the board, which must be 100 MHz, and runs Ch 13 three times.)

---

## 5. Rebuild my VTA bitstream with the Vivado 2020.1 HLS flow (Chapter 16)

```bash
# 5.1  Vivado/Vivado HLS 2020.1 (WebPACK, Zynq-7000 only) installed in ~/Xilinx
#      (batch config: scripts/vivado2020.1_install_config.txt; the AMD account login is required for the download)
sudo apt-get install -y libtinfo5 libncurses5 faketime locales && sudo locale-gen en_US.UTF-8

# 5.2  Stage a copy of vta-hw and apply the clock patch (the live ~/tvm tree is never modified)
cd ~/vta-project
scripts/ch16_stage.sh vta-hw-100h6 patches/ch16_pkg_config_100MHz_hls6ns.patch
#   expected: config: pynq_1x16_i8w8a32_15_15_18_17   VTA clock: 100 MHz   HLS target: 6 ns

# 5.3  HLS (under faketime: Y2K22 workaround) + Vivado synthesis/implementation/bitstream: about 20 minutes
STAGE=vta-hw-100h6 BITDIR=vta_100MHz_hls6 scripts/ch16_build_bitstream.sh 2>&1 | tee logs/ch16_rebuild.log
#   expected last line: === BUILD OK, timing met (WNS 0.061 ns)   -> bitstreams/vta_100MHz_hls6/vta.bit
```

The other builds in the report: `scripts/ch16_stage.sh vta-hw-142 patches/ch16_pkg_config_142MHz.patch` (142 MHz),
`vta-hw-120` with the 120 MHz patch, and `vta-hw-100` with no patch (stock 100 MHz / 7 ns). All three miss timing.

---

## 6. Profiling, auto-tuning and troubleshooting

**Per-operator profile (my addition, section 5.4 of the report).**
`python3 scripts/profile_resnet18.py --device vta` and `--device arm_cpu` (CPU-only baseline) write
`logs/profile_{vta,arm_cpu}.{csv,json}`; `--bitstream /abs/vta.bit` profiles a custom bitstream.

**Auto-tuning (Ch 17).**
1. Host, terminal A: `python3 -m tvm.exec.rpc_tracker --host=0.0.0.0 --port=9190`.
2. Stop the standalone RPC server on the board.
3. If the board can reach the host's port 9190, use the tutorial's worker. Otherwise (my case: Windows firewall), open
   `ssh -N -R 9190:127.0.0.1:9190 pynq` on the host and run `sudo bash /home/xilinx/start_vta_tracker_worker.sh` on the board.
4. `python3 -m tvm.exec.query_rpc_tracker --host=127.0.0.1 --port=9190` must show `pynq 1 1 0`.
5. `cd $TVM_PATH && TVM_TRACKER_HOST=127.0.0.1 TVM_TRACKER_PORT=9190 TUNE_N_TRIAL=1000 python3 ~/vta-project/scripts/tune_relay_vta_short.py`.
   This takes about 84 minutes on one board; use `TUNE_N_TRIAL=50` for about 5 minutes.

**Report figures.**
`python3 scripts/make_report_figures.py --out report/latex/figures` regenerates every data figure
from `logs/` and `bitstreams/`; it needs only numpy and matplotlib.

| Symptom | Cause | Fix |
|---|---|---|
| First VTA run: `RecursionError` in `ext_dev_callback` | first `reconfig_runtime` replaced `libvta.so` with an incomplete 13 KB JIT build | stop RPC; on the board `cd /home/xilinx/tvm/build && make vta` (back to 94 KB); restart RPC |
| RPC server: `No module named 'cloudpickle'` | board has no internet | step 4.4 |
| Tutorials "pass" but use the wrong bitstream | every tutorial calls `program_fpga(remote, bitstream=None)` | `run_tests.sh fpga /abs/vta.bit`; check the board log line `Program FPGA with vta.bit` |
| HLS: `ERROR: [IMPL 213-28] Failed to generate IP` | Y2K22 date bug in Vivado HLS 2020.1 | `ch16_build_bitstream.sh` runs HLS under `faketime` (or apply AMD AR 76960) |
| HLS C-sim: `sys/cdefs.h: No such file` | bundled GCC misses Ubuntu's multi-arch headers | the build script sets `CPATH`/`LIBRARY_PATH` |
| "142 MHz" build comes out at 100 MHz | TVM 0.8 `pkg_config.py` ignores `HW_FREQ`/`HW_CLK_TARGET` | use the patches in `patches/` via `ch16_stage.sh` |
| AutoTVM worker never registers | firewall blocks board → host 9190 | SSH reverse tunnel + `start_vta_tracker_worker.sh` (section 6) |
| `ch13_blocked_matrix_multiply` fails on the FPGA | known TVM 0.8 issue on PYNQ (36–45 % wrong outputs with every bitstream; passes in sim) | documented in report section 5.7 and <https://discuss.tvm.apache.org/t/vta-tutorial-matrix-multiplication/7296> |

---

## 7. Script reference (`scripts/`)

| Script | Runs on | Purpose |
|---|---|---|
| `run_tests.sh` | host | Quick tests: `sim`, `fpga`, `fpga /abs/vta.bit`; `--resnet`, `--no-conv2d` |
| `pynq_build_runtime.sh` | board | Ch 8 two-pass runtime build (`make runtime vta`) |
| `pynq_rebuild_runtime.sh` | board | Incremental runtime rebuild after a config change |
| `board_switch_config.sh` | host | Put one `vta_config.json` on host and board consistently, rebuild the board runtime, restart RPC |
| `ch16_stage.sh` | host | Stage `vta-hw` and apply a clock patch for a bitstream build |
| `ch16_build_bitstream.sh` | host | `make ip` (HLS, under faketime) + `make bit` (Vivado); copies `vta.bit` and reports, checks WNS |
| `ch16_run_custom.sh` | host | Program a custom `vta.bit`, read FCLK0, rerun Ch 11–15 (Ch 13 ×3) with logs |
| `profile_resnet18.py` | host | Per-operator profile on the board (`debug_executor`), VTA vs ARM CPU split, CPU-only baseline |
| `tune_relay_vta_short.py` | host | Tutorial's Ch 17 tuning script, `n_trial` from `TUNE_N_TRIAL` |
| `vta_tracker_worker.py`, `start_vta_tracker_worker.sh` | board | VTA RPC worker for the tracker with `custom_addr` (SSH-tunnel setup) |
| `mm_opt_sweep.py` | host | Parameterised copy of the Ch 13 tutorial used to sweep sizes and block sizes |
| `demo.sh`, `record_demo.sh`, `cast_to_video.py` | host | The demo video: run, record (asciinema + tmux), render to MP4/GIF |
| `make_report_figures.py` | host | Report figures from the logs |
| `vivado2020.1_install_config.txt` | host | Batch install config for Vivado 2020.1 (WebPACK, Zynq-7000) |

## AI usage

I used Claude Code (Anthropic), an AI coding assistant, in the WSL terminal to run the tutorial's commands at my
direction, keep the logs and `PROGRESS.md`, diagnose failures and write the helper scripts, figures and slides; I
also used Claude to help draft and typeset the report. `docs/AI_WORKFLOW_CLAUDE.md` is the instruction file it
worked from. I made the decisions, entered all credentials myself and checked the results. All measurements are from
my own runs on my board and are in `logs/`.

## License

My code: MIT (`LICENSE`). Apache TVM is Apache-2.0 and is not included (use the upstream v0.8.0 release);
`scripts/tune_relay_vta_short.py` is the TVM tutorial script with a small change and keeps its Apache-2.0 header.
