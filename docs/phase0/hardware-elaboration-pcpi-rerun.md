# PicoRV32 hardware elaboration with explicit PCPI input widths

The [previous hardware run](hardware-elaboration-wiring-rerun.md) resolved
`fpga_top` with zero undriven nets but reported three port-width warnings.
PicoRV32 declares `pcpi_wr`, `pcpi_wait`, and `pcpi_ready` as one-bit inputs.
The RV-Bench wrapper connected each to an unsized `0`, which Yosys treated as
32 bits. RV-Bench commit `8654c00038fc3c4c58154484ad6742557cd1b0b7`
changes those ties to `1'b0`; it also makes the existing 32-bit `pcpi_rd` and
`irq` zero ties explicit as `32'b0`. No interface behavior was added.

The [updated 16-file input manifest](artifacts/picorv32_hardware_pcpi_inputs.json)
pins source bytes before the run and was rechecked after it. Only
`overlay/picorv32/wrappers/picorv32.sv` differs from the previous manifest;
the Controller remains at `9fbfb4b`. The generated header retained SHA-256
`3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d`.
The [Yosys script](artifacts/picorv32_hardware_yosys.ys) was unchanged:
`read_verilog -sv`, `hierarchy -check -top fpga_top`, `proc`,
`check -assert`, and `stat`.

```text
/usr/bin/time -v -o docs/phase0/artifacts/picorv32_hardware_pcpi_rerun.time \
  timeout 120 /home/gabcro/Code/Processor_CI/RV-Bench/toolchain/oss-cad-suite/bin/yosys \
  -Q -l docs/phase0/artifacts/picorv32_hardware_pcpi_rerun.log \
  -s docs/phase0/artifacts/picorv32_hardware_yosys.ys
```

The rerun exited **0** in 0.17 seconds at 39,208 KiB peak RSS. Yosys
`0.69+274` selected `fpga_top`, found **0 problems** in `check -assert`, and
reported **no warnings**. The design hierarchy retained 2,469 cells and four
memories totaling 33,920 bits, matching the previous run. The
[compressed full log](artifacts/picorv32_hardware_pcpi_rerun.log.gz),
[GNU Time record](artifacts/picorv32_hardware_pcpi_rerun.time), and
[empty stderr](artifacts/picorv32_hardware_pcpi_rerun.stderr) are retained.

This closes the three PCPI width warnings for the selected PicoRV32 hardware
elaboration. It does not establish bitstream, timing, SPI transport, or
functional correctness. P0C-02 remains open for its other stage graphs and
full design-preservation criteria; the frozen checklist is unchanged.

| Artifact | SHA-256 |
| --- | --- |
| Updated input manifest | `15c5f830b91490371ce8e5896630d0ce74252f1aea3f0fed4c302ff60c4672a3` |
| Compressed full log | `3bc7fadf09f793a27a864d6ec9a535f6eb3dc05b203f2f6423923d9693c2016f` |
| GNU Time record | `28b0eaa4caee853c1d124b6091baa4abf4296ba239256b5ade4a9a4693086be8` |
| Stderr | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
