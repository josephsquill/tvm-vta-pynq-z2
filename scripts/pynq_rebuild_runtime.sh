#!/bin/sh
# Rebuild the PYNQ runtime after a vta_config.json change (incremental; clean two-pass fallback).
cd /home/xilinx/tvm/build || exit 1
echo "=== REBUILD START $(date) ==="
if cmake .. && make runtime vta -j2; then
  echo "=== REBUILD OK $(date) ==="
else
  echo "=== INCREMENTAL FAILED, clean rebuild $(date) ==="
  make clean
  if make runtime vta -j2 || make runtime vta -j1; then echo "=== REBUILD OK (clean) $(date) ==="; else echo "=== REBUILD FAILED $(date) ==="; fi
fi
ls -l /home/xilinx/tvm/build/libvta.so /home/xilinx/tvm/build/libtvm_runtime.so
nm -D /home/xilinx/tvm/build/libvta.so | grep -c " T "
