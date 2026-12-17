#!/bin/bash
# Quick test runner for the TVM v0.8.0 + VTA flow. Prints PASS/FAIL per test and keeps full logs.
#
#   scripts/run_tests.sh sim                          # VTA functional simulator on the host (no board needed)
#   scripts/run_tests.sh fpga                         # PYNQ board, TVM's pre-built 100 MHz bitstream
#   scripts/run_tests.sh fpga /abs/path/vta.bit       # PYNQ board, a custom bitstream
#                                                     #   (ours: bitstreams/vta_100MHz_hls6/vta.bit)
#   add --resnet anywhere to also run ResNet-18 classification (Ch 15: ~40 s on the board, several min in sim)
#   add --no-conv2d to skip the 10-layer conv2d benchmark
#
# What it runs: the unmodified TVM tutorials/tests in $TVM_PATH (Ch 6, 10-15 of the course tutorial).
# For a custom bitstream it runs copies in which `program_fpga(remote, bitstream=None)` is replaced by the
# bitstream's absolute path, exactly as the tutorial's Ch 16 instructs (scripts/ch16_run_custom.sh does the same).
#
# Requirements: ~/vta_env.sh (env/vta_env.sh); TVM built with USE_VTA_FSIM ON (sim mode); for fpga mode the
# board's RPC server running (Ch 9) and the host vta_config.json = the board's config with TARGET "pynq".
# sim mode temporarily sets TARGET to "sim" in the host vta_config.json and always restores the original file.
# Logs: logs/run_tests_<mode>_<timestamp>/   Exit code: 0 if every test passed (known issues excepted).

[ -f ~/vta_env.sh ] && source ~/vta_env.sh   # before set -u: it expands unset variables
set -u
P=$(cd "$(dirname "$0")/.." && pwd)
MODE=""; BIT=""; RESNET=0; CONV=1
for a in "$@"; do
  case "$a" in
    sim|fpga) MODE=$a ;;
    --resnet) RESNET=1 ;;
    --no-conv2d) CONV=0 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) BIT=$a ;;
  esac
done
[ -n "$MODE" ] || { echo "usage: $0 sim|fpga [/abs/path/vta.bit] [--resnet] [--no-conv2d]"; exit 2; }
: "${TVM_PATH:?TVM_PATH is not set: copy env/vta_env.sh to ~/vta_env.sh and edit it}"
CFG=$TVM_PATH/3rdparty/vta-hw/config/vta_config.json
[ -f "$CFG" ] || { echo "missing $CFG (is TVM_PATH right?)"; exit 2; }
STAMP=$(date +%Y%m%d_%H%M%S)_$$
LOGDIR=$P/logs/run_tests_${MODE}_$STAMP
mkdir -p "$LOGDIR"
TUT=$TVM_PATH/vta/tutorials
CONV2D=$TVM_PATH/vta/tests/python/integration/test_benchmark_topi_conv2d.py

target() { python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['TARGET'])" "$CFG"; }

if [ "$MODE" = sim ]; then
  [ -n "$BIT" ] && { echo "a bitstream makes no sense in sim mode"; exit 2; }
  ls "$TVM_PATH"/build/libvta_fsim.so >/dev/null 2>&1 || { echo "build/libvta_fsim.so missing: build TVM with set(USE_VTA_FSIM ON)"; exit 2; }
  cp "$CFG" "$LOGDIR/vta_config.json.orig"
  trap 'cp "$LOGDIR/vta_config.json.orig" "$CFG" && echo "(restored $CFG)"' EXIT
  python3 - "$CFG" <<'PY'
import json, sys
cfg = json.load(open(sys.argv[1])); cfg["TARGET"] = "sim"
json.dump(cfg, open(sys.argv[1], "w"), indent=2)
PY
  echo "mode: functional simulator (TARGET=sim, temporarily)"
