# PicoRV32 board reset probe: corrected pulse stimulus

This is a separate bounded follow-up to the first failed probe, using the
same sixteen exact core and external RTL files from the pinned Phase 0 v2
profile and the same generated Colorlight i9 header SHA-256
`3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d`.
The corrected testbench is
`tests/fixtures/phase4_picorv32_reset_pulse_tb.sv`, SHA-256
`e5b505947bd66e470d2b9a4421a175c723f90ab5577f9e27e12c02a52318f073`.
It sends the UART `O` command to select core memory, then a `C` word
`00 01 00 43` requesting 256 core clock pulses. It waits for the actual
`core_cyc && core_stb` request before applying board reset; a 30,000-cycle
watchdog prevents an indefinite wait. No selected production RTL changed.

Before the second compile, MemAvailable was 14,256,230,400 bytes and scratch
free space was 100,223,160,320 bytes, above the 12/4 GiB launch gates. The
separate root was
`/home/gabcro/.cache/processorci-perf/phase4-reset-pulse-run`.
The source-file list SHA-256 was
`39c48b4c6248c27059aca0e1c72d6c024e7f1ec06aca5287d7fb35a4e309f381`.
The one compile argv was:

```text
verilator --binary --timing --top-module phase4_picorv32_reset_pulse_tb -j 1 -Wno-fatal -I/home/gabcro/.cache/processorci-perf/phase4-reset-pulse-run --Mdir /home/gabcro/.cache/processorci-perf/phase4-reset-pulse-run/obj -f /home/gabcro/.cache/processorci-perf/phase4-reset-pulse-run/sources.f
```

Compilation passed in 5.71 s with 399,128 KiB peak process RSS and
1,539,092 bytes of build files. The compile log SHA-256 is
`49f848a1eba2e623475329c87072c208adff5f4aeb8e108d47e4fafd024882cb`.
The one run exited 1 after 0.01 s with 4,448 KiB peak process RSS. Its first
and only fatal was `probe_timeout requests=0 rst_n=1` at 1,200,060,000 ps,
cycle 30,000. The raw run log SHA-256 is
`744af499b7f1ffc6954766afeb73cb4882e0ba71d6e06c1bf59c329bb5081455`.
Both logs remain in the separate run root.

The corrected pulse command did not establish observed core traffic. The
source-backed distinction between `RESUME_CLK` and `WRITE_CLK` explains the
first stimulus error, but the second result does not establish whether the
UART command was decoded, the pulse counter loaded, or the processor emitted
a request. A later probe needs independent UART receive, Interpreter command,
core clock, and bus request observations before attempting reset during active
traffic. That temporal chain cannot be established from the existing mapped
bitstream or source inspection alone. No third compile or run was made.
P4A-02 reset behavior remains unqualified; the selected Wrapper integration
report is independently missing under P4A-01.
