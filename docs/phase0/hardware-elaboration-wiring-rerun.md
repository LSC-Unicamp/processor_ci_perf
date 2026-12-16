# PicoRV32 hardware elaboration after Controller wiring repair

The [first hardware elaboration](hardware-elaboration-negative.md) stopped at
`check -assert` with 35 undriven bits. The Controller correction is pinned by
RV-Bench commit `523e6b2` and Controller submodule commit `9fbfb4b`. It changes
only `rtl/controller.sv`:

- `miso_o` is an output driven low, and `intr_o` is driven low. This Controller
  currently implements UART only; the pins do not imply working SPI transport.
- With `ENABLE_SECOND_MEMORY` absent, the nonexistent data bank's ACK and read
  data are defined as zero. Upper-address interpreter requests still receive no
  ACK; they are not redirected to primary RAM.

The [updated 16-file manifest](artifacts/picorv32_hardware_wiring_inputs.json)
records the ordered inputs, byte sizes and SHA-256 values. Only the Controller
file differs from the earlier input set. The same generated
`processor_ci_defines.vh` bytes have SHA-256
`3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d`.
The [same Yosys script](artifacts/picorv32_hardware_yosys.ys) reads those files,
selects `fpga_top`, runs `proc`, `check -assert`, and `stat`.

The isolated rerun used Yosys `0.69+274` (`7513f8df8`):

```text
/usr/bin/time -v -o docs/phase0/artifacts/picorv32_hardware_wiring_rerun.time \
  timeout 120 /home/gabcro/Code/Processor_CI/RV-Bench/toolchain/oss-cad-suite/bin/yosys \
  -Q -l docs/phase0/artifacts/picorv32_hardware_wiring_rerun.log \
  -s docs/phase0/artifacts/picorv32_hardware_yosys.ys
```

At launch, the host had 12,582,680 KiB available memory and 4,467,300 KiB
free in `/tmp`. The command exited **0** in 0.20 seconds with 39,132 KiB peak
RSS. The [compressed full log](artifacts/picorv32_hardware_wiring_rerun.log.gz),
[GNU Time record](artifacts/picorv32_hardware_wiring_rerun.time), and
[stderr](artifacts/picorv32_hardware_wiring_rerun.stderr) are retained.

Yosys selected `fpga_top`, resolved the Controller and PicoRV32 hierarchy, and
reported **0 problems** from `check -assert`. The hierarchy statistic retained
2,469 cells and 4 memories totaling 33,920 bits. Three width-resize warnings
remain on `Processor.pcpi_ready`, `pcpi_wait`, and `pcpi_wr`; each connects a
32-bit expression to a 1-bit port. No placement, timing, bitstream, or SPI
behavior was checked. P0C-02 remains open for the other stage graphs and its
full design-preservation criteria; the frozen check list is unchanged.

| Artifact | SHA-256 |
| --- | --- |
| Updated input manifest | `303e3ded08ab27325c774651a56118373b90f01066020671cf1b0e58743cb80f` |
| Unchanged Yosys script | `51be3c54953f6f1e2d3ce3eb09d3d471aa370ac009ba5bdd05d048107c59f33e` |
| Compressed full log | `fbc6b4b248f6fc5bb62bb2f90ad2986aba26065a00c6c3192d707d986421085a` |
| GNU Time record | `3377ca908ad811d467413b95fca8a2305e15a2516a27f48349dd1b2049ee2b2d` |
| Stderr | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
