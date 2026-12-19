# Proposed 30-core Perf evidence corpus

This is an input audit and run order, not a new qualification result or a
change to the frozen roadmap. The exact selection is in
[real_core_30_selection.csv](real_core_30_selection.csv). Each row pins the
release config SHA-256, locked source revision, fixed top, configured source
count, source suffixes, preparation recipe, and first question to test.

## Selection basis

- RV-Bench release commit: `bc479527debe00bee704f16a86b2ae739114adad`.
  Its `config/release-selection-v1.3.json` SHA-256 is
  `b6687a8ccd9358d067b5706ca547430fa0d2a8113e37276fd48066a5938b998e`;
  its `config/cores_lock.csv` SHA-256 is
  `8a35818288b463d8633235542008fc43e4a3bbfc9bf21446455ad651023fed2b`.
- The [202-config inventory](../phase0/release_inventory.md) supplied the
  candidate universe. Nineteen selections have earlier evidence in the
  [32-core discovery review](../phase0/32-core-discovery-universe.md) and its
  [gap rerun](../phase0/32-core-discovery-gap-recheck.md); eleven add source
  shapes those probes did not cover. There are 30 distinct config keys, source
  folders and repository URLs, with no min/max variant of one core counted twice.
- The local source checkout HEAD matches the release lock for every row, and
  each has no tracked edits. This checks revision identity only. Existing
  files must still be hashed after any reviewed patch or generator step.
  Twenty-eight configured `files` lists are present in those checkouts.
  VeeR-EL2 is missing `config/common_defines.vh`; CVA6 is missing 160
  Bender-managed configured files and 161 simulation-list files.
- The 30 lists contain 1,128 source entries: 18 Verilog-only, six
  SystemVerilog-only, three VHDL-only, and three mixed suffix sets. Suffixes
  describe the listed files, not an independently checked compile dialect.
  Fourteen lock rows specify a patch; three configs specify a generation
  command. Those recipes require their own byte and provenance checks.

## Selected configs and first questions

