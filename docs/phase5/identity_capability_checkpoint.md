# Phase 5A measurement identity and target capability checkpoint

This checkpoint covers frozen P5A-01 and P5A-02. The selected ASIC and FPGA
services now attach a `measurement_profile/v1` to each new typed service
result, including partial or failed results. They derive it from a verified
effective-job plan, saved inspection, typed raw-report result and execution
receipt. The existing CLI routes and archived raw receipts are preserved.

## Measurement identity

`core/phase5_measurement_profile.py` validates the plan's
`neutral_digest` and `target_digest` as SHA-256 identities and rejects a
different inspection or normalized-result identity. The neutral digest
includes the selected source and parameter job; the target digest binds its
versioned target profile. The profile carries the checked config key and top,
bare-core versus full-integration boundary, reached implementation stage,
backend, target part or PDK and corner, the requested clock objective,
tool versions, frontend and selected mapping engine. The shared methodology
annotation supplies constraint coverage, activity, memory-model fidelity,
method and structural-preservation evidence. Missing dimensions stay `null`.
The report parser name/version is copied from normalized parser provenance
when the parser supplies it.

Qualification levels are independent dimensions. Measured ASIC cell area or
FPGA resources can produce `area_only`; timing needs both a measured raw
timing result and verified selected-clock coverage. A qualified raw power
result adds `vectorless_power` or `activity_qualified_power` according to its
pinned activity source. Missing reports produce an empty level list and
`missing_typed_metric`, even when the plan identity is known. The profile is
an identity and qualification envelope; it does not itself prove functional
equivalence or all timing paths.

The selected PicoRV32 Phase 3 partial-plan fixture proves source, target,
part, 25 MHz objective, Yosys frontend, ABC9 and pinned tool-version
extraction without starting synthesis. A changed target inspection or result
source digest is rejected. Synthesis-only resources retain `area_only` while
timing and power remain unavailable.

## Versioned capability matrix

[The v1 matrix](../../profiles/measurement_capabilities/v1.json) is a
2026-12-19 selected-host and checked-job snapshot, SHA-256
`89082b6d76ae063dc60b77f65f5f4aff8395678826027530192e802938be4a47`.
It distinguishes advertised, installed, build-capable, metrics-capable,
bitstream-capable and board-tested status for seven exact backend/target
pairs. The ECP5 core-only metrics target has placed utilization and
clock-only out-of-context timing support; the ECP5 hardware target has a
bitstream but no qualified metrics parser or physical board test. The
NEORV32 ECP5 target has synthesis-only utilization. The two ORFS/ASAP7
entries distinguish finish-stage Pico metrics from synthesis-only
`riscv_fpga` macro area. These statuses do not transfer to unlisted cores.

The [installation probe](vivado_install_probe.json) found Vivado ML Standard
2024.2 registered on an external NTFS volume. After that volume was mounted,
the binary reported SW Build 5239630 and the [selected neutral PicoRV32
job](vivado_selected_checkpoint.md) obtained a synthesis license and reached
route. Its version-bound parser qualifies only this bare-core report set:
utilization, internal-clock timing with unbound I/O delay paths, and
vectorless power. The generic Phase 1 result remains partial until backend
observations are attached.
`/usr/bin/gw_sh` resolves
to `/opt/gowin-eda-edu-ide/bin/gw_sh`, SHA-256
`9dce00756a67283dbf8d04cbeb3cc81ae43c352cc7af1555d830b7ca6beb1f4a`;
that is executable presence only, not a qualified Gowin build. Gowin's
current `report()` implementation is empty. `metric_capability` therefore
returns `unsupported` with `missing_report_implementation` for Gowin
metrics; unlisted targets also return explicit unsupported reasons. A capability decision is separate from an individual
result's qualification level.

Three focused identity/capability tests pass. The directly implicated ASIC
service, macro service and FPGA parser boundary tests pass alongside them;
no new synthesis, board or broad regression run was needed. P5A-03 and the
remaining Phase 5 checks require their own evidence before Phase 5 closure.
