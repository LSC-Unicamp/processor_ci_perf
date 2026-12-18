# riscv_fpga neutral-base comparison without publication

This compares two source-only v1.1 neutral candidates against the pinned
[simulation lint checkpoint](riscv-fpga-simulation-base-lint-checkpoint.md)
and the [original final-input comparison](artifacts/riscv_fpga_final_compile_input_comparison.json).
The prepared upstream source revision is
`def2d90ed133fc0c052478dcbe6663295cdf8c21`, with reviewed patch
SHA-256 `f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee`.
All nine selected file hashes match the existing
[qualified input receipt](artifacts/riscv_fpga_qualified_discovery_inputs.json)
(SHA-256 `4ea20ed136df97b50a98210b8f9d92cdc1086f15cce56c576e1af6064c71bbc9`).
The original final-input receipt is SHA-256
`8abbba307a44de376cdf497658ce01a6e02e931517e704171c359a0d9bb4942e`.
No source or target job was modified or rerun. The
[machine comparison](artifacts/riscv_fpga_neutral_base_comparison.json),
SHA-256 `7efc52bba171781404f0e0e45fe9c110e0b0e614513dfcd3da82a6143cb0ea5d`,
contains both candidate patches, all selected source hashes, resolved job
digests, exact order, top, includes, and defines. It was produced in an
isolated worktree using shared-contract `load_core`, `resolve_core_sources`,
and `resolve_job` with the pinned prepared source bytes. The resolver did not
claim a clean prepared checkout or a completed synthesis job.

Both candidates explicitly set `tool_options.simulation.defines` to
`["PROCESSOR_CI"]`, matching the pinned release simulation flag and the
successful Discover-style lint. The earlier
[unpublished nine-file candidate](artifacts/riscv_fpga_unpublished_neutral_candidate.json)
did not contain that simulation define; its raw bytes must not be described
as the configuration that passed the new simulation lint. The selected FPGA
metrics stage also defines `PROCESSOR_CI`; the selected ASIC stage has no
core define. Both use `riscv` as the core top and `src` as the include
directory.

| Candidate simulation base | FPGA metrics core patch | ASIC core patch | Resolved final files |
| --- | --- | --- | --- |
| Nine legacy files in original order | Exclude `spi.v`, `peripherals.v`, `rom.v`, `ram.v`, `memory_bus.v`, `uart.v` under `src/` | No membership/order change | Exact three-file FPGA and nine-file ASIC final lists |
| Explicit three-file opened closure: `ciscv.v`, `eeprom.v`, `mandelbrot.v` under `src/` | No membership/order change | Add the six ASIC-only `src/` files above and use a reviewed `ordered_override` to place them in the checked ASIC final order | The same exact three-file FPGA and nine-file ASIC final lists |

The selected three-file FPGA order is `src/ciscv.v`, `src/eeprom.v`,
`src/mandelbrot.v`. The nine-file ASIC order is `src/spi.v`,
`src/peripherals.v`, `src/rom.v`, `src/ram.v`, `src/memory_bus.v`, then the
three common files, then `src/uart.v`. Plain `include` appends additions
after the three-file base, so the explicit-three candidate needs
`ordered_override` to preserve the checked ASIC final-input order. The
comparison receipt pins this override's final-filelist evidence reference
and review target. Both candidate digests differ, but each resolved stage
has the exact original source bytes, membership and order. The checked ASIC
ORFS attempt still stopped on the original Slang RTL diagnostic; this source
comparison does not promote its private corrected-source run.

The [one-file authored lint](riscv-fpga-simulation-base-lint-checkpoint.md)
opened `eeprom.v` and `mandelbrot.v` implicitly through Verilator `-Isrc`
module lookup. It therefore does not state a complete explicit source list.
For the general config-to-stage workflow, **prefer the explicit three-file
base**: it is the complete opened simulation closure, contains no inactive
ASIC-only providers, and yields an empty FPGA core patch. The six ASIC-only
files then have a specific stage owner, while the ROM image and ORFS clock
cell remain pinned target assets. The Colorlight constraint and any
Wrapper/Controller hardware files likewise belong to their target profile,
not the core-source delta.

The nine-file base remains a technically lint-compatible alternate and
reproduces the selected final inputs. Its six FPGA exclusions are conditional
on Discover deliberately choosing that broader base; they are **not** a
necessary FPGA delta. The later
[prepared-source admission](prepared-source-admission-checkpoint.md) pinned
the reviewed patch and replayed local simulation lint. Independent review
selected the explicit three-file base and [Discover published it](../../../processor_ci_discover/docs/evidence/perf-riscv-fpga-source-publication.md)
with an embedded preparation recipe. The dirty original Discover report
remains nonreusable. No RTL correctness,
metrics equality, board timing, or hardware behavior claim follows. The
frozen Phase 0 checks and denominator are unchanged.
