# RISCuinho differential ASIC/FPGA source boundary

This is the preserved first failure. The subsequent source fixes and selected
stage results are recorded in the [qualification follow-up](riscuinho-differential-qualification.md).

The selected Phase 0 closure uses PicoRV32, whose three core stage lists are
identical. It has **not** qualified a core with different ASIC and FPGA source
selections. RISCuinho is a concrete differential candidate in the pinned
[representative matrix](release_inventory.md#pinned-representative-candidates).

The RV-Bench flat config `config/cores/RISCuinho.json` has SHA-256
`ba07b6317c5f4a4754468b7e5590960bdafeb36f8d199f4d2e2c7d48940672c3`.
The source checkout is at `02ec99a8aae9d645face41c4d4e27f8529bf6f80`.
An isolated copy applied the pinned Wrapper patch SHA-256
`9e8967ae164331fdb212d7ef7f474c212b1331d9f02002949457644fe43cd868`,
yielding patched `src/RISCuin.v` SHA-256
`c4945390e6577f5f9ef9c3cec040ed42e465a4fc0ff96bf29fb15a2f97b9da4d`.
The original checkout was not modified. Yosys `0.69+274` ran from the
isolated `src` directory with the config's ordered sources and `src` include
path. Both commands did `hierarchy -check -top RISCuin; proc; check -assert`.

| Selection | Actual frontend result |
| --- | --- |
| ASIC: ten listed RTL files, no stage define | Exit 1 while deriving `ProgramMemory`: `../memory/prog_32.hex` could not be opened for `$readmemh`. The checked checkout has similarly named program files but no exact `prog_32.hex`. The [argv](artifacts/riscuinho_asic_frontend_argv.json), [stdout](artifacts/riscuinho_asic_frontend_stdout.log.gz), and [stderr](artifacts/riscuinho_asic_frontend_stderr.log.gz) preserve the first failure. |
| FPGA metrics: nine files, excluding `src/ProgramMemory.v`, with `SIMULATION` defined | Hierarchy selected `RISCuin` without `ProgramMemory`, so the exclusion and macro changed the actual graph. The command exited 1 at `check -assert`: the core's `internal_rst` output has no driver. The selected Wrapper leaves that output unconnected, but this frontend result cannot be called structurally clean. The [argv](artifacts/riscuinho_fpga_metrics_frontend_argv.json), [stdout](artifacts/riscuinho_fpga_metrics_frontend_stdout.log.gz), and [stderr](artifacts/riscuinho_fpga_metrics_frontend_stderr.log.gz) preserve it. |

These are two bounded frontend diagnostics, **not** completed ASIC or FPGA
final jobs, a reviewed neutral stage publication, or a qualified differential
case. The next source-backed work is to identify the intended ASIC program
image and correct or explicitly classify `internal_rst`, then rerun both
frontends and final jobs before admitting RISCuinho stage deltas. A similarly
named image is not silently substituted for the missing exact file.
