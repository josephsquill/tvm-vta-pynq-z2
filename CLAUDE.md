# CLAUDE.md — TVM-VTA on PYNQ-Z2 (EECE 451/573 DSD II, Project Option 4)

You are Claude Code running in VS Code, connected to **WSL: Ubuntu-20.04**. Your job is to carry out
`TVM_VTA_PYNQ_Z1_Complete_Tutorial_v2.pdf` (in this folder) to the end. **Run every command yourself.**
The PDF is the source of truth for commands and checkpoints. This file records the student's actual
setup, the WSL-specific changes, known pitfalls and the working rules.

## Where we are (confirmed in an earlier session)
- **Chapters 1–3 are done.**
  - The board answers ping on 192.168.2.99 and SSH works.
  - `~/tvm` is a v0.8.0 recursive clone.
  - `build/config.cmake` has USE_LLVM, USE_RPC, USE_GRAPH_EXECUTOR, USE_PROFILER and USE_VTA_FSIM all ON.
  - `make` ended with `[100%] Built target tvm`.
- **Start here:** confirm that `~/tvm/build/libtvm.so` and `libtvm_runtime.so` exist, then continue with **Chapter 4**.
- **The deadline is 12/8/2026.** Deliverables are a PDF report, the code, a public GitHub repo and a video demo.
  Capture evidence as you go (see the working rules). Don't wait for an OK between chapters. Keep going and
  stop only at the points listed under "Stop and ask".

## The student's setup (differs from the PDF)
- **Distro.** The host is WSL **Ubuntu-20.04**, user `squill`, Python **3.8.10**, LLVM **10.0.0** from apt.
  A second distro, **Ubuntu-24.04** (user `jsqui`, used for NVIDIA Jetson work), is the WSL default.
  First thing: check that `lsb_release -rs` prints `20.04` and `whoami` prints `squill`. If either is wrong,
  stop and tell the student to reconnect VS Code to Ubuntu-20.04.
- **Board.** It is a **PYNQ-Z2** with the PYNQ-Z2 v2.5 image, not a Z1. It has the same XC7Z020-1CLG400C part,
  so the VTA `pynq` target, `pynq_sample.json`, the pre-built pynq bitstreams and the pynq hardware build all
  apply unchanged. Keep everything as `pynq`.
- **Networking (Windows 11, already working).**
  - Windows owns the Ethernet port with the static IP 192.168.2.1/24.
  - `%USERPROFILE%\.wslconfig` has `networkingMode=mirrored`, so WSL sees 192.168.2.1 directly.
    The tutorial's `nmcli` commands do **not** apply. Skip them.
  - `.wslconfig` also contains a JetPack `kernel=` line. **Never edit or replace `.wslconfig`.**
- **Firewall.** Inbound TCP 9190 (needed only in Ch 17) may not be allowed through the Windows/Hyper-V firewalls yet.
  See Ch 17.

## Fixed values
| Item | Value |
|---|---|
| Host TVM root | `/home/squill/tvm` (`$HOME/tvm`) |
| PYNQ TVM root | `/home/xilinx/tvm` |
| Host IP / PYNQ IP | 192.168.2.1 / 192.168.2.99 |
| RPC port / tracker port | 9091 / 9190 |
| PYNQ login | xilinx / xilinx (for sudo on the board, pipe the password into `sudo -S`; see "Exact commands") |
| This project folder | `~/vta-project` (logs, scripts, PROGRESS.md and the report material live here) |

## Working rules
1. **Environment in every shell.** Your Bash calls are non-interactive. Ubuntu's `~/.bashrc` returns early
   for non-interactive shells, so exports placed in it are invisible to you. Create `~/vta_env.sh`
   (contents below), start every command with `source ~/vta_env.sh`, and use that wherever the PDF says
   `source ~/.bashrc`. Also append `source ~/vta_env.sh` to the end of `~/.bashrc` for the student's own terminals.
2. **SSH alias.** If `ssh pynq hostname` fails, check `~/.ssh/config` and key auth.
   - If the key is missing, the student must run `ssh-copy-id xilinx@192.168.2.99` once and type the password.
   - Add `Host pynq / HostName 192.168.2.99 / User xilinx` to `~/.ssh/config` if it isn't there.
3. **Long jobs run detached.** This covers the PYNQ runtime build, any host rebuild, the Vivado install and
   bitstream, and auto-tuning. Start them with `nohup ... > ~/vta-project/logs/<step>.log 2>&1 &` (or a
   background shell), then poll with `tail`/`grep`. Never block a single foreground call for more than 10 minutes.
4. **Evidence.** Save the full output of every checkpoint run with
   `2>&1 | tee ~/vta-project/logs/chNN_<name>.log`. Keep `~/vta-project/PROGRESS.md` up to date with one row
   per chapter: status, the checkpoint line that proves it, timings, and any problem plus its fix.
   Back-fill rows for Ch 1–3 from the facts above.
