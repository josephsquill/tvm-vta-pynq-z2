#!/bin/bash
# Ch 16 on the Vivado 2020.1 VM: build the 142 MHz / 6 ns VTA bitstream from vta-hw-142.tgz.
# Usage:  XILINX_ROOT=/tools/Xilinx bash vm_build_bitstream.sh      (XILINX_ROOT = folder containing Vivado/2020.1)
set -e
: "${XILINX_ROOT:?set XILINX_ROOT to the folder that contains Vivado/2020.1}"
BUILD=$(cd "$(dirname "$0")" && pwd)
source "$XILINX_ROOT/Vivado/2020.1/settings64.sh"
unset VTA_HW_PATH TVM_PATH
# The VTA Makefile calls a bare 'python'; make sure it is Python 3.
if ! python -c 'import sys; sys.exit(sys.version_info[0] != 3)' 2>/dev/null; then
  mkdir -p "$BUILD/pybin" && ln -sf "$(command -v python3)" "$BUILD/pybin/python"; export PATH="$BUILD/pybin:$PATH"
fi
python --version; command -v vivado vivado_hls; vivado -version | head -1
echo "expected config sha256: f76dc6384b01ace55f4b37bf3423df9a0d1160b06ade1e7f021fe9cd87febddf"; sha256sum "$BUILD/vta-hw/config/vta_config.json"
cd "$BUILD/vta-hw/hardware/xilinx"
python ../../config/vta_config.py --cfg-str            # expect pynq_1x16_i8w8a32_15_15_18_17
make ip MODE=sim 2>&1 | tee "$BUILD/make_ip_sim.log"   # MODE is ignored by v0.8's Makefile: this runs C-sim + HLS
make ip          2>&1 | tee "$BUILD/make_ip.log"       # expect "Nothing to be done" if the line above succeeded
make             2>&1 | tee "$BUILD/make_bit.log"      # Vivado synth/impl/bitstream (vivado.tcl uses 8 jobs)
find "$BUILD/vta-hw/build/hardware/xilinx/vivado" -path '*/export/vta.bit' -print
