#!/bin/bash
# Ch 16: make a staged copy of TVM's vta-hw tree for one bitstream build and apply a pkg_config.py clock patch.
# The live ~/tvm tree is never modified.
#
#   scripts/ch16_stage.sh <stage-name> [patch]
#   e.g. scripts/ch16_stage.sh vta-hw-100h6 patches/ch16_pkg_config_100MHz_hls6ns.patch   # build 4 (timing met)
#        scripts/ch16_stage.sh vta-hw-100                                                  # stock 100 MHz / 7 ns
# then:  STAGE=vta-hw-100h6 BITDIR=vta_100MHz_hls6 scripts/ch16_build_bitstream.sh
#
# Creates staging/<stage-name>/vta-hw (a copy of $TVM_PATH/3rdparty/vta-hw without build/, with
# config/vta_config.json = pynq_sample.json) and staging/pybin/python -> python3 (the v0.8 Makefile calls `python`).

[ -f ~/vta_env.sh ] && source ~/vta_env.sh   # before set -u
set -eu
P=$(cd "$(dirname "$0")/.." && pwd)
NAME=${1:?usage: $0 <stage-name> [patch]}
PATCH=${2:-}
: "${TVM_PATH:?TVM_PATH is not set (source ~/vta_env.sh)}"
SRC=$TVM_PATH/3rdparty/vta-hw
DST=$P/staging/$NAME/vta-hw
[ -d "$SRC/config" ] || { echo "no vta-hw tree at $SRC"; exit 1; }
[ -e "$DST" ] && { echo "$DST exists; remove it or pick another stage name"; exit 1; }

mkdir -p "$DST" "$P/staging/pybin"
ln -sf "$(command -v python3)" "$P/staging/pybin/python"
if command -v rsync >/dev/null; then rsync -a --exclude build "$SRC/" "$DST/"
else (cd "$SRC" && tar cf - --exclude=./build .) | (cd "$DST" && tar xf -); fi
cp "$SRC/config/pynq_sample.json" "$DST/config/vta_config.json"

if [ -n "$PATCH" ]; then
  PATCH=$(readlink -f "$PATCH")
  # The patches are relative to the TVM root (a/3rdparty/vta-hw/config/pkg_config.py): strip 3 components.
  patch -p3 -d "$DST" < "$PATCH"
fi
cd "$DST/hardware/xilinx"
echo "staged $DST"
echo "config: $(python3 ../../config/vta_config.py --cfg-str)   VTA clock: $(python3 ../../config/vta_config.py --get-fpga-freq) MHz   HLS target: $(python3 ../../config/vta_config.py --get-fpga-per) ns"
