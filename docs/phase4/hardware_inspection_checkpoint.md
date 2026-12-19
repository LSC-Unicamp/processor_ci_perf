# Selected PicoRV32 hardware inspection checkpoint

This source-only checkpoint implements the frozen P4A-01–03 inspection boundary
for the selected `picorv32-colorlight-i9-hardware-v2` target. The callable
`inspect_picorv32_hardware(record, inputs, plan)` returns
`perf-fpga-hardware-inspection` version `1.0.0` with the exact plan, effective
job, and target digests, selected source and asset hashes, mapped graph facts,
tool pins, loader descriptor, and explicit unsupported reasons. It performs no
synthesis or board operation.

The checked Discover config is SHA-256
`71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867`;
the Phase 0 selected-source receipt is
`6b5f7502292bb2b8f44a46ff96d7573f44a8119f4a550124de2c56930d4e6811`.
The core source is the sole ordered `fpga_hardware` core input at commit
`87c89acc18994c8cf9a2311e871818e87d304568`, SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
The 15 external Wrapper, Controller, and shared assets are checked independently
against the Phase 0 v2 integration profile SHA-256
`6491b9149aebb0a120f598838e08da11531af12496b782fc8718b023e473c45c`
and final-job receipt SHA-256
`255b7b58034c9fbe9b813f8516e09f7153aed85a6c5f74e06c5cb8a7041265d2`.
The selected Wrapper source has SHA-256
`094d95ed676e5989dc1d28146ecb569b14baedd1f392e6d957bb40bcf7ff0d58`.
The inspection uses an isolated RV-Bench worktree at pinned commit
`28c952785eb2a98d0bbd4bfca1e2750dcc234f5c`.

The pinned mapped `fpga_top` artifact retains the Processor and Controller,
matches the selected `mem_valid` to Controller `core_stb_i` net, has one
32-bit Controller address input, and has no mapped undriven wires. All ten
one-bit board ports and their directions are checked; all ten have LPF
locations. The generated board defines select an empty `MEMORY_FILE` and no
second-memory or differential-clock branch. The mapped board reset and
ResetBootSystem start share a net. This is structural evidence; startup and
reset behavior during traffic have not been demonstrated.

The versioned loader descriptor SHA-256
`63f66e9321475dfc9cd69149d062f37ed1dbb0f275abf86a1bd5eeb564b6d7b7`
pins `openFPGALoader` 1.2.0, its executable bytes, the RV-Bench technology
config and loader source, the board-lock source, and volatile SRAM loading.
No board USB identity, serial port, or communication tool is available on the
selected host. Physical programming is therefore unavailable, regardless of
the source-backed loader description.

No qualified Wrapper integration report matching this selected overlay was
found. The Wrapper report producer exists on the refactoring branch, but its
consumer reference verifier does not yet admit Perf. A future admission needs
the exact selected source and config digest, a directed behavior result, and a
verified Wrapper reference with its saved source receipt. The inspector rejects
missing or mismatched reports and does not infer Wrapper behavior from the
Phase 0 bitstream. The current result is `unsupported` with
`missing_wrapper_integration_report` and `reset_behavior_unqualified`. A
separate bounded directed RTL probe is needed for startup and reset during
traffic; a board run is not needed for that proof.

The source-only end-to-end call through the new Phase 4 catalog produced the
expected unsupported receipt. Two focused fail-closed controls, syntax
compilation, and `git diff --check` passed. No hardware build or physical board
run was made for this checkpoint.
