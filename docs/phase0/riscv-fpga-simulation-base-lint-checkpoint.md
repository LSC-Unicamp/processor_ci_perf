# riscv_fpga simulation-base lint checkpoint

This is a bounded source-selection check at the prepared riscv_fpga upstream
revision `def2d90ed133fc0c052478dcbe6663295cdf8c21`. The reviewed RV-Bench
patch is SHA-256 `f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee`.
The release flat config at `bc479527debe00bee704f16a86b2ae739114adad`
is SHA-256 `594b84f63b5525102d5f650a1ceb336ee51155862794f586cefab124ed4915fe`.
All nine prepared RTL bytes matched the existing
[qualified input pins](artifacts/riscv_fpga_qualified_discovery_inputs.json)
before the probes and after them. Verilator was 5.054 at `/usr/bin/verilator`,
SHA-256 `d74a5f9cbe9665135fcdcfe2415894e26951d98eb5f01621c38955e6845003d9`.
No RTL, target, metric, or board file was changed.

The following commands ran from the prepared source root. Their common
Discover lint arguments were exactly
`/usr/bin/verilator --lint-only -Wall -Wno-fatal --no-timing -Wno-PROCASSWIRE --relative-includes --language 1800-2017 --sv --top-module riscv -Isrc -DPROCESSOR_CI`.
The one-file command appended `src/ciscv.v`, matching the authored `sim_files`.
The nine-file command appended `src/spi.v src/peripherals.v src/rom.v src/ram.v src/memory_bus.v src/ciscv.v src/eeprom.v src/mandelbrot.v src/uart.v`, matching legacy `files` and the [unpublished neutral candidate](artifacts/riscv_fpga_unpublished_neutral_candidate.json)
(SHA-256 `394b9eaa99c40dcc23482ac2361e0c9b0b9fd4368e3edaeeb8a4ce5d2116aa00`).
Both exited 0 with no `%Error` and 66 warning entries in the same categories;
these warnings remain RTL diagnostics, not source membership proof.

| Direct lint | stdout SHA-256 | stderr SHA-256 |
| --- | --- | --- |
| Authored one-file argv | `cc166360cf869a42714e923a4e46c5eda34df2005c8870c3fcef1c78c25d1c0a` | `fce7428c298057e4777101ab1d135b079de3b1a98d4d9d972f2805bd47e3d0a2` |
| Legacy nine-file argv | `951cc3d218dacb17726e7393243ae0f18727e3b1663f0f3ac79e4ed1c936a6fb` | `880d334c4052c3f0d33ee431ab424a7341d31dd235dc8689e9c565ae26e57a5d` |

A second one-file lint added `--MMD --Mdir <isolated cache directory>`;
its Verilator dependency file, SHA-256
`62017197bd579f080fbf80e75ba67879ae1effd9b1184630d228c0150c6860d2`,
lists `src/ciscv.v`, `src/eeprom.v`, and `src/mandelbrot.v` as the only
opened core RTL. Verilator found the latter two via `-Isrc` module lookup;
they are not textual `` `include`` entries. An explicit three-file command
with the same lint arguments and dependency flags also exited 0, produced
66 warnings in the same categories, and listed exactly those three RTL
members (dependency file SHA-256
`ca720e955fa00aef63472158ac457f234fd6649b1229f6003fe02c21f3317db6`).
The one-file and explicit-three-file raw warnings differ only in Verilator
“included from ciscv.v” context notes. Local raw logs and the machine receipt
are retained under
`/home/gabcro/.cache/processorci-perf/riscv-fpga-simulation-base-lint-20261218/`.

## Decision

The nine-file list is **simulation lint compatible** at these pinned bytes,
but it is not the unique or minimal simulation closure: the one-file authored
argv already opens the same three core modules as the selected FPGA final
job. A complete, explicit three-file simulation base is therefore also
lint compatible. If Discover deliberately chooses the nine-file base, the
selected FPGA final job can be expressed as the existing six exclusions.
If Discover instead chooses the explicit three-file closure, FPGA metrics
needs no core file delta; the no-define ASIC final list would require six
additional core files and an order decision. A one-file neutral base would
hide two implicit providers and should not be called a complete source list.

The existing Perf `adapt_discover_input` rejects the reviewed patched checkout
with `tracked_source_dirty` before replaying lint: its `source_revision`
remains the upstream commit while the reviewed patch changes tracked RTL.
There is no accepted Discover report for this exact nine-file simulation
selection and no published riscv_fpga neutral base. Thus neither the six
exclusions nor the alternate three-file-base delta is publishable yet.
Admission needs a preparation-aware, byte-pinned Discover input or a clean
prepared revision, followed by independent choice of the neutral base and
resolution against the already checked three-file FPGA and nine-file ASIC
final inputs. The original ASIC Slang run stopped on an RTL diagnostic;
its later mapped result used an unpublished private correction and does not
change this source-selection decision. The frozen Phase 0 checks are unchanged.