| # | Config | Distinct evidence question | First run boundary |
| ---: | --- | --- | --- |
| 1 | `picorv32` | Existing no-delta ASIC, FPGA metrics and hardware control. | Recheck one [selected plan](../phase0/checkpoint.md), then a bounded final job. |
| 2 | `RISCuinho` | Different ASIC/FPGA source lists, FPGA exclusion and define. | Replay the reviewed patch and [stage delta](../phase0/riscuinho-automatic-stage-discovery.md). |
| 3 | `riscv_fpga` | FPGA define, substituted source and ROM inputs. | Recheck the [final compile-input comparison](../phase0/riscv-fpga-second-core-final-inputs.md). |
| 4 | `riscv_pipeline` | ModelSim/Vivado `dmem` provider variants under one top. | Check exact duplicate-provider resolution from the [variant review](../phase0/riscv-pipeline-source-variant-qualification.md). |
| 5 | `e603_hbird` | ASIC RAM source and technology-library provenance. | Replay the [exact delta and target boundary](../phase0/e603-target-qualification-checkpoint.md) in disk-backed scratch. |
| 6 | `Hazard3` | Six consumed headers on a trimmed source graph. | Recheck source and both frontend input sets. |
| 7 | `KianV` | Authored defines and a header opened only by Slang. | Check frontend-specific header closure. |
| 8 | `tinyriscv` | Reachable graph with an undriven CLINT port. | Preserve the structural rejection and classify its owner. |
| 9 | `Pequeno-Risco-5` | Ordinary ten-file pass control. | Graph and both checked frontends. |
| 10 | `SparrowRV` | Nine selected sources from eleven configured. | Verify exclusion remains top- and define-specific. |
| 11 | `Stardusten_riscv` | One-file simulation subset versus twelve configured files. | Compare simulation and stage input receipts. |
| 12 | `PipyV` | Verilog-2005 single-unit mode. | Carry dialect to graph and Slang; retain its structural failure separately. |
| 13 | `RS5` | SystemVerilog packages and single-unit reduction. | Recheck the twelve-of-nineteen [AST candidate](../phase0/remaining-discovery-algorithm-gaps.md). |
| 14 | `RV12` | Slang graph and definition-origin fallback. | Recheck AST origins when Yosys Slang hierarchy fails. |
| 15 | `RV32IC-CPU` | Source paths with spaces and an absolute Windows image path. | Confirm path handling, then fail closed on the image dependency. |
| 16 | `Evensgn_RISC-V-CPU` | Module definition supplied through a textual include. | Attribute and hash the include provider; retain structural diagnostics. |
| 17 | `Grande-Risco-5` | SystemVerilog graph fallback and empty authored `sim_files`. | Prove the actual simulation input before any synthesis claim. |
| 18 | `NF5` | Macro and loop-limit diagnostics with an included header. | Recheck single-unit AST selection and header pin. |
| 19 | `Anfield` | Test-only DPI import and missing macro. | Separate preparation/define errors from frontend capability. |
| 20 | `ibex` | Eight simulation files versus 58 synthesis files and primitive models. | Check the [source graph](../phase0/ibex-active-define-source-graph-probe.md) under exact parameters and defines. |
| 21 | `neorv32` | Single-library VHDL selected metrics job. | Use its [published-source metrics path](../phase3/neorv32_published_selected_run.md) as a VHDL control. |
| 22 | `NOEL-V` | 108 ordered files in three VHDL libraries. | Replay [GHDL library elaboration](../phase0/noelv-multilibrary-graph.md); classify unbound technology cells. |
| 23 | `ReonV` | A second large, parameterized VHDL library graph. | Establish an exact GHDL source/library/parameter receipt. |
| 24 | `VexRiscv` | Generated single RTL output from eleven authored inputs. | Replay SBT preparation and hash generated bytes before stage selection. |
| 25 | `Aquila` | A source-bound `uartboot.mem` image. | Check image existence, hash and staging for the chosen target. |
| 26 | `scr1` | Slang multi-unit option and FPGA latch setting. | Check both frontend projection and target treatment. |
| 27 | `e203_hbirdv2` | ASIC Slang frontend flags. | Compare configured flags with the final ASIC command. |
| 28 | `cv32e40p` | SystemVerilog and FPGA latch setting. | Check the latch profile and retained design graph. |
| 29 | `Cores-VeeR-EL2` | Perl-generated header and mixed Verilog/SystemVerilog list. | Prepare and pin the missing header before a frontend run. |
| 30 | `cva6` | Large Bender-managed dependency closure and differing simulation list. | Prepare and pin missing dependencies before any frontend run. |

Rows 6–19 retain their earlier source and diagnostic evidence in the
[32-core review](../phase0/32-core-failure-attribution.md). A graph pass is
not a target synthesis pass; the known source and frontend failures remain
valid diagnostic cases rather than expected successful jobs.

## Admission before running the 30

1. Recreate each config from the release commit and prepare its locked source
   revision. Apply a lock-recorded patch or generator only in an isolated
   checkout; record the recipe, output hashes, selected source order, includes,
   defines, parameters and fixed top. The current clean checkout is not a
   substitute for a patched or generated receipt.
2. Require a successful simulation lint input or classify the exact reason it
   cannot be established. Keep graph selection, Yosys/Slang structural checks,
   GHDL analysis, target synthesis and processor behavior as separate outcomes.
   In particular, the current general config-to-stage adapter does not admit
   VHDL, selected parameters or arbitrary stage flags; those cases must report
   an explicit capability gap until a reviewed route exists.
3. Run the source-discovery and diagnostic route first. Only after exact source
   and target binding should an ASIC, FPGA metrics or hardware MCP catalog
   expose `inspect`, `plan`, `start`, result and bounded repair for that case.
   Existing target profiles are selected examples, not a default target for all
   30. Do not interpret `unsupported` as a failed core or a repair proposal as
   an accepted RTL change.
4. Record an outcome for every attempted config, including source/config error,
   frontend limitation, unavailable target and resource stop. Compare CLI and
   MCP plans and final commands where a selected job exists. The aim is 30
   honest real-core outcomes, not 30 forced synthesis passes or CPU correctness
   claims. No workload or board run is implied by this audit.

Reserve `RISC-V_Angelo` as a plain Verilog control, `T13x` as a smaller VHDL
alternative, `yarvi` as a second image case, and `NaxRiscv` as another
generated-source case if a selected checkout cannot be prepared. A replacement
must be recorded with its config hash and reason; it must not silently change
the 30-row denominator.
