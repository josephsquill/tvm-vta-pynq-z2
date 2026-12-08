#!/bin/bash
# Ch 16: program a custom vta.bit (default: build 4, 100 MHz with a 6 ns HLS target) by absolute path, check FCLK0 on the board, then rerun Ch 11-15
# (tutorial copies with bitstream=None -> absolute path, as the PDF says), plus a 3x Ch 13 retest.
source ~/vta_env.sh   # before set -u (it expands unset variables)
set -u
BIT=$(readlink -f "${1:-$HOME/vta-project/bitstreams/vta_100MHz_hls6/vta.bit}")
TAG=${2:-custom}                      # log prefix: logs/ch16_<TAG>_*.log
LABEL=${RUN_LABEL:-}                  # e.g. "OUT OF SPEC (WNS -0.870 ns)", written at the top of every log
P=$HOME/vta-project; LOG=$P/logs; T=$P/scripts/ch16_custom_$TAG; mkdir -p $T
test -f "$BIT" || { echo "missing $BIT"; exit 1; }
[ -n "$LABEL" ] && echo "LABEL: $LABEL"
echo "bitstream: $BIT"; ls -l "$BIT"; sha256sum "$BIT"
for f in vta_get_started.py matrix_multiply.py optimize/matrix_multiply_opt.py optimize/convolution_opt.py frontend/deploy_classification.py; do
  sed "s|vta.program_fpga(remote, bitstream=None)|vta.program_fpga(remote, bitstream=\"$BIT\")|" $TVM_PATH/vta/tutorials/$f > $T/$(basename $f)
  grep -q "bitstream=\"$BIT\"" $T/$(basename $f) || { echo "substitution failed in $f"; exit 1; }
done
cd $TVM_PATH
{ [ -n "$LABEL" ] && echo "LABEL: $LABEL"; echo "bitstream: $BIT"; } > $LOG/ch16_program_$TAG.log
# 1. Program with the absolute path (PDF API), then read the PL clocks on the board.
python3 - "$BIT" <<'PY' 2>&1 | tee -a $LOG/ch16_program_$TAG.log
import sys, os, vta
from tvm import rpc
remote = rpc.connect(os.environ["VTA_RPC_HOST"], int(os.environ["VTA_RPC_PORT"]))
vta.reconfig_runtime(remote)
vta.program_fpga(remote, bitstream=sys.argv[1])
print("Programmed", sys.argv[1])
PY
ssh pynq 'grep "Program FPGA" /home/xilinx/rpc.log | tail -1; echo xilinx | sudo -S -H bash -c "export PYTHONPATH=/home/xilinx/pynq:\$PYTHONPATH; cd /tmp; python3 -c \"from pynq import Clocks; print(\\\"fclk0_mhz =\\\", Clocks.fclk0_mhz, \\\" fclk1_mhz =\\\", Clocks.fclk1_mhz)\""' 2>&1 | sed "s/^\[sudo\] password for xilinx: //" | tee -a $LOG/ch16_program_$TAG.log
# 2. Ch 11-15 on the custom bitstream.
run() { echo "== $1 =="; { [ -n "$LABEL" ] && echo "LABEL: $LABEL ($BIT)"; ( time python3 $T/$2 ); } > $LOG/ch16_${TAG}_$1.log 2>&1; echo "exit=$?"; grep -E "Successful|Mismatch|Error|inference|#[1-5]:|^real" $LOG/ch16_${TAG}_$1.log | tail -9; }
run ch11_get_started vta_get_started.py
run ch12_matrix_multiply matrix_multiply.py
for i in 1 2 3; do run ch13_matrix_multiply_opt_run$i matrix_multiply_opt.py; done
run ch14_convolution_opt convolution_opt.py
run ch15_deploy_classification deploy_classification.py
ssh pynq 'grep "Program FPGA" /home/xilinx/rpc.log | tail -3'
