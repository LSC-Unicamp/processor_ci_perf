# Phase 0A: pinned release inventory and candidate matrix

This is a read-only inventory for P0A-02 and a proposed P0A-03 matrix. It
does not close either check, establish a neutral synthesis stage, or certify
any final Perf job.

## Input and reproduction

- RV-Bench release selection: commit
  `bc479527debe00bee704f16a86b2ae739114adad`,
  `config/release-selection-v1.3.json`, SHA-256
  `b6687a8ccd9358d067b5706ca547430fa0d2a8113e37276fd48066a5938b998e`.
- The 202 selected `config/cores/<key>.json` bytes are read from that commit
  with `git show`. The checked-out RV-Bench tree currently has a different
  selection and is not the inventory input.
- Run `python scripts/phase0_inventory.py --repo /path/to/RV-Bench >
  docs/phase0/release_inventory.json`. The checked-in JSON contains the
  exact config-blob hashes and field presence for every selected key. The
  script runs no preparation, compiler, synthesis or hardware command.

The manifest names **202 unique keys**, and all 202 config blobs exist at
the pinned commit. Their `files` lists contain 7,487 path entries and 217
explicit VHDL library entries. All 202 lists are nonempty. This is an
inventory of declarations, not a proof that the paths resolve in prepared
source trees or elaborate for synthesis.

The JSON's `unresolved_entries` gives exact selected keys by input boundary:
27 differing simulation lists, 2 metrics exclusions, 3 metrics define sets,
2 memory-image maps, 50 generated or authored-source inputs, 6 VHDL-library
cases and 17 synthesis frontend-option cases. These groups overlap. Every
selected config still needs stage-specific source closure before synthesis.

| Field or relationship | Selected configs | Interpretation |
| --- | ---: | --- |
| `sim_files` present | 40 | 27 differ from `files`, 13 are equal; 162 omit the field. Six present lists are empty. |
| `include_dirs` present | 180 | 141 nonempty; directories and textual includes still need stage-specific resolution. |
| `synth_fpga_metrics_exclude_files` | 2 | RISCuinho and e603_hbird need reviewed metrics exclusions. |
| `synth_fpga_metrics_defines` | 3 | RISCuinho, e603_hbird and riscv_fpga need checked stage defines. |
| General `defines` | 14 | Presence alone does not show the effective frontend argv. |
| `synth_memory_images` | 2 | Aquila and yarvi need source-bound image staging. |
| `pre_script` / `source_files` | 44 / 50 | Preparation recipes and authored generator inputs; generated output hashes remain uncaptured here. |
| `parameters` / `work_library` | 28 / 6 | Includes empty parameter maps and single-library VHDL entries. |
| `synth_fpga_latches` / `synth_fpga_slang_args` | 6 / 4 | Target or frontend-sensitive inputs for later inspection. |
| `synth_slang_args` | 7 | ASIC frontend options require final argv comparison. |
| `synth_fpga_slang_multi_unit` / `synth_fpga_slang_top_interface_ports` | 1 / 2 | FPGA compilation-unit and top-interface options require frontend review. |
| `synth_hardware_frontend` | 1 | picorv32 explicitly requests `yosys` in this legacy config. |
| `two_memory` true / false / absent | 133 / 50 / 19 | Legacy declaration only; hardware request roles require checked source and Wrapper evidence. |

## Pinned representative candidates

These seven entries cover distinct inventory risks before real-tool work.
“Planned scope” is where Phase 0 should inspect the case; it is not a passing
compile, a final source graph or a promise to run every listed stage.

| Key and config SHA-256 | Planned scope | Why selected; unresolved input |
| --- | --- | --- |
| `picorv32` `5d1ebde8a445dccafb619c42a8c10780b9bbcf96d79c13728da13091216d50d1` | ASIC, FPGA metrics, hardware | One-file Verilog, single request path, explicit `synth_hardware_frontend=yosys`; hardware still needs Wrapper/Controller and target assets. |
| `ibex` `4bd90ca5fcb2b824fa41ce89616d113f8dcf261daa4e0c873edca06c55b12216` | ASIC, FPGA metrics, hardware | 58-file SV list, eight-file `sim_files`, dual request path, selected parameters, and `prim_ram_1p`/clock primitive models. Discover publishes a neutral v1 base at source revision `19592a1fc7ba7e85427906cd4d86b8356b91a45d`, but no ASIC/FPGA stage delta or executed Perf final-job receipt. |
| `neorv32` `ad10a5c0ee6c4495931137c37816c0008f761fe711fd376cab870f9f68bafc87` | ASIC, FPGA metrics | 20 VHDL files and `work_library=neorv32`; library and generic bindings need actual frontend evidence. |
| `NOEL-V` `69221156a25d9e99ed9a0dde77d561cee344f16330918a991348203854f503b8` | ASIC, FPGA metrics (source graph first) | 108 files with explicit per-file VHDL library entries; multi-library ordering and binding remain to be checked before a real job. |
| `VexRiscv` `0b93b78d9e513a3dc690a4b1ab4616cf1e240725966b4d42f13a3f72b9c05ce6` | ASIC, FPGA metrics (generated-source graph first) | One listed generated RTL output, 11 authored `source_files`, a `pre_script`, and nonempty selected parameters. Output existence/hash and reproducible preparation are unresolved. |
| `RISCuinho` `ba07b6317c5f4a4754468b7e5590960bdafeb36f8d199f4d2e2c7d48940672c3` | FPGA metrics | The metrics route declares both an exclusion and define. Verify their actual source and frontend effect before a neutral stage delta. |
| `Aquila` `5cfef5d34d1811590973eb966f33e1f5f099b7c6578d31c13fa822cc2dae959e` | FPGA metrics, hardware | Declares `uartboot.mem` at `hw/ip_repo/aquila/hdl/mem/uartboot.mem`; target-side image staging and hash must be checked. |

## Evidence still required

P0A-01 needs the actual preparation recipe, source revision and generated
output hashes for each selected real-tool job, followed by the final ordered
RTL inputs, target assets, frontend and exact argv of an **executed** legacy
ASIC, FPGA metrics and hardware command. This inventory captures authored
config bytes only. The published Ibex neutral base is v1 and has a
simulation-only stage adjustment; it cannot serve as proof of ASIC or FPGA
source closure. The 27 differing `sim_files` cases require individual
classification; the 162 omissions do not mean simulation and synthesis are
equal. NOEL-V and VexRiscv remain source/preparation checks until their
multi-library or generated outputs are pinned. Board, Controller and
Wrapper assets belong to target/integration receipts, not core source deltas.
