# Ch 16 bitstream builds (Vivado / Vivado HLS 2020.1 in WSL Ubuntu 20.04)

All builds use the `pynq_1x16_i8w8a32_15_15_18_17` VTA configuration (the `pynq_sample.json` architecture)
for the XC7Z020 on the PYNQ-Z2. Each one was built with `scripts/ch16_build_bitstream.sh` from a staged copy of
`3rdparty/vta-hw` (`staging/`, not committed; the only source change is the `pkg_config.py` patch listed).
HLS (`make ip`) ran under `faketime -f '@2021-12-31 12:00:00'` (Y2K22 workaround); Vivado ran at the real date.
FCLK0 stays at 100 MHz; the VTA clock comes from the design's clock wizard (`pll_clk`).

The `.bit` files are not committed (see `.gitignore`); the routed timing and placed utilization reports are.

| Build | Folder | VTA clock | HLS target | Patch | WNS (setup) | Failing endpoints | Status |
|---|---|---|---|---|---|---|---|
| 1 | `vta_142MHz/` | 142 MHz (7.042 ns) | 6 ns | `patches/ch16_pkg_config_142MHz.patch` | −0.883 ns | 5563 | failed timing |
| 2 | `vta_120MHz/` | 120 MHz (8.333 ns) | 6 ns | `patches/ch16_pkg_config_120MHz.patch` | −0.870 ns | 2569 | failed timing; tested on the board as an out-of-spec experiment |
| 3 | `vta_100MHz/` | 100 MHz (10 ns) | 7 ns (stock) | none (stock) | −1.426 ns | 1395 | failed timing |
| **4** | `vta_100MHz_hls6/` | 100 MHz (10 ns) | 6 ns | `patches/ch16_pkg_config_100MHz_hls6ns.patch` | **+0.061 ns** | 0 | **timing met** (hold +0.019 ns); the official Ch 16 bitstream |

Worst paths:
- Builds 1 and 2: `load_0` state machine → `inp_mem` BRAM write enable (fanout 32, 7 logic levels), 72–77 %
  routing delay. A longer clock period did not help: the router spread the path further.
- Build 3: `compute_0` state machine → `acc_mem` BRAM write enable through two chained DSP48E1, 52 % logic:
  with the 7 ns target, HLS 2020.1 schedules more logic into one cycle than fits in 10 ns.
- Build 4: `inp_mem` BRAM → `compute_0` DSP input, 9.568 ns, 0 logic levels, 74 % routing. The margin is thin.

Build 4 on the board (`logs/ch16_own100_*.log`): FCLK0 100.0 MHz; Ch 11, 12, 14 pass; Ch 13 fails as with the
pre-built bitstream (38.7 / 38.4 / 40.7 % mismatched); ResNet-18 821.01 ms (std 3.80), same top-5 as pre-built.
Build 2 was run only as a labelled out-of-spec experiment (`logs/ch16_oos120_*.log`): 823.24 ms, same top-5.

Utilization is about the same for all builds (build 4: LUT 26746 = 50.3 %, FF 25682 = 24.1 %): LUT ≈ 48–51 %, FF ≈ 23–26 %, BRAM 131.5 / 140 (93.9 %),
DSP 220 / 220 (100 %).
