# Host environment for TVM v0.8.0 + VTA (the course tutorial's Ch 4 exports, plus the board address).
# Install:  cp env/vta_env.sh ~/vta_env.sh   and add   source ~/vta_env.sh   at the END of ~/.bashrc
# (Ubuntu's ~/.bashrc returns early in non-interactive shells, so every script in scripts/ sources this file itself.)
# Edit TVM_PATH if TVM is not cloned at ~/tvm, and VTA_RPC_HOST if the board is not at 192.168.2.99.
export TVM_PATH=$HOME/tvm
export TVM_HOME=$TVM_PATH
export VTA_HW_PATH=$TVM_PATH/3rdparty/vta-hw
export PYTHONPATH=$TVM_PATH/python:$TVM_PATH/vta/python:${PYTHONPATH:-}
export LD_LIBRARY_PATH=$TVM_PATH/build:${LD_LIBRARY_PATH:-}
export PATH=$HOME/.local/bin:$PATH
export VTA_RPC_HOST=192.168.2.99
export VTA_RPC_PORT=9091
export MPLBACKEND=Agg   # keeps the ResNet-18 tutorial's plt.show() headless
# Do NOT export TVM_TRACKER_HOST/PORT here: deploy_classification.py switches to tracker mode when they are set.
