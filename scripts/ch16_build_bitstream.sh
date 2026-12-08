#!/bin/bash
# Ch 16: build the 142 MHz VTA bitstream with Vivado 2020.1 in WSL Ubuntu-20.04.
# Source tree: the staged copy (pkg_config 142 MHz patch + 142 MHz vta_config.json), never ~/tvm.
# Y2K22: no AR 76960 zip available, so only the HLS step (make ip) runs under libfaketime with a
# clock that starts at 2021-12-31 and keeps running ("@" prefix); the Vivado step uses the real date.
# Run detached:  nohup scripts/ch16_build_bitstream.sh > logs/ch16_build_bitstream.log 2>&1 &
set -u
P=$HOME/vta-project
HW=$P/staging/${STAGE:-vta-hw-142}/vta-hw         # STAGE=vta-hw-120 for the 120 MHz build
OUT=$P/bitstreams/${BITDIR:-vta_142MHz}
unset VTA_HW_PATH TVM_PATH TVM_HOME          # the Makefile must use the staged tree only
export PATH=$P/staging/pybin:$PATH           # v0.8 Makefile calls a bare `python`
export LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8
# HLS csim uses its bundled GCC 4.6, which does not search Ubuntu's multiarch dirs
# (fatal error: sys/cdefs.h: No such file or directory). Point it at them.
export CPATH=/usr/include/x86_64-linux-gnu LIBRARY_PATH=/usr/lib/x86_64-linux-gnu
source $HOME/Xilinx/Vivado/2020.1/settings64.sh
cd $HW/hardware/xilinx || exit 1

CONF=$(python ../../config/vta_config.py --cfg-str)
echo "=== CONF=$CONF  FPGA_FREQ=$(python ../../config/vta_config.py --get-fpga-freq) MHz  FPGA_PER=$(python ../../config/vta_config.py --get-fpga-per) ns"
echo "=== vivado: $(vivado -version | head -1)"

echo "=== [1/2] make ip (HLS) under faketime, start $(date)"
SECONDS=0
faketime -f "@2021-12-31 12:00:00" make ip || { echo "=== make ip FAILED after ${SECONDS}s"; exit 1; }
echo "=== make ip done in ${SECONDS}s, $(date)"
IPZIP=$HW/build/hardware/xilinx/hls/$CONF/vta_compute/soln/impl/ip/xilinx_com_hls_compute_1_0.zip
ls -l --time-style=full-iso "$HW/build/hardware/xilinx/hls/$CONF"/*/soln/impl/ip/*.zip || { echo "=== IP zips missing"; exit 1; }

# The bitstream target depends on the IP zip; make sure plain make will not rerun HLS at the real date.
if make -n bit | grep -q vivado_hls; then echo "=== make bit would rerun HLS; aborting"; exit 1; fi

echo "=== [2/2] make bit (Vivado synth/impl/bitstream), start $(date)"
SECONDS=0
make bit || { echo "=== make bit FAILED after ${SECONDS}s"; exit 1; }
echo "=== make bit done in ${SECONDS}s, $(date)"

VD=$HW/build/hardware/xilinx/vivado/$CONF
mkdir -p $OUT
cp -v $VD/export/vta.bit $OUT/vta.bit
RPT=$(ls $VD/vta.runs/impl_1/*timing_summary_routed.rpt 2>/dev/null | head -1)
[ -n "$RPT" ] && cp -v "$RPT" $OUT/ && grep -A3 -m1 "WNS(ns)" "$RPT"
UT=$(ls $VD/vta.runs/impl_1/*utilization_placed.rpt 2>/dev/null | head -1)
[ -n "$UT" ] && cp -v "$UT" $OUT/
sha256sum $OUT/vta.bit
WNS=$(awk '/WNS\(ns\)/{getline; getline; print $1; exit}' "$RPT")
if awk -v w="$WNS" 'BEGIN{exit !(w >= 0)}'; then echo "=== BUILD OK, timing met (WNS $WNS ns)"
else echo "=== TIMING FAILED: WNS $WNS ns < 0 (bitstream written but out of spec)"; exit 2; fi
