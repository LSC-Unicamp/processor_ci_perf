# PicoRV32 FPGA metrics prelaunch guard

The [current metrics final-job receipt](picorv32-current-metrics-final-job.md)
pins one PicoRV32 source, an unpublished no-delta effective job and a local
Colorlight i9 target candidate. `core.metrics_prelaunch` now provides a pure
guard for a prospective run with that selection. It retains the core top
`picorv32`, exact ordered RTL membership and source bytes, Yosys frontend,
ABC9 mapping, 25 MHz board constraint bytes, Perf entry and template bytes,
Python/Yosys/nextpnr executable bytes, and the exact projected CLI argv. It
uses `capture_source_snapshot` and `verify_source_snapshot`; a changed target
profile digest, source, stage order, constraint, tool or actual argv rejects
before the caller launches a subprocess.

The [selected local receipt](artifacts/picorv32_metrics_prelaunch_receipt.json)
was captured and verified against the current PicoRV32 checkout, current Perf
worktree, and installed tools without running synthesis. Its SHA-256 is
`8c46c013d5840b07056bbfc4d7cf17efa7c2a2623cf058908435f135065a3a83`.
The effective-job digest is
`8e61d378540cc5be1d8b748f5ed9e6378a484785699017daad58818c18b5a9bd`.
The receipt has absolute local paths, so a future job must capture and review
its own receipt for its source tree and tools. The saved successful metrics
run predates this guard; it must not be described as having used it.

One focused mutation test checks the unchanged projection, then rejects
changed source bytes, the LPF, Yosys binary, target-profile selection and
`--top` argv. The directly implicated source-receipt test also passed:
`3 passed` total, plus syntax and diff checks. The legacy CLI remains
unchanged. This is a reusable prelaunch component, not a production CLI gate
or proof of the ASIC or hardware source closure. P0D-03 remains open until a
reviewed final-job route calls the guard before launch and its complete
stage receipt is checked; the frozen checklist is unchanged.
