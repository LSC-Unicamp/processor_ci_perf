# Phase 1A neutral input and target checkpoint

The `core.phase1_inputs.resolve_inputs` boundary accepts a v1.1 or v1.2 neutral
core config, an explicit `perf-target-profile` v1 profile, one stage, and
separate prepared source and target roots. It invokes the shared configuration
contracts resolver. The receipt retains the effective job with its ordered
source set, top, selected parameters, stage options, VHDL libraries, and field
provenance. It joins that job digest to the target profile digest. Legacy flat
configs and target profiles with source, top, or design overrides are rejected.

The target profile declares a backend, frontend version, platform, clock
objective, limits, and byte-pinned target assets including a constraint. The
frontend executable and final argv belong to Phase 1B. `verify_inputs`
re-resolves and hashes the config, optional parameter catalog, selected source
files, generated files, and target assets before a tool launch. Revision and
reviewed patch checks reuse the Phase 0 source preparation guard. The source
snapshot retains authored sources separately from ordered stage RTL.

Focused source-only verification: `python -m pytest -q tests/test_phase1_inputs.py`
passed 3 cases. The cases exercise exact source order and stage options,
legacy and target override rejection, unknown backend rejection, source drift,
and changed or escaping constraint paths. No synthesis tool ran. The generic
receipt does not claim full include closure or any successful synthesis result.

A source-only read of Discover's published PicoRV32 v1.1 config against the
checked-out core at revision `87c89acc18994c8cf9a2311e871818e87d304568`
resolved `picorv32.v` as the one ordered `fpga_metrics` source with top
`picorv32` and `compile_outcome=not_run`. The fixture target is only an API
example; it is not a qualified board or timing target.
