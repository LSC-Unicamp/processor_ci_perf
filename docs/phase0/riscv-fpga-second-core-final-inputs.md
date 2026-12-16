# Second automatic source-delta case: riscv_fpga

The [pinned candidate universe](artifacts/riscv_fpga_qualified_discovery_inputs.json)
contains nine Verilog files at upstream revision
`def2d90ed133fc0c052478dcbe6663295cdf8c21`, with the reviewed
preparation patch. The same `riscv` top is used in both stages. A fresh
graph pass selected all nine module providers for ASIC without a stage
define and only `ciscv.v`, `eeprom.v` and `mandelbrot.v` for FPGA metrics with
`PROCESSOR_CI`. The six other source files are ASIC-only for this pinned
mode. No stage changes the top.

The [final-input verifier](../../scripts/verify_riscv_fpga_final_inputs.py)
reruns that graph and both Yosys preprocessing reads, verifies every selected
source hash, and compares the ordered file lists with the retained final
commands and compiler logs. The [receipt](artifacts/riscv_fpga_final_compile_input_comparison.json)
records the result. Neither checked Yosys read consumes a textual include;
this comes from preprocessor `file_push` records. The unselected
`alu.v` and `riscv.v` do contain `alu.vinc` includes, which do not enter
either selected compile. ASIC `rom.v` reads `rom.txt` through `$readmemh`;
that 1,024-word image is pinned separately at SHA-256
`5fbc9a32dfde6899b697ccc69d223cd9f8637562f795f034d0d6028bf6c9fd86`.

The repeatable local comparison is:

```text
python -m scripts.verify_riscv_fpga_final_inputs \
  /tmp/perf-riscv-fpga-final-jobs-p9y3n6kt/reduced \
  /tmp/perf-riscv-fpga-final-jobs-p9y3n6kt/reduced \
  docs/phase0/artifacts/riscv_fpga_final_compile_input_comparison.json \
  --asic-log /tmp/perf-riscv-fpga-final-asic-synth.stdout \
  --orfs-scratch /home/gabcro/.cache/processorci-perf/p0-riscv-fpga-asic-discovered \
  --candidate-asic /home/gabcro/.cache/processorci-perf/p0-riscv-fpga-asic-mandelbrot-candidate \
  --candidate-fpga /home/gabcro/.cache/processorci-perf/p0-riscv-fpga-metrics-mandelbrot-candidate-retry
```

The saved nine-file bounded Yosys ASIC command and log match the graph
exactly and report zero structural `check -assert` problems. The retained
three-file FPGA metrics script, effective parser marker, CLI argv and
synthesis log also agree on source order, byte hashes, `PROCESSOR_CI`, the
`src` include directory and fixed top. Its execution completed. This is a
final-input comparison for those two recorded commands, with distinct
synthesis targets classified in the receipt.

A first **ORFS/asap7** synthesis attempt used the same nine selected core
files, the pinned ROM and generated `openroad.mk`. It reached the Slang
frontend and stopped at `mandelbrot.v:66`: a blocking state assignment in a
clocked process also using nonblocking state assignments. No mapped ASIC
output exists for that attempt. The retained scratch is
`/home/gabcro/.cache/processorci-perf/p0-riscv-fpga-asic-discovered`;
the verifier checks its filelist/config/source pins and first compiler error
separately from the earlier passing Yosys probe. The narrow source correction
is evaluated as a new candidate, without replacing these old receipts.
The verifier also recovers the effective ORFS Make exports from the retained
generated config inside the pinned container and checks the ORFS preamble
hash. That preamble builds `read_slang` with `-D SYNTHESIS`,
`--keep-hierarchy`, `--compat=vcs`, `--ignore-assertions`, top `riscv`,
`-I/work/prepared/src`, the asap7 clock-gate definition, and
`-F /work/prepared/src/rtl.f`. The target clock-gate source is outside the
nine core RTL files. The original Slang argument list was not printed in the
historical log, so this is source-backed command reconstruction tied to the
failed execution log, with the exact argv list preserved in the receipt.

## Private corrected-source candidate

An independent source review found `state = STATE_LAST;` is the last statement
in its clocked case branch, no other process reads `state`, and the other
state updates already use nonblocking assignments. A private prepared copy
changed only that assignment to `state <= STATE_LAST;`. The selected file's
SHA-256 changed from `2d760760907224c8b741d4979e3a2ecd654dd0d1b8cd289396a4450d9c412903`
to `f0940ce5fb7cff830fd71c4703fcc84003ac920a544e442e11090f7c978059c0`.
Every other candidate source and the ROM retained its original byte hash.

One new ORFS/asap7 `make -j1 check-yosys check-openroad synth` attempt with
the same generated config and nine-file list passed Slang canonicalization,
mapping and ODB, with zero structural check problems. The mapped Verilog SHA
is `f5568efe8d280b7c6de2546862a80c294d2ba8edb49f398a905195ef4c81ba40`;
the ODB SHA is `7aa36a1bf2b2c10d6d4fcd524a3481aac7dc8bbd93741768d1a50543320d9060`.
The ORFS internal synthesis stage reported 5.95 s and 1,090,156 KiB peak
RSS; outer GNU Time recorded 1:32.25 including launch and setup.
The verifier recovers the same effective ORFS command settings from this
successful candidate scratch and checks the same byte-pinned preamble.

The first paired FPGA metrics attempt stopped before HDL because `yosys` was
absent from `PATH`. A new isolated retry with the tool directory explicitly
on `PATH` passed. It used exactly the same top, three-file order,
`PROCESSOR_CI`, include directory and fixed nextpnr seed 1, now with the
corrected source hash. Its generated script and log show three ordered reads
and zero structural problems. GNU Time recorded 14.48 s and 324,936 KiB
peak RSS. The report's FMAX was 57.94 MHz on the selected Colorlight target;
that number is not a board timing qualification for this core.

The verifier independently re-derives the candidate graph, requires the
exact one-token byte change, compares both final source lists and settings,
and hashes both successful outputs. This is **private diagnostic evidence**.
The correction has not been added to RV-Bench's reviewed overlay patch, and
no reviewed Discover neutral delta has been published for this core. The
original source pins remain the applicable ones. A source patch and fresh
reviewed publication would be needed before making the corrected candidate
a default stage selection.

The reduced three-file FPGA metrics report differs from the earlier
nine-file control report even with the same seed, and the Colorlight clock
constraints do not match this core. This source delta therefore remains
**unpublished**. This checkpoint verifies selected inputs and classifies
the original ORFS failure alongside the separately successful private
candidate; it does not claim board timing or full processor behavior. The
frozen Phase 0 checklist was not changed.
