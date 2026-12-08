#!/bin/bash
# 60-90 s demo for the video (pre-built 100 MHz bitstream). Pauses for Enter between steps.
# Before recording: RPC server running on the board (Ch 9), nothing else using the board.
# Tip: in a second terminal run   ssh pynq tail -f /home/xilinx/rpc.log   to show the board side live.
# Optional last step (--ch16): program our own bitstream (CH16_MHZ, default 100) and show it runs (~15 s).
source ~/vta_env.sh
cd "$TVM_PATH" || exit 1
BIT=${CH16_BIT:-$HOME/vta-project/bitstreams/vta_100MHz_hls6/vta.bit}   # build 4: 100 MHz, 6 ns HLS target

if pgrep -f "tune_relay|profile_resnet18|ch16_run_custom|test_benchmark_topi" >/dev/null; then
  echo "Another job is using the board (tuning/profiling/tests). Wait for it to finish."; exit 1
fi

REC=${DEMO_REC:-0}   # 1 = unattended recording (scripts/record_demo.sh): commands typed out, captions, no pauses
MODE=${1:-}   # (none) | --ch16 (steps 1-5) | --ch16-only (step 5 only: the ~15 s Ch 16 clip)
N=4; [ "$MODE" = "--ch16" ] && N=5

typeout() {  # typeout <text> <seconds per char>
  local s=$1 i
  for ((i = 0; i < ${#s}; i++)); do printf '%s' "${s:i:1}"; sleep "$2"; done; echo
}
title() { [ -n "${TMUX:-}" ] && tmux select-pane -t "$TMUX_PANE" -T "host (WSL2) · $1"; }

step() {  # step <title> <command> [caption]
  echo
  if [ "$REC" = 1 ]; then
    echo -e "\033[1m== $1\033[0m"
    printf '\033[1;34m$ '; typeout "$2" "${TYPE_CMD:-0.045}"; printf '\033[0m'
    local t0=$SECONDS lab="step ${1%% *}"
    [[ ${1%% *} == */* ]] || lab=${1%%:*}
    title "$lab running"
    eval "$2"
    title "$lab took $((SECONDS - t0)) s (real time)"
    [ -n "${3:-}" ] && { printf '\033[32m# '; typeout "$3" "${TYPE_CAP:-0.08}"; printf '\033[0m'; }
  else
    read -r -p "[Enter] $1 " _
    echo -e "\033[1;34m\$ $2\033[0m"
    eval "$2"
  fi
}

if [ "$REC" = 1 ]; then
  if [ "$MODE" = "--ch16-only" ]; then
    printf '\033[1m'; typeout "TVM v0.8 + VTA on a PYNQ-Z2 · Ch 16: our own VTA bitstream (Vivado 2020.1, ${CH16_MHZ:-100} MHz)" 0.03; printf '\033[0m'
  else
    printf '\033[1m'; typeout "TVM v0.8 + VTA on a PYNQ-Z2 · live demo · pre-built 100 MHz VTA bitstream" 0.03; printf '\033[0m'
  fi
  echo "(recording: waits over 1 s are cut; the pane title shows each step's real time)"
fi

if [ "$MODE" != "--ch16-only" ]; then
step "1/$N Board and RPC server" \
  "ssh pynq 'hostname; uname -m' && ssh pynq \"grep -m1 'bind to' /home/xilinx/rpc.log\" && nc -vz 192.168.2.99 9091" \
  "The PYNQ-Z2 (ARM) answers, and the VTA RPC server listens on port 9091."
step "2/$N Vector add on VTA (Ch 11)" \
  "python3 vta/tutorials/vta_get_started.py 2>&1 | grep -E 'Successful|Error'" \
  "Compiled on the host, run on the VTA in the FPGA, checked against NumPy."
step "3/$N 2D convolution on VTA (Ch 14)" \
  "python3 vta/tutorials/optimize/convolution_opt.py 2>&1 | grep -E 'Successful|Error'" \
  "A tiled ResNet conv layer on the VTA GEMM core: result matches the reference."
step "4/$N ResNet-18 on VTA (Ch 15)" \
  "python3 -u vta/tutorials/frontend/deploy_classification.py 2>&1 | grep --line-buffered -E 'Reconfigured|graph built|Performed inference|prediction|#[1-5]:'" \
  "Cat photo classified on the board. 19 of 20 convs run on VTA; the first FP32 conv on the ARM dominates."

fi

if [ "$MODE" = "--ch16" ] || [ "$MODE" = "--ch16-only" ]; then
  if [ ! -f "$BIT" ]; then echo "No custom bitstream at $BIT"; exit 1; fi
  T=$HOME/vta-project/scripts/ch16_custom; mkdir -p "$T"
  sed "s|vta.program_fpga(remote, bitstream=None)|vta.program_fpga(remote, bitstream=\"$BIT\")|" \
    vta/tutorials/vta_get_started.py > "$T/vta_get_started.py"
  S5="5/$N Our ${CH16_MHZ:-100} MHz bitstream (Ch 16)"; [ "$MODE" = "--ch16-only" ] && S5="Ch 16: program our own ${CH16_MHZ:-100} MHz bitstream, run the vector add"
  step "$S5" \
    "python3 $T/vta_get_started.py 2>&1 | grep -E 'Successful|Error' && ssh pynq \"grep 'Program FPGA' /home/xilinx/rpc.log | tail -1\"" \
    "${CH16_CAPTION:-Our own bitstream, built with Vivado 2020.1, programs and passes on the board.}"
  echo; echo "Note: the next run of a normal tutorial reloads the pre-built bitstream (bitstream=None)."
fi
echo; echo "Demo done."
