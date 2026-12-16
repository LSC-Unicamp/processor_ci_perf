# Follow-up probes on other stage-dependent cores

Two additional RV-Bench configs carry different stage conditions. These
checks exercise the source-discovery boundary; neither is published as a
neutral source selection.

## riscv_fpga

The pinned `riscv_fpga` checkout is revision
`def2d90ed133fc0c052478dcbe6663295cdf8c21`, with the reviewed RV-Bench
patch applied in a separate scratch tree. Its nine candidate RTL files and
byte hashes are in the [inputs](artifacts/riscv_fpga_discovery_inputs.json).
The same [graph runner](../../scripts/discover_verilog_stage_deltas.py)
selected all nine under the ASIC no-define mode and only `ciscv.v`,
`eeprom.v`, and `mandelbrot.v` under the FPGA metrics `PROCESSOR_CI` mode.
The six ASIC-only providers are `spi.v`, `peripherals.v`, `rom.v`, `ram.v`,
`memory_bus.v`, and `uart.v`. The exact module graph is in the
[result](artifacts/riscv_fpga_discovery_result.json).

The ASIC graph initially stopped because this checkout has no `rom.txt`,
which `rom.v` reads. A scratch-only 1,024-word all-zero ROM allowed structural
discovery; it is a placeholder, not a program image or final-job input. The
nine-file ASIC `check -assert` then passed. The reduced three-file FPGA
`check -assert` failed on eight undriven output nets. Repeating the check with
the original nine files produced exactly the same eight warnings, so the
source reduction did not introduce them. The [probe receipt](artifacts/riscv_fpga_discovery_probe_receipt.json)
pins the placeholder bytes and warnings. Functional behavior, a final FPGA
metrics job, and source publication are still unqualified.
The later [qualification follow-up](riscv-fpga-source-delta-qualification.md)
replaced the placeholder ROM with an assembled program, fixed the selected
output wiring, and recorded the remaining final-job metrics drift.

## e603_hbird

The pinned `e603_hbird` checkout has an authored `FPGA_SOURCE` metrics define
and excludes the `std_lvt.v` technology file from its seven-file metrics
list. The [earlier frontends](riscuinho-differential-qualification.md) showed
that seven-file metrics parsing passed, while the eight-file ASIC parse
stopped at `std_lvt.v:36`: Yosys rejects its `mux (Z, A, B, S)` statement.
This follow-up ran the automatic all-candidate graph in both modes. Both
stopped at that same syntax error before module reachability could be
established. This is a parser and technology-model boundary, not evidence
that the authored metrics exclusion is wrong. No e603 delta is published.

The RISCuinho publication is limited to its separately reviewed modes. These
probes show why candidate assets and incompatible technology sources must be
handled explicitly before general automatic stage publication.

The later [model-assisted e603 replay](e603-model-assisted-source-delta.md)
separates Yosys graph selection from compilation of the unchanged ASIC
technology library and records an eight-versus-six candidate delta.
