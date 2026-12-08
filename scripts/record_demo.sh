#!/bin/bash
# Record the demo video with asciinema: a tmux split with scripts/demo.sh (recording mode) on the
# left and the board's RPC server log on the right. Unattended; idle time is capped at 1 s.
# DEMO_ARGS=--ch16-only records the Ch 16 clip instead.
# Output: media/vta_demo.cast (render with scripts/cast_to_video.py).
# Needs: tmux, asciinema (pip3 --user), RPC server running on the board, nothing else using the board.
source ~/vta_env.sh            # puts ~/.local/bin (asciinema) on PATH (before set -u: it expands unset vars)
set -eu
command -v asciinema >/dev/null || { echo "asciinema not found"; exit 1; }
P=$HOME/vta-project
OUT=$P/media; mkdir -p "$OUT"
CAST=${1:-$OUT/vta_demo.cast}
COLS=${COLS:-140}; ROWS=${ROWS:-40}
CONF=$OUT/.tmux_demo.conf

cat > "$CONF" <<'EOF'
set -g status off
set -g pane-border-status top
set -g pane-border-format " #{pane_title} "
set -g pane-border-style fg=colour240
set -g pane-active-border-style fg=colour33
set -g history-limit 5000
EOF

tmux -L vtademo kill-server 2>/dev/null || true
tmux -L vtarec kill-server 2>/dev/null || true

# Inner session (what the viewer sees). The demo waits for "go" so the recording starts first.
tmux -L vtademo -f "$CONF" new-session -d -s demo -x "$COLS" -y "$ROWS" \
  "tmux wait-for go; DEMO_REC=1 $P/scripts/demo.sh ${DEMO_ARGS:-}; sleep 3; tmux kill-server"
tmux -L vtademo select-pane -t demo:0.0 -T "host (WSL2 Ubuntu 20.04) · scripts/demo.sh"
tmux -L vtademo split-window -h -l 56 -t demo:0.0 "ssh -tt pynq 'tail -n 2 -f /home/xilinx/rpc.log'"
tmux -L vtademo select-pane -t demo:0.1 -T "PYNQ-Z2 board · VTA RPC server log"
tmux -L vtademo select-pane -t demo:0.0

# Outer session gives asciinema a real terminal of the right size; asciinema attaches to the inner one.
tmux -L vtarec -f "$CONF" new-session -d -s rec -x "$COLS" -y "$ROWS" \
  "env -u TMUX asciinema rec --overwrite -i 1 -t 'TVM-VTA on PYNQ-Z2: live demo' '$CAST' -c 'tmux -u -L vtademo attach -t demo'"
sleep 3
if ! pgrep -f "asciinema rec.*$CAST" >/dev/null; then   # never run the demo unrecorded
  echo "asciinema did not start; aborting"; tmux -L vtademo kill-server; tmux -L vtarec kill-server 2>/dev/null; exit 1
fi
tmux -L vtademo wait-for -S go
echo "recording to $CAST ..."
while tmux -L vtarec has-session 2>/dev/null; do sleep 2; done
python3 - "$CAST" <<'EOF'
import json, sys
lines = open(sys.argv[1]).read().splitlines()
hdr = json.loads(lines[0]); last = json.loads(lines[-1])[0]
print(f"cast: {hdr['width']}x{hdr['height']}, {len(lines)-1} events, duration {last:.1f} s")
EOF
