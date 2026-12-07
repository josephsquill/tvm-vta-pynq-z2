#!/bin/bash
# 60-90 s demo for the video (pre-built 100 MHz bitstream). Pauses for Enter between steps.
# Before recording: RPC server running on the board (Ch 9), nothing else using the board.
# Tip: in a second terminal run   ssh pynq tail -f /home/xilinx/rpc.log   to show the board side live.
# Optional last step (--ch16): program our 142 MHz bitstream and show it runs (~15 s).
source ~/vta_env.sh
cd "$TVM_PATH" || exit 1
BIT=${CH16_BIT:-$HOME/vta-project/bitstreams/vta_142MHz/vta.bit}

if pgrep -f "tune_relay|profile_resnet18|ch16_run_custom|test_benchmark_topi" >/dev/null; then
  echo "Another job is using the board (tuning/profiling/tests). Wait for it to finish."; exit 1
fi

step() {  # step <title> <command>
  echo
  read -r -p "[Enter] $1 " _
  echo -e "\033[1;34m\$ $2\033[0m"
  eval "$2"
}

step "1/5 Board and RPC server" \
  "ssh pynq 'hostname; uname -m' && ssh pynq \"grep -m1 'bind to' /home/xilinx/rpc.log\" && nc -vz 192.168.2.99 9091"
step "2/5 Vector add on VTA (Ch 11)" \
  "python3 vta/tutorials/vta_get_started.py 2>&1 | grep -E 'Successful|Error'"
step "3/5 2D convolution on VTA (Ch 14)" \
  "python3 vta/tutorials/optimize/convolution_opt.py 2>&1 | grep -E 'Successful|Error'"
step "4/5 ResNet-18 on VTA (Ch 15)" \
  "python3 -u vta/tutorials/frontend/deploy_classification.py 2>&1 | grep --line-buffered -E 'Reconfigured|graph built|Performed inference|prediction|#[1-5]:'"

if [ "${1:-}" = "--ch16" ]; then
  if [ ! -f "$BIT" ]; then echo "No custom bitstream at $BIT"; exit 1; fi
  T=$HOME/vta-project/scripts/ch16_custom; mkdir -p "$T"
  sed "s|vta.program_fpga(remote, bitstream=None)|vta.program_fpga(remote, bitstream=\"$BIT\")|" \
    vta/tutorials/vta_get_started.py > "$T/vta_get_started.py"
  step "5/5 Our 142 MHz bitstream (Ch 16)" \
    "python3 $T/vta_get_started.py && ssh pynq \"grep 'Program FPGA' /home/xilinx/rpc.log | tail -1\""
  echo; echo "Note: the next run of a normal tutorial reloads the pre-built bitstream (bitstream=None)."
fi
echo; echo "Demo done."
