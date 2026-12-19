# Selected PicoRV32 hardware build boundary

This source-only checkpoint prepares the Phase 4B build path. It does not
launch synthesis or publish a bitstream. The selected neutral PicoRV32 config
and exact core source are the Phase 0 published inputs. The versioned
`picorv32-colorlight-i9-hardware-v2` target pins the board LPF and the
Phase 0 v2 integration profile. The separate loader descriptor records the
installed volatile-only `openFPGALoader -b colorlight-i9` tool and pinned
RV-Bench technology, loader and lock source; no USB board identity or serial
endpoint is available on this host.

`build_picorv32_hardware_catalog` constructs one Phase 1 job with the
`fpga_hardware` core stage. A pure plan resolves 16 ordered HDL inputs (one
core, one Pico overlay, ten Controller/RTL and four shared Wrapper files),
then stages them, the exact board LPF, `main.py` and `core/fpga.py` in private
scratch. The planned command selects `fpga_top`, Yosys and the staged board
LPF; it does not use `--no-bitstream`. The old Phase 0 command read external
files and an implicit LPF, so the staged paths and explicit constraint are
reviewed command drift, not historical byte equality. The selected catalog
pins the Phase 0 source-selection receipt and v2 final-job receipt separately
from the neutral core and target assets.

The selected RV-Bench integration revision is `28c952785eb2a98d0bbd4bfca1e2750dcc234f5c`; a detached isolated
worktree supplies it. Its Controller submodule is pinned at `f4c90c4` and
UART at `5fd2db8`. The Controller commit was fetched from the existing local
checkout because the remote no longer advertised it. This changed neither
the user's RV-Bench checkout nor any selected file bytes. The source-only
plan ID in this worktree is
`a71667b7ed4d0dbdc78263f54fa9b9fc6f472fdf07d3f8351ee71703992ad354`;
different state roots or Perf worktree paths intentionally change job IDs.

`FpgaHardwareService` requires a supported Phase 4A inspection before
planning or starting. It stores that inspection in the runner prelaunch
receipt. Its typed result distinguishes synthesis, place, route and pack
evidence. Only a fully pinned, zero-exit build with the exact nextpnr and
ecppack commands, routed report, text configuration and nonempty bitstream
can emit a separate `perf-fpga-hardware-artifact/v1` receipt. That receipt
binds build ID, board ID `colorlight_i9`, variant `hardware`, config key,
bitstream hash, source and target digests, and the original execution receipt.
An isolated bitstream file or successful outer process alone cannot publish
an artifact; the focused negative test covers this boundary.

The Phase 0 v2 bitstream is historical evidence only. There is no qualified
Wrapper integration report for the selected Pico overlay SHA-256
`094d95ed676e5989dc1d28146ecb569b14baedd1f392e6d957bb40bcf7ff0d58`.
The current Wrapper report verifier also excludes Perf from its consumer
allowlist. The catalog therefore leaves `wrapper_integration_report` null,
and Phase 4A must report `unsupported`; no new hardware build is authorized
from this selection. Phase 4B remains open until the exact Wrapper report
and consumer admission are supplied and independently reviewed.

Two focused pure tests passed, as did Python syntax and `git diff --check`.
