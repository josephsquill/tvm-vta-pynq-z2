#!/bin/bash
# Ch 16: program the custom 142 MHz vta.bit by absolute path, check FCLK0 on the board, then rerun Ch 11-15
# (tutorial copies with bitstream=None -> absolute path, as the PDF says), plus a 3x Ch 13 retest.
set -u
source ~/vta_env.sh
BIT=$(readlink -f "${1:-$HOME/vta-project/bitstreams/vta_142MHz/vta.bit}")
P=$HOME/vta-project; LOG=$P/logs; T=$P/scripts/ch16_custom; mkdir -p $T
test -f "$BIT" || { echo "missing $BIT"; exit 1; }
echo "bitstream: $BIT"; ls -l "$BIT"; sha256sum "$BIT"
for f in vta_get_started.py matrix_multiply.py optimize/matrix_multiply_opt.py optimize/convolution_opt.py frontend/deploy_classification.py; do
  sed "s|vta.program_fpga(remote, bitstream=None)|vta.program_fpga(remote, bitstream=\"$BIT\")|" $TVM_PATH/vta/tutorials/$f > $T/$(basename $f)
  grep -q "bitstream=\"$BIT\"" $T/$(basename $f) || { echo "substitution failed in $f"; exit 1; }
done
cd $TVM_PATH
# 1. Program with the absolute path (PDF API), then read the PL clocks on the board.
python3 - "$BIT" <<'PY' 2>&1 | tee $LOG/ch16_program_custom.log
import sys, os, vta
from tvm import rpc
remote = rpc.connect(os.environ["VTA_RPC_HOST"], int(os.environ["VTA_RPC_PORT"]))
vta.reconfig_runtime(remote)
vta.program_fpga(remote, bitstream=sys.argv[1])
print("Programmed", sys.argv[1])
PY
ssh pynq 'grep "Program FPGA" /home/xilinx/rpc.log | tail -1; echo xilinx | sudo -S -H bash -c "export PYTHONPATH=/home/xilinx/pynq:\$PYTHONPATH; cd /tmp; python3 -c \"from pynq import Clocks; print(\\\"fclk0_mhz =\\\", Clocks.fclk0_mhz, \\\" fclk1_mhz =\\\", Clocks.fclk1_mhz)\""' 2>&1 | grep -v "^\[sudo\]" | tee -a $LOG/ch16_program_custom.log
# 2. Ch 11-15 on the custom bitstream.
run() { echo "== $1 =="; ( time python3 $T/$2 ) > $LOG/ch16_custom_$1.log 2>&1; echo "exit=$?"; grep -E "Successful|Mismatched|Error|inference|#[1-5]:|^real" $LOG/ch16_custom_$1.log | tail -9; }
run ch11_get_started vta_get_started.py
run ch12_matrix_multiply matrix_multiply.py
for i in 1 2 3; do run ch13_matrix_multiply_opt_run$i matrix_multiply_opt.py; done
run ch14_convolution_opt convolution_opt.py
run ch15_deploy_classification deploy_classification.py
ssh pynq 'grep "Program FPGA" /home/xilinx/rpc.log | tail -3'
