@echo off
setlocal EnableExtensions DisableDelayedExpansion
rem ==========================================================================================
rem Ch 16 (TVM-VTA v0.8.0, PYNQ): build the 142 MHz / 6 ns VTA bitstream with Vivado 2020.1
rem on Windows. Same as `make ip` + `make` in vta-hw\hardware\xilinx (same working
rem directories and tclargs), but with no Python and no make: the VTA config that the
rem Makefile would generate is inlined in hls.tcl and vivado.tcl.
rem
rem Usage:  build_vta_bitstream.bat [XILINX_ROOT]
rem   XILINX_ROOT = folder that contains Vivado\2020.1 (default C:\Xilinx; an XILINX_ROOT
rem   environment variable is also honoured). Extract this package to a short path without
rem   spaces, e.g. C:\vta (Vivado on Windows breaks on paths longer than 260 characters).
rem ==========================================================================================

if not "%~1"=="" set "XILINX_ROOT=%~1"
if "%XILINX_ROOT%"=="" set "XILINX_ROOT=C:\Xilinx"
set "SETTINGS=%XILINX_ROOT%\Vivado\2020.1\settings64.bat"

set "HERE=%~dp0"
if "%HERE:~-1%"=="\" set "HERE=%HERE:~0,-1%"
set "CONF=pynq_1x16_i8w8a32_15_15_18_17"
set "VTA_HW_DIR=%HERE%\vta-hw"
set "BUILD_DIR=%VTA_HW_DIR%\build\hardware\xilinx"
set "SCRIPT_DIR=%VTA_HW_DIR%\hardware\xilinx\scripts"
set "IP_BUILD_PATH=%BUILD_DIR%\hls\%CONF%"
set "HW_BUILD_PATH=%BUILD_DIR%\vivado\%CONF%"
set "CONFIG_TCL=%BUILD_DIR%\include\vta_config.tcl"
set "IP_PATH=%IP_BUILD_PATH%\vta_compute\soln\impl\ip\xilinx_com_hls_compute_1_0.zip"
set "BIT=%HW_BUILD_PATH%\export\vta.bit"
set "LOGDIR=%HERE%\logs"

rem Forward-slash copies of the paths handed to Tcl (as the Makefile passes them).
rem CONFIG_TCL is still passed in the Makefile's argument position, but the scripts no longer read it.
set "VTA_HW_DIR_F=%VTA_HW_DIR:\=/%"
set "SCRIPT_DIR_F=%SCRIPT_DIR:\=/%"
set "IP_BUILD_PATH_F=%IP_BUILD_PATH:\=/%"
set "CONFIG_TCL_F=%CONFIG_TCL:\=/%"

echo === VTA bitstream build: %CONF%, 142 MHz / 6 ns ===
echo Package dir : %HERE%
echo XILINX_ROOT : %XILINX_ROOT%
if not "%HERE%"=="%HERE: =%" goto :fail_space
if not exist "%SETTINGS%" goto :no_settings
if not exist "%SCRIPT_DIR%\hls.tcl" goto :no_package
if not exist "%LOGDIR%" mkdir "%LOGDIR%"

call "%SETTINGS%"
where vivado_hls >nul 2>&1 || goto :no_tools
where vivado >nul 2>&1 || goto :no_tools

rem ---------------- Step 1: Makefile target "ip" ----------------
echo.
echo [1/2] %TIME%  vivado_hls: C-sim + HLS synthesis + IP export of fetch/load/compute/store
echo       working dir: %IP_BUILD_PATH%
echo       log        : %LOGDIR%\1_vivado_hls.log
if exist "%IP_PATH%" goto :hls_skip
if not exist "%IP_BUILD_PATH%" mkdir "%IP_BUILD_PATH%"
pushd "%IP_BUILD_PATH%" || goto :fail_dir
call vivado_hls -f %SCRIPT_DIR_F%/hls.tcl -tclargs %VTA_HW_DIR_F% %CONFIG_TCL_F% > "%LOGDIR%\1_vivado_hls.log" 2>&1
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" goto :fail_hls
if not exist "%IP_PATH%" goto :fail_hls
echo       OK: %IP_PATH%
goto :step2
:hls_skip
echo       Skipped: IP already built. Delete %BUILD_DIR%\hls to redo this step.

