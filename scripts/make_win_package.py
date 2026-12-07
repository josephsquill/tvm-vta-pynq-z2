#!/usr/bin/env python3
"""Ch 16: package the staged 142 MHz VTA hardware build for a Windows Vivado 2020.1 machine.

Input : staging/vta-hw-142/vta-hw  (copy of ~/tvm/3rdparty/vta-hw + patches/ch16_pkg_config_142MHz.patch,
                                    config/vta_config.json = pynq_sample + HW_FREQ 142 + HW_CLK_TARGET 6)
Output: staging/vta-hw-142-win/{vta-hw, build_vta_bitstream.bat, README_WINDOWS.txt}
        -> zipped to /mnt/c/Users/jsqui/Downloads/vta-hw-142-win.zip

The VTA Makefile runs `python vta_config.py --export-tcl` to write vta_config.tcl, which hls.tcl and vivado.tcl
`source`. Here that file is generated in WSL and its contents are inlined into the staged copies of the two
scripts, so the Windows machine needs neither Python nor make. Nothing under ~/tvm is touched.
"""
import os
import shutil
import subprocess
import sys
import zipfile

PROJ = os.path.expanduser("~/vta-project")
SRC = os.path.join(PROJ, "staging/vta-hw-142/vta-hw")
OUT = os.path.join(PROJ, "staging/vta-hw-142-win")
HW = os.path.join(OUT, "vta-hw")
ZIP = "/mnt/c/Users/jsqui/Downloads/vta-hw-142-win.zip"
CONF_EXPECTED = "pynq_1x16_i8w8a32_15_15_18_17"


def crlf(text):
    return text.replace("\r\n", "\n").replace("\n", "\r\n")


def replace_once(text, old, new, what):
    if text.count(old) != 1:
        sys.exit("expected exactly one occurrence of %r in %s" % (old, what))
    return text.replace(old, new)


# 1. Fresh copy of the staged (patched, 142 MHz) vta-hw.
if os.path.exists(OUT):
    shutil.rmtree(OUT)
shutil.copytree(SRC, HW, symlinks=True)

# 2. Run exactly what the Makefile runs, in WSL, against the staged copy.
env = dict(os.environ, VTA_HW_PATH=HW)
env.pop("TVM_PATH", None)
cfg_py = os.path.join(HW, "config/vta_config.py")
conf = subprocess.check_output([sys.executable, cfg_py, "--cfg-str"], env=env, text=True).strip()
assert conf == CONF_EXPECTED, conf
tcl_tmp = os.path.join(OUT, "vta_config.generated.tcl")
subprocess.check_call([sys.executable, cfg_py, "--export-tcl", tcl_tmp], env=env)
generated = open(tcl_tmp).read()

# 3. Split the generated file into the `proc const` prologue and the const lines.
prologue, consts = generated.split("}\n", 1)
prologue += "}"
const_lines = [l for l in consts.splitlines() if l.strip()]
values = {}
for line in const_lines:
    _, name, value = line.split(" ", 2)
    values[name] = value
assert values["FPGA_FREQ"] == "142" and values["FPGA_PERIOD"] == "6", values
cflags = values["CFLAGS"].strip('"').split()
defines = [f for f in cflags if f.startswith("-D")]
includes = [f for f in cflags if f.startswith("-I")]
assert len(defines) + len(includes) == len(cflags), cflags
# The only include dir the HLS sources use is vta-hw/include (vta/hw_spec.h, hw_spec_const.h, driver.h).
# The other three point at the TVM tree (include, dlpack, dmlc-core), which the HLS sources never include
# and which are not shipped, so they are dropped. vta-hw/include is rebuilt from root_dir on the VM.
assert any(i.endswith("/vta-hw/include") for i in includes), includes


def inline_block(cflags_value, note):
    out = ["# ---- BEGIN inlined VTA config (was: source $vta_config) ----",
           "# Generated in WSL by `python config/vta_config.py --export-tcl` from the staged 142 MHz config",
           "# (patches/ch16_pkg_config_142MHz.patch applied), so no Python/make is needed on Windows.",
           "# " + note,
           prologue]
    for line in const_lines:
        name = line.split(" ", 2)[1]
        out.append("const CFLAGS \"%s\"" % cflags_value if name == "CFLAGS" else line)
    out.append("# ---- END inlined VTA config ----")
    return "\n".join(out)


defines_str = " ".join(defines)

# 4. hls.tcl: inline the config; take root_dir as the second-to-last tclarg (on Linux, argv has 4 entries
#    and this picks the same one), normalised to forward slashes for the HLS compiler on Windows.
hls_path = os.path.join(HW, "hardware/xilinx/scripts/hls.tcl")
hls = open(hls_path).read()
hls = replace_once(hls,
    "if { [llength $argv] eq 4 } {\n    set root_dir        [lindex $argv 2]\n    set vta_config      [lindex $argv 3]\n",
    "if { [llength $argv] >= 2 } {\n    # Windows package: last two tclargs, normalised (forward slashes). Same values as argv 2/3 on Linux.\n"
    "    set root_dir        [file normalize [lindex $argv end-1]]\n    set vta_config      [lindex $argv end]\n",
    "hls.tcl argv")
hls = replace_once(hls, "source $vta_config\n",
    inline_block("-I${root_dir}/include " + defines_str,
                 "CFLAGS: TVM-tree -I paths dropped (unused by vta.cc/vta_test.cc/test_lib.cc); "
                 "vta-hw/include taken from root_dir. $vta_config is no longer read.") + "\n",
    "hls.tcl source")
open(hls_path, "w").write(hls)

# 5. vivado.tcl: inline the config (it never uses CFLAGS); normalise ip_path.
viv_path = os.path.join(HW, "hardware/xilinx/scripts/vivado.tcl")
viv = open(viv_path).read()
viv = replace_once(viv, "  set ip_path     [lindex $argv 0]\n",
    "  set ip_path     [file normalize [lindex $argv 0]]\n", "vivado.tcl ip_path")
viv = replace_once(viv, "source $vta_config\n",
    inline_block(defines_str, "CFLAGS is not used by vivado.tcl; defines kept for completeness. "
                              "$vta_config is no longer read.") + "\n",
    "vivado.tcl source")
open(viv_path, "w").write(viv)
os.replace(tcl_tmp, os.path.join(OUT, "vta-hw/config/vta_config.generated.tcl"))  # reference copy

# 6. Windows batch driver and README (CRLF).
here = os.path.dirname(os.path.abspath(__file__))
for name in ("build_vta_bitstream.bat", "README_WINDOWS.txt"):
    text = open(os.path.join(here, "win", name)).read()
    with open(os.path.join(OUT, name), "w", newline="") as f:
        f.write(crlf(text))

# 7. Zip (contents at the zip root: build_vta_bitstream.bat, README_WINDOWS.txt, vta-hw\...).
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(OUT):
        dirs.sort()
        for fn in sorted(files):
            full = os.path.join(root, fn)
            z.write(full, os.path.relpath(full, OUT))
print("wrote", ZIP)
