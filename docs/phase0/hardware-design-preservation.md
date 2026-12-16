# PicoRV32 hardware design-preservation probe

The [warning-free `fpga_top` elaboration](hardware-elaboration-pcpi-rerun.md)
ran `proc` and `check -assert`. This follow-up uses the same
[16 ordered source bytes](artifacts/picorv32_hardware_pcpi_inputs.json),
generated board header, and Yosys `0.69+274` (`7513f8df8`). The
[script](artifacts/picorv32_hardware_preservation.ys) instead runs
`prep -top fpga_top`, `check -assert`, `stat`, and `write_json` so that
optimization and memory collection can be inspected. Source hashes were
rechecked after the run.

The resource preflight reported 12,622,864 KiB `MemAvailable` and 4,464,864
KiB free in `/tmp`. The command exited 0 in 0.28 seconds with 41,264 KiB
peak RSS. The [full log](artifacts/picorv32_hardware_preservation.log.gz),
[JSON design](artifacts/picorv32_hardware_preservation.json.gz),
[GNU Time record](artifacts/picorv32_hardware_preservation.time), and
[stderr](artifacts/picorv32_hardware_preservation.stderr) are retained.

The JSON marks only `fpga_top` as top, contains 13 resolved modules and no
module with a `blackbox` attribute. Both `prep` and the explicit
`check -assert` reported zero problems. The top still instantiates
`processorci_top` and reset logic; `processorci_top` still instantiates
`picorv32` and the Controller. The `clk` top input feeds reset and the
Controller, while Controller's `clk_core_o` feeds PicoRV32's `clk`. That core
clock is deliberately pulse-gated through `ClkDivider`; this probe does not
establish its timing constraint or functional pulse sequence.

The collected design retains a 1024 × 32 primary RAM, a 32 × 32 PicoRV32
register file, and two 8 × 8 UART FIFOs: four instantiated memories and
33,920 bits in the hierarchy. After `prep`, these are `$mem_v2` cells, so the
module-level `memories` JSON field is empty. The hierarchy retains 1,246
cells after optimization, compared with 2,469 cells after the earlier
`proc`-only run. Yosys reports removal of 788 unused cells in one cleanup
pass; that is an optimization diagnostic, and the retained top, core,
Controller, clock path, and memories rule out an empty or wholly discarded
design. No board-capacity ratio can be qualified from these frontend cell
counts alone.

This is a focused hardware graph check. FPGA mapping, clock constraints,
timing, bitstream generation, and operation on a board remain unmeasured.
P0C-02 also requires selected ASIC and metrics graph evidence, so it remains
open and the frozen checklist is unchanged.

| Artifact | SHA-256 |
| --- | --- |
| Yosys script | `5b79df37bbc0d62c5c2aab2acbb5ad4716ffafe7916ec1f30f45b096af089e9b` |
| Compressed log | `4769f0db22331ccb5cab78fbdb6d83c99cd269420edbbfdd279f2b4023e43d37` |
| Compressed JSON design | `c293d4d1d64263c93323f2751f134d8b7f0f84ea56ce78f74742f1e080aa3cc6` |
| GNU Time record | `080d56bf72b455c92ba1e693d1ec3f069d2867e9b8dd22dfa4d29d004edc5fdb` |
| Stderr | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
