# RISCuinho ASIC and FPGA metrics source qualification

This record checked lists taken from the flat config. The later
[automatic graph discovery](riscuinho-automatic-stage-discovery.md) found a
smaller eight-file ASIC and six-file FPGA metrics closure and independently
qualified both selections.

The earlier [diagnostic](riscuinho-differential-stage-boundary.md) stopped on
an absent program image and an undriven `internal_rst`. This follow-up uses
RV-Bench source revision `02ec99a8aae9d645face41c4d4e27f8529bf6f80`,
flat config SHA-256
`ba07b6317c5f4a4754468b7e5590960bdafeb36f8d199f4d2e2c7d48940672c3`,
and the reviewed patch SHA-256
`9367176813345ebb526e619dbdf2d828898bd995133bf41242cce1e957b820b7`
(RV-Bench commit `fd96542`). The [preparer](../../scripts/prepare_riscuinho_stage.py)
checks those pins and rejects a dirty selected checkout before copying sources
into a fresh directory. Its [manifest](artifacts/riscuinho_selected_stage_manifest.json)
pins every selected RTL byte and both ordered lists. The independently staged
ASIC job's ten RTL hashes and two image copies matched the preparer's replay.
The [ASIC container launch](artifacts/riscuinho_asic_container_launch.json)
records the exact Perf command, image ID, memory cap, working directory and
`SYNTH_MEMORY_MAX_BITS` setting.

The generic `prog_32.hex` is intentionally absent upstream. The checked
`memory/prog_32.addi.hex` has SHA-256
`c7ff45e21f28070996a627bb82b56897291866d1cdc32a1b419a46544cf99875`.
The preparer copies it only into scratch as `memory/prog_32.hex` and
`src/memory/prog_32.hex`, matching the two relative spellings in `config.vh`.
No generic image was added to the core checkout. This example is an elaboration
asset, not a validation workload. A focused [Icarus probe](artifacts/riscuinho_image_reset_probe.v)
read its first word `0x00518193` and observed `internal_rst == 0` before and
after external reset release. Its [compile](artifacts/riscuinho_image_reset_compile.log.gz)
and [run](artifacts/riscuinho_image_reset_run.log.gz) outputs are retained.

The patch drives the previously undriven output low because this core has no
implemented internal reset generator; the existing external `rst` still feeds
`local_rst`. It also gives `DataBusControl` one sequential owner for
`local_busy`, zeroes unused status bits, and changes initial assignments to
blocking form accepted by the ASIC Slang frontend. These corrections clear the
structural frontend; they do not establish full CPU behavior. Icarus still
reports pre-existing branch port width warnings.

| Stage | Checked selection and outcome |
| --- | --- |
| ASIC/asap7 | Ten ordered RTL files, including `src/ProgramMemory.v`, with no stage define. [Yosys frontend](artifacts/riscuinho_asic_final_frontend_argv.json) exited 0 and reported zero `check -assert` problems. The ORFS Slang synthesis consumed the staged image and produced a mapped `RISCuin` netlist with [zero structural problems](artifacts/riscuinho_asic_synth_check.txt) and [17,311.53 reported cell area](artifacts/riscuinho_asic_synth_stat.txt.gz). The selected job set `SYNTH_MEMORY_MAX_BITS=18432`, matching the three inferred memories' total; the default 4,096-bit limit had rejected this design. [Synthesis metrics](artifacts/riscuinho_asic_synth_metrics.json) are saved. The physical job completed floorplan and placement, then was deliberately stopped during CTS timing repair with exit 143. Its [partial stdout](artifacts/riscuinho_asic_partial_stdout.log.gz), [stderr](artifacts/riscuinho_asic_partial_stderr.log.gz), and [placement metrics](artifacts/riscuinho_asic_detailed_place_metrics.json) preserve that boundary. No completed route, timing, power or ASIC signoff is claimed. |
| FPGA metrics/Colorlight i9 | Nine ordered RTL files, excluding `src/ProgramMemory.v`, with `SIMULATION`. [Yosys frontend](artifacts/riscuinho_fpga_final_frontend_argv.json) exited 0 with zero structural problems. The fresh [Perf final argv](artifacts/riscuinho_fpga_metrics_final_argv.json) exited 0 in 5.40 s at 257,460 KiB peak process RSS. Its [flow record](artifacts/riscuinho_fpga_metrics_final_flow.json) selected Yosys `read_verilog_sv` plus ABC9 on the first attempt; the [report](artifacts/riscuinho_fpga_metrics_final_report.csv.gz) has 2,472 TRELLIS_COMB, 12 TRELLIS_FF and 32 TRELLIS_RAMW. This is a metrics target, not a bitstream or board-level behavior test. |

The [unpublished neutral candidate](artifacts/riscuinho_unpublished_neutral_candidate.json)
validates against Discover's v1.1 schema and resolves through the shared
contracts to the same ten-file ASIC and nine-file FPGA selections. Its
[ASIC](artifacts/riscuinho_asic_effective_job.json) and
[FPGA metrics](artifacts/riscuinho_fpga_metrics_effective_job.json) effective
jobs retain the respective empty and `SIMULATION` define sets. The image and
`SYNTH_MEMORY_MAX_BITS` are target preparation inputs, outside the core RTL
list. These two source lists are qualified for the pinned frontends; the
draft was not published to Discover. The later source-graph review published
a revised candidate with smaller stage selections; see the
[publication review](riscuinho-source-publication-review.md).

The ASIC stop kept this extra differential source experiment bounded once the
source graph and mapped netlist were proven. CTS reported 19,732 clock sinks
and 18,452 setup-violating endpoints while repairing the inferred memory
flops. This describes the selected 10-unit target and unoptimized memory
implementation; it is not evidence that the source list is wrong or that a
later route cannot complete. The terminated process produced no GNU Time
record, so no final ASIC elapsed time or peak process RSS is asserted.

As a second differential candidate, e603_hbird was checked at source revision
`b246aaa5343b195c0e73ab0776871a3a60b29e0d`, flat config SHA-256
`c9e70b6632c675b7543211b4c01cdf096f2ae030646d3d23e125c6b79192d05f`,
and patch SHA-256
`003f1de5d239cab9a46affcb7ac8bf2d480f4e965171c55d243acba0524714e0`.
Its seven-file [FPGA metrics frontend](artifacts/e603_fpga_metrics_frontend_argv.json)
with `FPGA_SOURCE` reported zero structural problems. Its eight-file
[ASIC frontend](artifacts/e603_asic_frontend_argv.json) stopped at
`std_lvt.v:36` because the technology stub's `mux (Z, A, B, S)` is not accepted
by Yosys. The [FPGA output](artifacts/e603_fpga_metrics_frontend_stdout.log.gz)
and [ASIC error](artifacts/e603_asic_frontend_stderr.log.gz) retain the exact
boundary. e603_hbird is therefore not another qualified pair.
