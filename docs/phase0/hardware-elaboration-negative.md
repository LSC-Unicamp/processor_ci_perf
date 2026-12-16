# Phase 0C PicoRV32 hardware elaboration: negative result

One bounded, source-pinned Yosys frontend invocation tested the current
PicoRV32 `fpga_top` hardware graph. It reached `hierarchy -check` but failed
`check -assert`. This is a first blocker for P0C-02, not an accepted hardware
stage or a basis for a new core source delta. The frozen checklist is unchanged.

## Inputs and command

The [ordered input manifest](artifacts/picorv32_hardware_inputs.json) lists
the 16 existing RTL files in the saved executed legacy hardware command's
order, with current SHA-256 and size. It includes the prepared PicoRV32 core,
its `processorci_top` wrapper, Controller RTL, `fpga_top` and the shared
adapters. The core source is at commit
`87c89acc18994c8cf9a2311e871818e87d304568`; the Controller checkout is
at `e4e604b35d5c64bb0c1dde7378636465841cf9f1`. RV-Bench is at
`2125bef2ec73438c7b74fc8950abdac8af4b0319`; its only reported dirty
submodule is `tools/inspector`, outside this input set. The Perf source is
the accepted `6ad9430` worktree. All 16 RTL hashes and the generated header
hash passed checks both before and after the run.

The exact [Yosys script](artifacts/picorv32_hardware_yosys.ys) reads the
ordered files as SystemVerilog with the isolated generated-header directory
as its include path, then runs `hierarchy -check -top fpga_top`, `proc`,
`check -assert` and `stat`. The generated `colorlight_i9`
[`processor_ci_defines.vh`](artifacts/processor_ci_defines.vh.gz) is stored
gzip-compressed to preserve its original bytes, including source whitespace.
It was generated from the pinned Perf `core/board_defines.py` mapping and had
SHA-256 `3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d`.

```text
/usr/bin/time -v -o docs/phase0/artifacts/picorv32_hardware_yosys.time \
  timeout 120 /home/gabcro/Code/Processor_CI/RV-Bench/toolchain/oss-cad-suite/bin/yosys \
  -Q -l docs/phase0/artifacts/picorv32_hardware_yosys.log \
  -s docs/phase0/artifacts/picorv32_hardware_yosys.ys
```

Yosys was `0.69+274` (`7513f8df8`). At launch, the host reported
12,391,236 KiB MemAvailable and 4.3 GiB free in `/tmp`. The single run
finished in 0.15 s, peak process RSS 37,832 KiB, exit 1. The
[GNU Time record](artifacts/picorv32_hardware_yosys.time),
[compressed raw log](artifacts/picorv32_hardware_yosys.log.gz), and
[stderr](artifacts/picorv32_hardware_yosys.stderr) are retained. No
place/route or bitstream command ran.

| Committed artifact | SHA-256 |
| --- | --- |
| Ordered input manifest | `c2e8201c801b17a789bb210a145bd7fa76a1406818e64cc0527eecdfc0622c52` |
| Yosys script | `51be3c54953f6f1e2d3ce3eb09d3d471aa370ac009ba5bdd05d048107c59f33e` |
| Compressed generated header | `8cbefdd15f1f74a645916706a1ba0a9bf6159111656c6e148d73d0a92278bfe5` |
| Compressed raw log | `064751560bcbe3d3c069762faf4249576ccbc12c2424792cab5a98389ed00d1a` |
| GNU Time record | `d5e700fd17c4d1eaf2f528e1a93f9cc454c10b7473ce464bb061c518d2554a53` |
| Stderr | `19657b9dccf6eb8450267e1ed2dbdf4243860919dc414e7d85939fbce50c3ef9` |

## First observed boundary

`hierarchy -check` selected `fpga_top` and resolved `processorci_top`, a
parameterized `Controller`, and a parameterized primary `Memory`; it reported
no missing module at that step. `proc` completed. `check -assert` then
reported **35 problems** and aborted before `stat`:

| Affected net | Source-backed observation |
| --- | --- |
| `processorci_top.miso` | The wrapper exposes `miso` and connects it to Controller `.miso_o`, but that Controller port is declared as an input. The emitted net has no driver. The interface owner must review direction and binding. |
| `Controller.intr_o` | The Controller output is connected to the wrapper interrupt output but has no driver in this selected graph. |
| `Controller.data_memory_ack` | A single-memory build leaves the data memory branch outside `ENABLE_SECOND_MEMORY`, while interpreter response logic still selects `data_memory_ack` for upper addresses. |
| `Controller.data_memory_read_data[31:0]` | The same unguarded interpreter read-data selection uses an undriven 32-bit data memory bus in the single-memory graph. |

This count is one `miso`, one interrupt, one ACK and 32 read-data bits. The
raw log shows `Top module: \\fpga_top`, then the exact warnings and
`ERROR: Found 35 problems in 'check -assert'`. It does not contain final
memory statistics or prove clock constraint binding, black-box absence under
later synthesis passes, or behavioral correctness. The previous archived
hardware result reported success under different source/tool circumstances;
it cannot override this pinned current failure.

The Controller owns the single-memory interpreter branch and interrupt
logic. The `miso` direction/binding crosses the Wrapper and Controller
interface and needs joint review. These are integration assets outside the
core's `fpga_hardware` source-set delta. P0C-02 remains unchecked until a
reviewed source correction and a new real elaboration establish a clean
graph; no correction or repeat heavy run was made here.
