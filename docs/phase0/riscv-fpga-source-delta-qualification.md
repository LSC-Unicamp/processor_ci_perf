# riscv_fpga source-delta qualification follow-up

This follows the earlier [provisional graph](other-differential-core-probes.md).
The pinned core is `def2d90ed133fc0c052478dcbe6663295cdf8c21`;
the flat config SHA-256 is
`594b84f63b5525102d5f650a1ceb336ee51155862794f586cefab124ed4915fe`.
RV-Bench commit `e942161` carries the reviewed patch, SHA-256
`f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee`,
now ties the eight board-facing peripheral outputs low under `PROCESSOR_CI`
when the internal `memory_bus` is absent. It also places the external memory
enable assignments after their declarations so Icarus can elaborate them.
The no-define board path retains its original memory-bus connections. A fresh
checkout accepted the patch and produced the same checked `ciscv.v` bytes and
ROM asset as the qualified scratch tree.

The patch adds a real `rom.txt` at the core root. It was assembled from the
checked-in `test/blink.asm` (SHA-256
`4291a6c585eef1f62bed541f1accd66ec7aa79ecc1fc5c1a8ac0583741aa3823`):
remove its Naken-specific `.riscv` and `.org` directives, assemble RV32I,
link `main` at `0x4000`, convert the 48-byte binary with the core's
`tools/bin2txt.py`, then fill the remaining words with RV32I NOP `00000013`.
The 1,024-word [image](artifacts/riscv_fpga_blink_rom.txt) has SHA-256
`5fbc9a32dfde6899b697ccc69d223cd9f8637562f795f034d0d6028bf6c9fd86`.
A focused [ROM probe](artifacts/riscv_fpga_rom_probe.v) read the linked first,
branch, return and padding instructions from the actual `rom` module. A
separate [selected-mode probe](artifacts/riscv_fpga_idle_probe.v) observed all
eight output bits at their idle values and a known external memory address.

The fresh [input receipt](artifacts/riscv_fpga_qualified_discovery_inputs.json)
and [module graph](artifacts/riscv_fpga_qualified_discovery_result.json) still
select all nine ASIC providers and only `ciscv.v`, `eeprom.v`, and
`mandelbrot.v` with `PROCESSOR_CI`. Both selected lists passed Yosys
`hierarchy -check; proc; check -assert` with zero problems. The nine-file
ASIC list also passed `synth -top riscv -noabc; check -assert` with the actual
ROM loaded. This is structural synthesis, not an ORFS route or timing result.

Two isolated Colorlight i9 FPGA metrics jobs used fixed nextpnr seed 1 and
the same patch, source hashes, target and define. Both completed with zero
errors. The reduced three-file report used 4,138 `TRELLIS_COMB`, 436
`TRELLIS_FF` and 144 `TRELLIS_RAMW`; the full nine-file report used 4,011,
436 and 144 respectively. Reported FMAX was 56.66 versus 55.45 MHz. The
mapped JSON and reports differ under the fixed seed, so the metrics are not
byte-equivalent. Both runs reported 118 warnings, including absent `sck` and
`clk` LPF clock nets and unconstrained I/O. This Colorlight target does not
qualify board timing for the iceFUN core. The [receipt](artifacts/riscv_fpga_qualification_receipt.json)
and saved [reduced](artifacts/riscv_fpga_final_reduced_fpga_report.csv.gz) and
[full](artifacts/riscv_fpga_final_full_fpga_report.csv.gz) reports preserve the
measured drift and exact run records.

The source graph supports a proposed FPGA metrics exclusion of six unused
providers. An [unpublished neutral candidate](artifacts/riscv_fpga_unpublished_neutral_candidate.json)
passed the v1.1 schema and shared source resolver against the fresh prepared
tree. The original missing-ROM and undriven-output blockers are fixed in the
prepared source. **No riscv_fpga neutral delta was published**:
the final metrics comparison has reproducible drift and the target constraints
do not match this core. A reviewed target profile and disposition for that
drift are needed before publication or hardware qualification. The frozen
Phase 0 checks were not changed.

## Same-name implementation variant found

`riscv_pipeline` has two different `dmem` implementations:
`modelsim/xgriscv_mem.v` declares 1,024 words indexed by `a[11:2]`, whereas
`vivado/xgriscv_mem.v` declares 128 words indexed by `a[6:0]`. Both declare
the same module name. At the time of this probe, the flat config's `files`
selected the ModelSim file and its `sim_files` included **both** files. A bounded Yosys read of that
pair failed with `Re-definition of module \\dmem`. The ModelSim file also
provides `imem`, so simply excluding it would remove another required
provider. The [pinned probe receipt](artifacts/riscv_pipeline_same_name_receipt.json)
records both file hashes and the compiler's first error. This is a concrete
candidate for an explicit replacement or split
source design, not a certified ASIC/FPGA substitution at the time. The
[follow-up qualification](riscv-pipeline-source-variant-qualification.md)
records the corrected independent lists and their bounded compile and memory
evidence.
