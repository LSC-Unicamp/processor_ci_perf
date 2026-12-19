# Phase 4 hardware MCP repair boundary

The hardware-specific CLI and MCP service now expose inspect, plan, start,
status, result, classify, propose, and replay over the same selected Perf job.
The MCP adapter delegates to the CLI; it does not run synthesis or a board
loader itself.

Classification requires a terminal build, its exact saved execution receipt,
and byte-pinned stdout and stderr. The default failed-build code is
`build_stage_failure`, with the first incomplete synthesis/place/route/pack
stage and no automatic repair. An operator may select `bad_wrapper_binding`
only in the fixed catalog, tied to the exact build ID, execution receipt,
stage, and first diagnostic line. That code names the Wrapper owner and
produces a candidate-only source repair proposal.

Replay requires a separate catalogued target, its supported inspection, a
byte-pinned review receipt, a new build ID and unused scratch directory. The
review must name exactly one changed source or target axis. Axis digests cover
the effective job or target plus their corresponding staged files, so a
changed Wrapper or constraint cannot hide behind an unchanged neutral digest.
The board and hardware variant remain fixed. A failed build may have a null
hardware digest; hardware-axis replay still requires a real bitstream digest.
The original execution and identity receipts remain in the original job
directory, and the new job receives a separate replay admission receipt.

The selected Phase 4 job currently has no qualified Wrapper report, so this
source-only API does not authorize its hardware build. Board programming,
serial communication, and physical workload outcomes remain outside this
Perf repair route. The focused pure tests exercise a reviewed source replay,
an unreviewed diagnostic rejection, and null-hardware fail-closed behavior;
no compiler, simulator, board loader, or physical board was used.
