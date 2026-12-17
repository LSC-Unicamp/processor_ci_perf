# Discovery-gap recheck on the pinned matrix

The [failure attribution](32-core-failure-attribution.md) separated discovery
limits from RTL and config defects. This change adds four explicit discovery
capabilities: space-free aliases for checked Yosys paths containing spaces;
preprocessor-stack attribution and hashes for modules supplied by textual
includes; a checked Verilog-2005 or SystemVerilog language profile with
single-unit Slang mode; and a Slang graph route for SystemVerilog that native
Yosys cannot parse. Existing Yosys calls keep their default profile. A
single-unit Slang graph conservatively retains the full candidate pool because
Slang does not permit trimmed dependency output in that mode. If the optional
Yosys Slang hierarchy pass cannot map providers, the receipt marks provider
mapping incomplete instead of inventing replacements.

The stage-discovery input accepts explicit `graph_frontend`,
`language_standard`, `single_unit` (graph), and `frontend_single_unit` (checked
frontend) fields. The checked-job bundle carries the same fields in an
optional per-stage `frontend_profile`, pinned by the bundle digest; callers
must review that profile against the source job. This keeps a Verilog-2005
Yosys graph and a single-unit Slang checked frontend distinct, as PipyV
requires.

The [machine rerun](artifacts/core_universe_discovery_gap_rerun.json) checked
the same config SHA-256, checkout HEAD and every candidate source hash before
and after each case. All eight rows use the fixed top and pinned source pool
from the original cohort receipts; no core RTL or config was edited.

| Core | New graph result | Checked frontend and remaining boundary |
| --- | --- | --- |
| Evensgn | Passed, 13 candidates; `simple_ram.v` is pinned as a module provider included by `cache.v` | Slang rejects mixed timescale declarations; Yosys `check -assert` reports 18 structural problems. |
| RV32IC-CPU | Space-containing paths are accepted and parsed in Verilog-2005 mode; graph then rejects | Its `Memory.v` uses an unavailable absolute Windows `readmemh` path. This is a source portability blocker. |
| PipyV | Passed, 14 selected | Slang passes with `--std 1364-2005 --single-unit`. Its separate Yosys structural run still reports 32 problems, including the reviewed undriven debug output. |
| RS5 | Passed with all 19 candidates retained conservatively | Slang passes with `--single-unit`; source reduction and any replacement decision still require review. |
| Grande-Risco-5 | Passed with 17 trimmed files | Checked Slang frontend passes; this is syntax/elaboration input evidence, not synthesis or behavior. |
| RISCVPipelinedProcessor | Passed with 22 trimmed files | Checked Slang frontend passes under the pinned SystemVerilog dialect. |
| RV12 | Passed with 29 trimmed files | Checked Slang frontend passes. The optional Yosys Slang hierarchy pass fails internally, so module-provider hints are unavailable and must be reviewed. |
| Minimax | Still rejected by Slang graph | Source uses `PC_BITS` and `oshift` before declaration; native Yosys also cannot parse its streaming concatenation. |

These reruns resolve the identified algorithm entry points and expose the next
source or tool boundaries without weakening the structural oracle. A graph
pass or Slang frontend pass does not establish ASIC or FPGA stage success.
The frozen Phase 0 checklist is unchanged.

The later [parser-gap rerun](remaining-discovery-algorithm-gaps.md) recovers
AdamRiscv's source graph without process lowering and RV12's definition
origins through standalone Slang. Bounded single-unit AST comparison also
produces reviewed RS5 and NF5 source-list candidates while retaining consumed
headers separately.