5. **sudo on the host.** Test with `sudo -n true`. If that fails, you cannot type the password. Print the exact
   command block and ask the student to run it in the VS Code terminal, then continue.
6. **The board has no internet.** Everything it needs is copied from the host.
7. **RPC server hygiene.** Never use `pkill python` or `killall python`. Find the process that owns
   port 9091 with `sudo ss -ltnp | grep :9091`, confirm the PID with `ps`, then kill that PID (Ch 9).
8. **Patches.** Do not change TVM sources unless an error forces it. If you do, save the diff in
   `~/vta-project/patches/` and log it in PROGRESS.md.
9. **Headless plots.** Set `MPLBACKEND=Agg`. Otherwise `plt.show()` in Ch 15 can open a WSLg window
   and hang the run.

### Stop and ask
- Anything that needs the student's credentials (AMD/Xilinx account for Vivado, GitHub).
- Any Windows change (firewall rules, `.wslconfig`), or anything physical (power-cycling the board).
- Deleting anything outside `~/tvm/build`, `git push`, or making a repo public.
- Choosing the Ch 17 tuning trial count.

### `~/vta_env.sh`
```bash
export TVM_PATH=$HOME/tvm
export TVM_HOME=$TVM_PATH
export VTA_HW_PATH=$TVM_PATH/3rdparty/vta-hw
export PYTHONPATH=$TVM_PATH/python:$TVM_PATH/vta/python:${PYTHONPATH}
export LD_LIBRARY_PATH=$TVM_PATH/build:${LD_LIBRARY_PATH}
export PATH=$HOME/.local/bin:$PATH
export VTA_RPC_HOST=192.168.2.99
export VTA_RPC_PORT=9091
export MPLBACKEND=Agg
# Do NOT export TVM_TRACKER_HOST/PORT here. Ch 15 switches to tracker mode if they are set.
```

### Python packages (system python3 3.8.10, `pip3 install --user`)
These pins have worked together with TVM 0.8 on Python 3.8. Adjust only if pip refuses:
```bash
pip3 install --user "numpy<1.24" decorator attrs "scipy<1.11" synr==0.5.0 tornado psutil "xgboost==1.5.2" cloudpickle
pip3 install --user mxnet==1.9.1 requests matplotlib "Pillow<7"     # needed for Ch 15 and Ch 17
```
`import tvm` in 0.8.0 needs `synr`. `tvm.topi.testing` needs `scipy`. If `Pillow<7` won't build,
`sudo apt-get install -y libjpeg-dev zlib1g-dev` first.

## Chapter plan and checkpoints
| Ch | Do | Checkpoint |
|---|---|---|
| 1–3 | Done. Quick re-check: run the link checks under "Exact commands", and `ls -lh ~/tvm/build/libtvm*.so` | Ping and SSH work; both libraries exist |
| 4 | Write `~/vta_env.sh`, install the pip packages, then run the PDF's import check | LLVM True, RPC True, VTA target printed |
| 5 | `cp vta_config.json vta_config.sim.json` (in `3rdparty/vta-hw/config`) | Backup exists |
| 6 | `TARGET` is `sim`. Rerun `cmake .. && make -j2` (nothing should need rebuilding), then run `test_benchmark_topi_conv2d.py` and `vta_get_started.py` | `Successful vector add test!` |
| 7 | Set the board clock first (it has no NTP), then copy the source tree. Both commands are under "Exact commands". The PDF's sshfs + fresh clone also works in WSL2, just more slowly | `3rdparty/vta-hw` present on the board |
| 8 | On the board, run the PDF's two-pass build, `make runtime vta -j2`, **detached**, logging to `/home/xilinx/build_rt.log`. Fall back to `-j1`. Continue to the clean second pass even if the first pass fails | Second pass ends cleanly |
| 9 | Start the RPC server detached, from `/home/xilinx/tvm` (command under "Exact commands"). For the demo video, the student may prefer to run it in a visible terminal | `bind to 0.0.0.0:9091` in rpc.log, and `nc -vz 192.168.2.99 9091` from the host |
| 10 | Copy `pynq_sample.json` over the host's `vta_config.json`. The host and board sha256 hashes must match. Run `test_program_rpc.py`, then the conv2d benchmark. The pre-built bitstream downloads to the host from GitHub | Per-layer hardware timings |
| 11 | `vta/tutorials/vta_get_started.py` | `Successful vector add test!` |
| 12 | `vta/tutorials/matrix_multiply.py` | `Successful matrix multiply test!` |
| 13 | `vta/tutorials/optimize/matrix_multiply_opt.py` | `Successful blocked matrix multiply test!` |
| 14 | `vta/tutorials/optimize/convolution_opt.py` | `Successful 2D convolution test!` |
| 15 | `vta/tutorials/frontend/deploy_classification.py` | Top-5 includes a cat; record the inference time |
| 16 | Custom bitstream with Vivado 2020.1 (see below) | `export/vta.bit` programs, and an example passes on it |
| 17 | Auto-tuning (see below) | A `vta.resnet18_v1.log` tuning log is produced |