rem ---------------- Step 2: Makefile target "bit" ----------------
:step2
echo.
echo [2/2] %TIME%  vivado: block design, synthesis, implementation, bitstream
echo       working dir: %HW_BUILD_PATH%
echo       log        : %LOGDIR%\2_vivado.log
if not exist "%HW_BUILD_PATH%" mkdir "%HW_BUILD_PATH%"
pushd "%HW_BUILD_PATH%" || goto :fail_dir
call vivado -mode batch -source %SCRIPT_DIR_F%/vivado.tcl -tclargs %IP_BUILD_PATH_F% %CONFIG_TCL_F% > "%LOGDIR%\2_vivado.log" 2>&1
set "RC=%ERRORLEVEL%"
popd
if not "%RC%"=="0" goto :fail_vivado
if not exist "%BIT%" goto :fail_vivado
echo       OK  %TIME%

rem ---------------- Result: bitstream path, WNS, clk_out1 period ----------------
echo.
echo === Result ===
echo Bitstream: %BIT%
powershell -NoProfile -ExecutionPolicy Bypass -Command "$d = Join-Path $env:HW_BUILD_PATH 'vta.runs\impl_1'; $r = Get-ChildItem -Path $d -Filter '*_timing_summary_routed.rpt' | Select-Object -First 1; if (-not $r) { Write-Output ('Routed timing summary not found in ' + $d); exit 1 }; Write-Output ('Timing report: ' + $r.FullName); $lines = Get-Content $r.FullName; $w = Select-String -Path $r.FullName -Pattern '^\s*WNS\(ns\)' | Select-Object -First 1; if ($w) { $i = $w.LineNumber; Write-Output $lines[$i-1]; Write-Output $lines[$i+1]; $wns = [double](($lines[$i+1].Trim() -split '\s+')[0]); if ($wns -ge 0) { Write-Output ('TIMING MET: WNS = ' + $wns + ' ns') } else { Write-Output ('TIMING VIOLATED: WNS = ' + $wns + ' ns  - do not use this bitstream') } } else { Write-Output 'WNS line not found' }; $h = Select-String -Path $r.FullName -Pattern 'Period\(ns\)\s+Frequency\(MHz\)' | Select-Object -First 1; if ($h) { Write-Output $h.Line }; $c = Select-String -Path $r.FullName -Pattern '^\s*clk_out1' | Select-Object -First 1; if ($c) { Write-Output $c.Line } else { Write-Output 'clk_out1 not found' }" > "%LOGDIR%\3_timing_summary.log" 2>&1
type "%LOGDIR%\3_timing_summary.log"
echo.
echo Copy back to the WSL machine (C:\Users\jsqui\Downloads): vta.bit above and %LOGDIR%\3_timing_summary.log
exit /b 0

rem ---------------- Errors ----------------
:fail_space
echo ERROR: the package path contains spaces. Extract it to a short path such as C:\vta.
exit /b 1
:no_settings
echo ERROR: %SETTINGS% not found.
echo        Pass the folder that contains Vivado\2020.1, e.g.:  build_vta_bitstream.bat D:\Xilinx
exit /b 1
:no_package
echo ERROR: %SCRIPT_DIR%\hls.tcl not found. Run this .bat from the extracted package folder.
exit /b 1
:no_tools
echo ERROR: vivado_hls or vivado not on PATH after calling %SETTINGS%.
exit /b 1
:fail_dir
echo ERROR: cannot enter a build directory under %BUILD_DIR%.
exit /b 1
:fail_hls
echo ERROR: vivado_hls step failed (exit code %RC%) or IP not produced: %IP_PATH%
echo        Last lines of %LOGDIR%\1_vivado_hls.log:
powershell -NoProfile -Command "Get-Content -Tail 25 (Join-Path $env:LOGDIR '1_vivado_hls.log')"
findstr /C:"IMPL 213-28" "%LOGDIR%\1_vivado_hls.log" >nul 2>&1 && echo        Found IMPL 213-28: apply the Y2K22 patch (README_WINDOWS.txt), delete %BUILD_DIR%\hls, rerun.
exit /b 1
:fail_vivado
echo ERROR: vivado step failed (exit code %RC%) or vta.bit not produced: %BIT%
echo        Last lines of %LOGDIR%\2_vivado.log:
powershell -NoProfile -Command "Get-Content -Tail 25 (Join-Path $env:LOGDIR '2_vivado.log')"
exit /b 1