else
  T=$(target)
  [ "$T" = pynq ] || { echo "host vta_config.json has TARGET=$T; for fpga mode it must be pynq:"
                       echo "  cp $TVM_PATH/3rdparty/vta-hw/config/pynq_sample.json $CFG"; exit 2; }
  : "${VTA_RPC_HOST:=192.168.2.99}"; : "${VTA_RPC_PORT:=9091}"
  if ! timeout 5 bash -c "</dev/tcp/$VTA_RPC_HOST/$VTA_RPC_PORT" 2>/dev/null; then
    echo "cannot reach the RPC server at $VTA_RPC_HOST:$VTA_RPC_PORT; on the board run:"
    echo "  cd /home/xilinx/tvm && sudo ./apps/vta_rpc/start_rpc_server.sh"; exit 2
  fi
  if [ -n "$BIT" ]; then
    BIT=$(readlink -f "$BIT"); [ -f "$BIT" ] || { echo "no bitstream at $BIT"; exit 2; }
    echo "mode: PYNQ FPGA, custom bitstream $BIT (sha256 $(sha256sum "$BIT" | cut -c1-16)...)"
    COPY=$LOGDIR/tutorials; mkdir -p "$COPY"
    for f in vta_get_started.py matrix_multiply.py optimize/matrix_multiply_opt.py optimize/convolution_opt.py \
             frontend/deploy_classification.py; do
      sed "s|program_fpga(remote, bitstream=None)|program_fpga(remote, bitstream=\"$BIT\")|" "$TUT/$f" > "$COPY/$(basename "$f")"
      grep -q "bitstream=\"$BIT\"" "$COPY/$(basename "$f")" || { echo "substitution failed in $f"; exit 2; }
    done
    sed "s|program_fpga(remote, bitstream=None)|program_fpga(remote, bitstream=\"$BIT\")|" "$CONV2D" > "$COPY/test_benchmark_topi_conv2d.py"
    grep -q "bitstream=\"$BIT\"" "$COPY/test_benchmark_topi_conv2d.py" || { echo "substitution failed in conv2d test"; exit 2; }
    TUT_GS=$COPY/vta_get_started.py; TUT_MM=$COPY/matrix_multiply.py; TUT_MMO=$COPY/matrix_multiply_opt.py
    TUT_CONV=$COPY/convolution_opt.py; TUT_RN=$COPY/deploy_classification.py; CONV2D=$COPY/test_benchmark_topi_conv2d.py
  else
    echo "mode: PYNQ FPGA, TVM's pre-built bitstream (downloaded and programmed by the tutorials)"
  fi
fi
: "${TUT_GS:=$TUT/vta_get_started.py}" "${TUT_MM:=$TUT/matrix_multiply.py}" "${TUT_MMO:=$TUT/optimize/matrix_multiply_opt.py}"
: "${TUT_CONV:=$TUT/optimize/convolution_opt.py}" "${TUT_RN:=$TUT/frontend/deploy_classification.py}"

cd "$TVM_PATH" || exit 2
NPASS=0; NFAIL=0; NKNOWN=0; SUMMARY=""
run() {  # run <name> <script> <success regex> [known]
  local name=$1 script=$2 ok=$3 known=${4:-} log t0 rc res
  log=$LOGDIR/$name.log; t0=$SECONDS
  printf '%-34s ' "$name"
  python3 "$script" > "$log" 2>&1; rc=$?
  if [ $rc -eq 0 ] && grep -Eq "$ok" "$log"; then res=PASS; NPASS=$((NPASS + 1))
  elif [ -n "$known" ] && [ "$MODE" = fpga ]; then res="FAIL (known issue: $known)"; NKNOWN=$((NKNOWN + 1))
  else res=FAIL; NFAIL=$((NFAIL + 1)); fi
  printf '%-48s %4ss\n' "$res" $((SECONDS - t0))
  SUMMARY+="$name: $res ($((SECONDS - t0)) s)"$'\n'
  [ "$res" = PASS ] || grep -E "Mismatch|Error|error" "$log" | tail -3 | sed 's/^/    /'
}

echo "logs: $LOGDIR"; echo
if [ "$CONV" = 1 ]; then
  run conv2d_benchmark_10_layers "$CONV2D" "VTA CONV2D TEST PASSED"
  n=$(grep -c "VTA CONV2D TEST PASSED" "$LOGDIR/conv2d_benchmark_10_layers.log")
  echo "    $n/10 VTA conv2d layers passed"; grep -E "VTA CONV2D TEST PASSED" "$LOGDIR/conv2d_benchmark_10_layers.log" | sed -E 's/.* ([0-9.]+) GOPS/\1/' | tr '\n' ' ' | sed 's/^/    VTA GOPS per layer: /'; echo
fi
run ch11_vector_add "$TUT_GS" "Successful vector add test"
run ch12_matrix_multiply "$TUT_MM" "Successful matrix multiply test"
run ch13_blocked_matrix_multiply "$TUT_MMO" "Successful blocked matrix multiply test" \
    "wrong on PYNQ with TVM 0.8, passes in sim; report Sec. V.E"
run ch14_2d_convolution "$TUT_CONV" "Successful 2D convolution test"
if [ "$RESNET" = 1 ]; then
  run ch15_resnet18_classification "$TUT_RN" "#1:"
  grep -E "Performed inference|#[1-5]:" "$LOGDIR/ch15_resnet18_classification.log" | sed 's/^/    /'
fi
[ "$MODE" = fpga ] && [ -n "$BIT" ] && ssh -o ConnectTimeout=5 -o BatchMode=yes pynq "grep 'Program FPGA' /home/xilinx/rpc.log | tail -1" 2>/dev/null | sed 's/^/board log: /'

echo
echo "passed: $NPASS   failed: $NFAIL   known issues: $NKNOWN"
printf '%s' "$SUMMARY" > "$LOGDIR/SUMMARY.txt"
[ "$NFAIL" -eq 0 ]
