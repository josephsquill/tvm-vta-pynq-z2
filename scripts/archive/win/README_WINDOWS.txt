VTA 142 MHz bitstream build for Windows + Vivado 2020.1  (TVM v0.8.0, PYNQ, Ch 16)
===============================================================================

Contents
  build_vta_bitstream.bat  Runs vivado_hls (Makefile target "ip") and then vivado in batch mode
                           (Makefile target "bit"), with the same working directories and arguments.
  vta-hw\                  TVM v0.8.0 3rdparty\vta-hw with:
                           - config\pkg_config.py patched to 142 MHz / 6 ns (v0.8.0 ignores HW_FREQ in JSON)
                           - config\vta_config.json = pynq_sample.json + HW_FREQ 142 + HW_CLK_TARGET 6
                           - hardware\xilinx\scripts\hls.tcl and vivado.tcl with the VTA config inlined
                             (generated in WSL, reference copy: config\vta_config.generated.tcl),
                             so no Python and no make are needed on this machine.

1. Extract to a SHORT path
   Extract the zip to C:\vta so that C:\vta\build_vta_bitstream.bat exists.
   Do not leave it under Downloads or in a nested "vta-hw-142-win" folder: Vivado on Windows
   breaks on paths longer than 260 characters. The path must not contain spaces.

2. Build (normal Command Prompt, roughly 1-2 hours)
     cd /d C:\vta
     build_vta_bitstream.bat                  (Vivado installed under C:\Xilinx)
     build_vta_bitstream.bat D:\Xilinx        (other install root = folder containing Vivado\2020.1)
   Logs: C:\vta\logs\1_vivado_hls.log, 2_vivado.log, 3_timing_summary.log
   At the end it prints the path of export\vta.bit, the WNS line (must be >= 0) and the
   clk_out1 period from the routed timing summary (about 7.042 ns = 142 MHz).

3. If step 1 fails with  ERROR: [IMPL 213-28] Failed to generate IP  ->  Y2K22 patch (AR 76960)
   a. Download y2k22_patch-1.2.zip from AMD Answer Record 76960:
        https://support.xilinx.com/s/article/76960
   b. Open a Command Prompt AS ADMINISTRATOR (C:\Xilinx is normally not user-writable).
   c. Unzip it into the Xilinx install root, so that C:\Xilinx\y2k22_patch\patch.py exists:
        powershell -NoProfile -Command "Expand-Archive -Force $env:USERPROFILE\Downloads\y2k22_patch-1.2.zip C:\Xilinx"
   d. Run patch.py from C:\Xilinx with Vivado's bundled Python if there is one:
        cd /d C:\Xilinx
        dir /b Vivado\2020.1\tps\win64\python*
      - If that lists a python-3.x folder containing python.exe, use it, for example:
          Vivado\2020.1\tps\win64\python-3.8.3\python.exe y2k22_patch\patch.py
        (use the folder name that dir printed)
      - Otherwise use any Python 3:
          py -3 y2k22_patch\patch.py
      The script prints the files it patched.
   e. Delete the failed HLS folder and rerun (a normal Command Prompt is fine):
        rmdir /s /q C:\vta\vta-hw\build\hardware\xilinx\hls
        cd /d C:\vta
        build_vta_bitstream.bat

   Note: if step 2 (vivado) fails after a good step 1, just rerun build_vta_bitstream.bat:
   it skips HLS when the IP already exists. Delete the hls folder (step e) to redo HLS.

4. Copy back to C:\Users\jsqui\Downloads on the WSL machine
     C:\vta\vta-hw\build\hardware\xilinx\vivado\pynq_1x16_i8w8a32_15_15_18_17\export\vta.bit
     C:\vta\logs\3_timing_summary.log
