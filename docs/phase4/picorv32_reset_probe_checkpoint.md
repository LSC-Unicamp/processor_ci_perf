# PicoRV32 board reset probe: first result

This bounded RTL probe used the exact selected `fpga_top`, PicoRV32 source,
fifteen pinned RV-Bench Wrapper/Controller/shared assets from the Phase 0 v2
profile, and the Colorlight i9 generated header SHA-256
`3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d`.
The testbench is `tests/fixtures/phase4_picorv32_reset_tb.sv`, SHA-256
`b099e923ae9b2417c4775c1b30fd35453af7981325adf9f9b90c787eca2733e1`.
Every copied RTL asset was hashed against the accepted profile before build.
The build root was separate under
`/home/gabcro/.cache/processorci-perf/phase4-reset-probe-run`; available RAM
was 13.28 GiB and scratch space was 93.34 GiB, above the 12/4 GiB gates.
Verilator was `/usr/bin/verilator` version 5.054.

The one compile argv was:

```text
verilator --binary --timing --top-module phase4_picorv32_reset_tb -j 1 -Wno-fatal -I/home/gabcro/.cache/processorci-perf/phase4-reset-probe-run --Mdir /home/gabcro/.cache/processorci-perf/phase4-reset-probe-run/obj -f /home/gabcro/.cache/processorci-perf/phase4-reset-probe-run/sources.f
```

The source file list SHA-256 was
`c24114d172ae13051bd6eb6a7e9949b4eefa068ec3170f3f87299235015b9b8a`.
Compilation passed: 27 modules, 6.15 s elapsed, 400,628 KiB maximum process
RSS. Existing source warnings included an unconnected ResetBootSystem `rst_o`
pin and multiple Controller width warnings; no selected RTL was edited.

The sole run of `obj/Vphase4_picorv32_reset_tb` exited 1 after 0.01 s,
17,040 KiB maximum process RSS. The first assertion failure was
`no_core_traffic cycles=17580` at 703,220,000 ps. The test sent the 32-bit
UART commands `O` and `r` after startup; it observed no core request and did
not reach the reset-during-traffic assertion. The result is **inconclusive**
for reset during traffic.

Source review identifies the stimulus error. `ClkDivider` is connected with
`option=0`, selecting `clk_o_pulse`, whose output requires a nonzero
`pulse_counter`. The Interpreter's `RESUME_CLK` command `r` sets only
`core_clk_enable`; the `WRITE_CLK` command `C` sets a nonzero pulse count and
asserts `write_pulse`. A corrected, separately bounded probe needs `O`
followed by a 32-bit `C` word with a checked nonzero pulse count, then an
observed core request before board reset is applied. This diagnosis does not
qualify reset behavior, Wrapper binding, a physical board, or Phase 4.
