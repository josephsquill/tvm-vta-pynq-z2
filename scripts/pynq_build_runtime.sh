#!/bin/sh
# Ch 8: two-pass PYNQ runtime build (run on the board). Logs to /home/xilinx/build_rt.log
cd /home/xilinx/tvm
mkdir -p build
cp -n cmake/config.cmake build/config.cmake
grep -q '^set(USE_VTA_FPGA ON)' build/config.cmake || echo 'set(USE_VTA_FPGA ON)' >> build/config.cmake
cp 3rdparty/vta-hw/config/pynq_sample.json 3rdparty/vta-hw/config/vta_config.json
cd build
cmake ..
echo "=== FIRST PASS $(date) ==="
make runtime vta -j2 || echo "=== FIRST PASS FAILED (continuing as the PDF says) ==="
echo "=== SECOND PASS $(date) ==="
make clean
if make runtime vta -j2; then
  echo "=== SECOND PASS OK $(date) ==="
else
  echo "=== SECOND PASS -j2 FAILED, retrying -j1 $(date) ==="
  make runtime vta -j1 && echo "=== SECOND PASS OK (-j1) $(date) ===" || echo "=== SECOND PASS FAILED $(date) ==="
fi
ls -l /home/xilinx/tvm/build/*.so
