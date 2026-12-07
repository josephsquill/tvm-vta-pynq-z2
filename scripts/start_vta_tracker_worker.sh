#!/bin/bash
# Run on the board as root (like start_rpc_server.sh): VTA worker registered with the tracker via the reverse tunnel.
PROJROOT=/home/xilinx/tvm
export PYTHONPATH=${PYTHONPATH}:${PROJROOT}/python:${PROJROOT}/vta/python:/home/xilinx/pynq
export LD_LIBRARY_PATH=${PROJROOT}/build:${LD_LIBRARY_PATH}
cd ${PROJROOT}
exec python3 /home/xilinx/vta_tracker_worker.py --tracker=127.0.0.1:9190 --key=pynq --custom-addr=192.168.2.99