### Exact commands (kept out of the table so the pipes are literal)
```bash
# Ch 1: link checks
ip -4 addr | grep 192.168.2.1
ping -c 3 192.168.2.99
ssh pynq hostname

# Ch 7: set the board clock from the host, then copy the tree (tar over ssh if rsync is missing)
ssh pynq "echo xilinx | sudo -S date -u -s '$(date -u '+%Y-%m-%d %H:%M:%S')'"
rsync -a --exclude .git --exclude build ~/tvm/ pynq:/home/xilinx/tvm/

# Ch 9: start the RPC server detached, from /home/xilinx/tvm, logging to rpc.log
ssh pynq "cd /home/xilinx/tvm && echo xilinx | sudo -S sh -c 'nohup ./apps/vta_rpc/start_rpc_server.sh > /home/xilinx/rpc.log 2>&1 < /dev/null &'"
ssh pynq "grep -m1 'bind to' /home/xilinx/rpc.log"
```

- **Board power.** If the board is power-cycled, the RPC server is gone. Restart it (Ch 9) and re-run
  `test_program_rpc.py`.
- **Missing Python modules on the board.** If a board-side import fails in `rpc.log`, the board has no pip
  access. Download pure-Python wheels on the host, `scp` them over, and install them on the board with
  `pip3 install --no-index`.
- **Failed downloads.** If an external download 404s (the MXNet model zoo or the cat image in Ch 15,
  the bitstream in Ch 10), report it and ask before substituting anything.

### Chapter 16 — Vivado 2020.1 in WSL Ubuntu-20.04 (the project brief requires this step)
- **Installer.** The student must download the Linux installer with their AMD/Xilinx account. Ask them to put
  `Xilinx_Unified_2020.1_0602_1208_Lin64.bin` in `~/Downloads` (inside Ubuntu-20.04).
- **Credentials.** The `xsetup -b AuthTokenGen` step prompts for credentials that **the student types**.
- **Install location and size.** Install into `~/Xilinx` (the path the PDF expects) with only Vivado + Zynq-7000 selected.
  That is about 23 GB on the WSL virtual disk, which lives on C:. Check free space on C: and `df -h ~` first.
- **Libraries.** Vivado 2020.1 on 20.04 needs `libtinfo5` and `libncurses5` (both in apt) and an `en_US.UTF-8` locale.
- **Y2K22 patch.** Apply AMD's Y2K22 patch (Answer Record 76960, `y2k22_patch`) **before `make ip`.** Without it,
  HLS `export_design` fails on any date after 2021 with `ERROR: [IMPL 213-28] Failed to generate IP`.
- **Build.** Follow the PDF: set HW_FREQ 142 and HW_CLK_TARGET 6, then run `make ip MODE=sim`, `make ip`, and
  `make VTA_HW_COMP_THREADS=<cores>`, all detached. Use the same `vta_config.json` on the host and the board,
  rebuild the board runtime, restart RPC, and program with the **absolute** bitstream path.
- **Report data.** Compare the Ch 15 inference time with the pre-built bitstream's time.

### Chapter 17 — Auto-tuning
- **Setup.** Follow the PDF: restore `pynq_sample.json` on the host and the board, then rebuild the board runtime.
  Start the tracker on the host at `0.0.0.0:9190` and run the board worker with `--tracker=192.168.2.1:9190 --key=pynq`.
  The query should show `pynq 1 1 0`.
- **If the board can't reach the tracker.** Firewalls may block inbound 9190. Ask the student to run these
  in an **Administrator PowerShell**, then retry:
  ```powershell
  New-NetFirewallHyperVRule -Name VTA-Tracker -DisplayName "VTA tracker 9190" -Direction Inbound -VMCreatorId '{40E0AC32-46A5-438A-A0B2-2B479E8F2E90}' -Protocol TCP -LocalPorts 9190
  New-NetFirewallRule -DisplayName "VTA tracker 9190" -Direction Inbound -Protocol TCP -LocalPort 9190 -Action Allow
  ```
  The fallback needs no Windows change: open a reverse tunnel with `ssh -N -R 9190:127.0.0.1:9190 pynq`
  and run the worker with `--tracker=127.0.0.1:9190 --custom-addr=192.168.2.99`.
- **Trial count.** The full run (10 tasks × 1000 trials on one board) takes many hours. **Ask the student** before
  starting. Suggest a copy `tune_relay_vta_short.py` with `n_trial` around 50–100 for the deadline, and note
  the reduction in PROGRESS.md.

## After the tutorial
Keep `logs/`, `PROGRESS.md` and any helper scripts in this folder. They feed the report, the GitHub repo
and the demo video. Do not commit `~/tvm` itself; link to the upstream v0.8.0 tag instead. Ask before any push.
