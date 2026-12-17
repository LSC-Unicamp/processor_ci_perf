# Discovery-matrix failure attribution

The [32-core universe](32-core-discovery-universe.md) records whether each
fixed-top graph and checked frontend completed. Two independent source
reviews classified the 24 new cases against their pinned configs and RTL:
[cohort A](artifacts/core_universe_review_a.json) and
[cohort B](artifacts/core_universe_review_b.json). These reviews distinguish
source or job defects from limits of the current discovery implementation.
They do not turn a graph rejection into a passing stage qualification.

| Primary boundary | New cores and evidence |
| --- | --- |
| Graph and both checked frontends pass | Pequeno-Risco-5, RISC-V_Angelo, RISCV_Single_Cycle, SparrowRV, Stardusten_riscv. |
| Discovery path or provenance limit | Evensgn's `cache.v` includes `simple_ram.v`, which defines a module outside the candidate list; RV32IC-CPU has the valid configured path `RTL/Other Units/ClkDiv.v`, rejected by the safe-token rule before tool execution. |
| Missing language or compilation-unit profile | PipyV's config specifies Verilog-2005, while the generic checked frontend invokes SystemVerilog; Slang passes with `--std 1364-2005 --single-unit`. RS5 also needs a single compilation unit to avoid duplicate package definitions. PipyV separately has an undriven debug output. |
| Native Yosys graph-parser limit | Grande-Risco-5, RISCVPipelinedProcessor and RV12 use SystemVerilog constructs rejected by Yosys `read_verilog`; their configured lists pass a direct Slang check. RS5's package import and Minimax's streaming concatenation also exceed that parser. This is a backend coverage limit, not proof that those constructs are invalid RTL. |
| Source or configured-list defect | AUK-V-Aethia has an undeclared signal accepted by Yosys as an implicit net; Baby-Risco-5 procedurally assigns an output declared as a net; Fahad omits an instantiated `InstructionMemory` file from `files`; Fede997 configures a testbench with `$stop`; Ridecore has an undriven 32-bit `pc_mul`; Risco-5 uses `UNALIGNED_ENABLE` for declarations and `UNALIGNED_EN` for their drivers; SprintRV has syntax and port-binding errors. |
| Mixed source and frontend boundary | AdamRiscv's reset/flush process is rejected by Yosys as multiple edge-sensitive events; Anfield enables a test-only DPI import and has a missing macro in the direct Slang run; NF5 exceeds Yosys's loop-unroll limit and lacks a macro for Slang; Minimax also has Slang forward-reference errors. RudolV passes Yosys but Slang rejects a parameter used before declaration. PipyV's separate debug output is undriven. |

Cohort B ran some direct frontend diagnostics on the **full configured list**
after graph rejection. Those runs help identify language and source issues;
they are not checks of a graph-selected list. Slang parse success alone also
does not imply Yosys `check -assert` success or functional correctness.

The eight earlier cores provide further boundaries: PicoRV32 and Hazard3
pass their selected frontend checks; RISCuinho and riscv_fpga have separately
reviewed stage deltas; e603 needs an explicit library parser model for graph
selection; riscv_pipeline exposed a non-UTF-8 receipt bug that was fixed and
still has an undriven signal; KianV's Slang frontend opens one more header
than Yosys; and [TinyRV](tinyriscv-yosys-failure.md) has one undriven CLINT
read-address port behind its 32 Yosys warnings.

The immediate discovery work is to represent textual-include module
provenance, safely encode source paths with spaces, carry the checked dialect
and compilation-unit mode, and select a capable graph frontend for the
SystemVerilog profiles. Each change needs an exact pinned case and a
fail-closed regression. The source defects require separate core or config
review; weakening the structural check would hide them. The frozen Phase 0
checklist is unchanged.

The [pinned discovery-gap recheck](32-core-discovery-gap-recheck.md) applies
explicit frontend profiles and records the new graph and checked-frontend
outcomes for the affected cores.
