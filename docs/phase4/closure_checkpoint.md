# Phase 4 selected hardware build and absent-board handoff

The selected job is PicoRV32 on Colorlight i9, `fpga_hardware`, build
`181610b10fc9906f3cd225c53ac99b34ff82a89c4c93c886a621b10a5d5e0f48`.
This closes the build-and-handoff scope in the [version 5 board-availability
amendment](../phase4-board-availability-amendment-v5.md). No board was
programmed and no serial workload was run.

## Integration and reset contract

The selected Discover config, one PicoRV32 core source and 15 ordered external
assets are pinned in the [hardware inspection](artifacts/selected_build/hardware_inspection.json).
The exact Wrapper bytes have a genuine directed Wishbone report and a
Perf-only independently replayed reference (report ID
`d3dc6d8a9bff83a8824ffd4aa5462255868e8524f8a0ff0517c71d035d9b9df7`).
The [split-reset admission](picorv32_split_reset_admission.md) pins the
source and directed probe. Board reset clears the Controller and stops the
core clock; it does **not** directly assert PicoRV32 reset. The Controller's
UART `R` command asserted Pico reset across 21 observed core clock edges,
and the existing `u` execution command enters that reset sequence before
running. The interrupted-transaction probe observed board reset during a
core request. Transparent recovery and a post-board-reset execution were
not exercised or claimed. The selected inspection returns `supported` under
this explicit split-reset protocol.

The target pins `fpga_top`, Colorlight i9/ECP5-45K CABGA381 speed 6,
25 MHz board clock, the checked LPF, a volatile SRAM loader, and the
three byte-pinned tool binaries. No second memory request path is selected.

## New neutral hardware build

The [selected catalog](artifacts/selected_build/catalog.json) has SHA-256
`1a9a753941a2aa4f31a0b11e8447666fde67547f998216e45d384d4855c59b74`.
The [plan](artifacts/selected_build/plan.json) has digest
`f3e359042392b0ba700dccc70ce0c87c700bd9c32f6515fb66ec7215e7cf1ba0`.
The shared isolated runner passed 12 GiB available-memory and 4 GiB free
scratch preflight, then completed in 31.623 seconds with exit code zero.
Its [terminal execution receipt](artifacts/selected_build/receipt.json) has
SHA-256 `2b93527da4678c3f1762fc85eda7b62144341054196d54858129fa55a8f8c456`.

The [normalized result](artifacts/selected_build/hardware_result.json)
reports synthesis, place, route and pack complete. Its selected Yosys
frontend is `read_verilog_sv` plus `abc9`, with one successful attempt and no
fallback. The actual stdout records exactly one Yosys, nextpnr-ecp5 and
ecppack command. Byte-pinned version outputs are
[Yosys 0.69+274](artifacts/tool_versions/yosys.txt),
[nextpnr 0.11.1-59](artifacts/tool_versions/nextpnr-ecp5.txt) and
[ecppack 1.4-83](artifacts/tool_versions/ecppack.txt). The
[archive manifest](artifacts/selected_build/archive_manifest.json) verifies
ten compressed raw outputs against the execution receipt, including all
backend reports and logs. It has SHA-256
`f687462be67ddd018ab774144edbbdef1e97a9a2ffcee584565e47a5cf709ab8`.

The 286,809-byte bitstream has SHA-256
`4a3a6a69adb9b8a2232967eb361d8edb9ffec5478276a5d2a33eabf2e6a5ccb0`.
The successful [hardware artifact receipt](artifacts/selected_build/hardware_artifact.json)
has SHA-256 `85fc07b9e93fb30aa779edaeee74c6e034dfc4712af6a7ea1a5ab7fcedeb1b8d`
and names the live bitstream path, build ID, board and variant, effective-job
and target digests, and exact staged source/asset hashes. Partial and failed
builds have no loadable receipt under the service contract.

The prior Phase 0 v2 final hardware job and this neutral job have identical
SHA-256 values for all 16 ordered RTL inputs and produce the **same** bitstream
hash and size. The neutral command stages those inputs in isolated scratch and
passes an explicit LPF path; the Phase 0 v2 command used its default LPF and
different Python/main paths. Both returned exit zero. Exact equality with
the older historical final job remains unavailable as recorded in the
[Phase 0 comparison](../phase0/picorv32-final-job-comparison.md).

## Board handoff and MCP parity

The read-only [board handoff](artifacts/colorlight_i9_board_handoff_unsupported.json)
has SHA-256 `c070ed56d8e78fa5ef88ea9b22a377164acb4d4bd1c2e87ecfd2ebde089d21f3`.
It selected the exact artifact by build ID and both hashes, verified the
volatile loader binary and board lock path, and bound the failed
[`openFPGALoader --detect` logs](artifacts/colorlight_i9_detect.stderr).
No serial endpoint exists. The selected Controller workload is the checked
RV32I `basic` runner category: 43 paired program/reference files, of which
three program inputs are empty. At least 40 are nonempty. The receipt says
`unsupported`, `programming_status=not_attempted`, `executed_tests=0`,
`serial_result=null` and `board_qualification=unqualified`. It does not
forecast individual test outcomes.

Perf CLI and MCP returned exactly equal selected inspect, plan and result
JSON. RV-Bench `inspect-board-handoff` CLI and its MCP tool returned exactly
equal `unsupported` JSON; the MCP delegates to the CLI. The selected Perf
build classifier returned `no_failure`. The
[missing-board classification](artifacts/colorlight_i9_missing_board_classification.json)
has code `missing_board`, owner `board_operator`, no repair proposal and a
digest bound to the handoff receipt. The reviewed replay path is source-only:
it requires original and review receipts, one changed source/target/artifact
axis, a new scratch job and unchanged board identity. No replay was needed
for this successful build.

Independent negative controls rejected a wrong board, wrong build ID,
stale receipt hash, wrong bitstream hash, changed Wrapper reference and
changed loader hash. RV-Bench's mocked runner test rejects an XML report with
zero test cases. The relevant focused suites passed: nine Perf Phase 4
source cases and 29 RV-Bench handoff/runner/MCP cases. The physical board,
Controller serial communication and hardware workload remain unqualified.

## Frozen check evidence

| Check | Evidence |
| --- | --- |
| P4A-01 | Selected catalog, source receipt, verified Wrapper reference and inspection |
| P4A-02 | Pinned mapped graph and explicit split-reset source/probe contract |
| P4A-03 | Target, LPF, loader, lock and tool pins in inspection |
| P4B-01 | Equal CLI/MCP inspect and plan; isolated runner plan |
| P4B-02 | Terminal receipt, raw archive and complete four-stage result |
| P4B-03 | Artifact receipt and Phase 0 v2 final-job comparison above |
| P4C-01 | RV-Bench exact artifact selector and wrong-identity controls |
| P4C-02 | Failed board detection, loader/lock pins and unsupported handoff |
| P4C-03 | Checked 43-case basic corpus, runner source and zero-execution receipt |
| P4D-01 | Exact CLI/MCP parity for Perf and RV-Bench; shared service and reviewed replay API |
| P4D-02 | Stable selected missing-board code plus pure owner/axis controls |
| P4D-03 | Independent selected artifact, handoff and negative-control review above |
