#!/bin/bash
# Put one VTA config on host and board consistently, rebuild the board runtime, restart the RPC server.
#   scripts/board_switch_config.sh <host_vta_config.json> <tag>
# The board gets the host's *expanded* config (PkgConfig(cfg).cfg_json): the RPC server's reconfig_runtime
# compares the host-sent expanded config with the board file and JIT-rebuilds libvta.so on any difference
# (which breaks libvta, see Ch 10). RPC hygiene: the server is stopped by the PID that owns :9091 only.
source ~/vta_env.sh   # before set -u (it expands unset variables)
set -u
SRC=$(readlink -f "$1"); TAG=$2
P=$HOME/vta-project; LOG=$P/logs/ch16_switch_config_$TAG.log
HCFG=$TVM_PATH/3rdparty/vta-hw/config/vta_config.json
BCFG=/home/xilinx/tvm/3rdparty/vta-hw/config/vta_config.json
exec > >(tee "$LOG") 2>&1
echo "=== switch to $SRC ($TAG) $(date)"
pgrep -f "^python3? .*(tune_relay|profile_resnet18|test_benchmark_topi|vta/tutorials|ch16_custom)" >/dev/null && { echo "board busy: a VTA job is running"; exit 1; }

# 1. Host config and the expanded board config generated from it.
cp "$SRC" "$HCFG"
EXP=$(mktemp); python3 - "$HCFG" "$EXP" <<'PY'
import json, sys
sys.path.insert(0, sys.argv[1].rsplit("/", 1)[0])
from pkg_config import PkgConfig
pkg = PkgConfig(json.load(open(sys.argv[1])))
open(sys.argv[2], "w").write(pkg.cfg_json)
print("host fpga_freq/per from pkg_config:", pkg.fpga_freq, pkg.fpga_per, " HW_FREQ in json:", pkg.cfg_dict.get("HW_FREQ"))
PY
scp -q "$EXP" pynq:$BCFG || exit 1
scp -q pynq:$BCFG "$EXP.back"
python3 - "$HCFG" "$EXP.back" <<'PY' || exit 1
import json, sys
sys.path.insert(0, sys.argv[1].rsplit("/", 1)[0])
from pkg_config import PkgConfig
host = PkgConfig(json.load(open(sys.argv[1]))); board = json.load(open(sys.argv[2]))
ok = host.same_config(board) and PkgConfig(dict(board)).same_config(json.loads(host.cfg_json))
print("host/board same_config:", ok); sys.exit(0 if ok else 1)
PY
echo "host  sha256 $(sha256sum < "$HCFG" | cut -c1-16)  (as given)"
echo "board sha256 $(sha256sum < "$EXP.back" | cut -c1-16)  (expanded)"
rm -f "$EXP" "$EXP.back"

# 2. Stop the RPC server: the PID that owns :9091, confirmed with ps.
ssh pynq "cp /home/xilinx/rpc.log /home/xilinx/rpc_before_$TAG.log 2>/dev/null"
PIDS=$(ssh pynq "echo xilinx | sudo -S ss -ltnp 2>/dev/null | grep ':9091 '" | grep -o 'pid=[0-9]*' | cut -d= -f2 | sort -u)
# The listener is a tvm.exec.popen_worker whose parent is `python3 -m vta.exec.rpc_server`
# (started by apps/vta_rpc/start_rpc_server.sh). Confirm both with ps, then stop the listener and its parent.
for pid in $PIDS; do
  ME=$(ssh pynq "ps -o ppid=,cmd= -p $pid"); echo "port owner $pid: $ME"
  PP=$(echo "$ME" | awk '{print $1}')
  PCMD=$(ssh pynq "ps -o cmd= -p $PP"); echo "parent $PP: $PCMD"
  if echo "$ME" | grep -q "vta.exec.rpc_server"; then KILL="$pid"
  elif echo "$ME" | grep -q "tvm.exec.popen_worker" && echo "$PCMD" | grep -q "vta.exec.rpc_server"; then KILL="$pid $PP"
  else echo "PID $pid is not the VTA RPC server; not killing"; exit 1; fi
  ssh pynq "echo xilinx | sudo -S kill $KILL" 2>/dev/null; echo "stopped RPC PIDs $KILL"
done
sleep 2
ssh pynq "echo xilinx | sudo -S ss -ltnp 2>/dev/null | grep ':9091 '" && { echo ":9091 still in use"; exit 1; }

# 3. Rebuild the board runtime.
ssh pynq "sh /home/xilinx/pynq_rebuild_runtime.sh > /home/xilinx/rebuild_rt_$TAG.log 2>&1; tail -4 /home/xilinx/rebuild_rt_$TAG.log"
ssh pynq "grep -q 'REBUILD OK' /home/xilinx/rebuild_rt_$TAG.log" || { echo "board runtime rebuild FAILED"; exit 1; }

# 4. Restart the RPC server (CLAUDE.md, Ch 9) and check it.
ssh pynq "cd /home/xilinx/tvm && echo xilinx | sudo -S sh -c 'nohup ./apps/vta_rpc/start_rpc_server.sh > /home/xilinx/rpc.log 2>&1 < /dev/null &'" 2>/dev/null
for i in $(seq 30); do ssh pynq "grep -m1 'bind to' /home/xilinx/rpc.log" 2>/dev/null && break; sleep 2; done
nc -vz 192.168.2.99 9091 || exit 1
echo "=== switch OK ($TAG) $(date)"
