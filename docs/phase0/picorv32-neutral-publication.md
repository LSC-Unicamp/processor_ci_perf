# PicoRV32 neutral stage publication

Discover branch `perf/picorv32-phase0-source-publication` commit `b29b98a`
publishes the reviewed config at
`published/core-config/perf/v1/picorv32.json` (SHA-256
`71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867`).
It is one neutral document containing the base one-file source set and three
explicit stage selections: `asic`, `fpga_metrics`, and `fpga_hardware`, each
with empty include/exclude lists. There is no second stage-specific core
config. The prior unpublished base draft remains immutable at
`artifacts/picorv32_unpublished_neutral_candidate.json` (SHA-256
`3658ab380d86e935a047fe4a0dba1974374fa17671326c9fd6637f1aac3ca792`).
Discover had no earlier published PicoRV32 config to replace.

The independent publication review validated the v1.1 schema and resolved
each stage with the shared contracts package against the pinned PicoRV32
checkout. Every stage selected only `picorv32.v` (SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`),
with no include directory or VHDL library. The earlier
[source review](picorv32-stage-source-review.md) records the source graph and
why board, Wrapper/Controller, and PDK assets remain target inputs. This
publication accepts the selected source membership; final-stage outcomes and
historical comparisons are recorded separately.
