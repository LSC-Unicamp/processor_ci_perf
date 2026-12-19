# RV12 and Ibex with pinned Synlig

The [first ECP5 pass](real-core-30-fpga-first-pass.md) selected Yosys's native
Verilog reader and Slang fallback. It did not execute Synlig. This follow-up
uses the same audited RV-Bench release, config bytes, ordered FPGA sources,
include directories, and staged images. A direct comparison with the original
receipts found all five fields identical for each core. The only intended
frontend change is `--fpga-frontend synlig`.

Synlig release `2024-12-10-2d838ed` was downloaded from the project's
[release page](https://github.com/chipsalliance/synlig/releases/tag/2024-12-10-2d838ed)
to an isolated cache. The release archive SHA-256 is
`24b36cc1e749919069197fa4fb6f4eaa232bf28d833c9f2a63ea04fccf1b2a04`;
the `synlig` executable SHA-256 is
`88f7805ccdadeee0f0bc770af0cf3eee29ec7671ca0f38e2cae4cad5dee32b3c`.
Neither installed toolchains nor selected RTL were modified.

| Core | Checked input | Observed flow | ECP5 result | Receipt SHA-256 |
| --- | --- | --- | --- | --- |
| RV12 | 33 ordered sources, `riscv_core` | First Synlig `read_systemverilog` attempt succeeded; observed ABC9 | Placed in 38.931 s; 7,280 TRELLIS_COMB, 2,770 TRELLIS_FF | `37df17eb5530c9f4ef40a46358f96672a9fe616643e163e49d6b76785fe9c1bc` |
| Ibex | 58 ordered sources, `ibex_top` | First Synlig `read_systemverilog` attempt succeeded; observed ABC9 | Placed in 52.016 s; 7,923 TRELLIS_COMB, 1,957 TRELLIS_FF | `52caccd3d819b7bb1aeb6955659907534baba16932acc15fbc329bca35040be1` |

The [compressed receipts](real-core-30-synlig-followup-receipts.json.gz)
have SHA-256 `f984c19f64b1cbc2943c1c4312ecf60e7bcb33df997f7249db19741e47befec8`.
Raw logs and generated projects remain under
`~/.cache/processorci-perf/corpus30-synlig-pinned-20261219/runs/`.
The selected flow records contain one successful `read_systemverilog` attempt
with `mapping_observed=true`; no native parser or Slang fallback was used in
these runs. These are nonempty, out-of-context placements, not behavioral or
board qualifications.

## Mapping provenance

The installed OSS CAD Suite Yosys 0.71+211 ran `ABC9_EXE` for a tiny ECP5
design with both `synth_ecp5 -abc9` and `synth_ecp5 -noabc9`. The pinned
Synlig binary ran ABC9 for `-abc9` and classic `ABC` for `-noabc9` on the
same tiny design. Thus a script option alone cannot identify the mapper.
The [four-run probe receipt](yosys-mapping-provenance-probe.json) pins both
executables, commands, return codes, observed engines, and raw log hashes
(receipt SHA-256 `eed26fdc2b1371d4272e251050adb2a12297c92a48fe0d886a613de72268c6e0`).
The flow now reads the Yosys synthesis log after each attempt and records
`mapping_requested`, the observed `mapping`, and `mapping_observed=true`
when an ABC or ABC9 execution marker exists. Earlier receipts retain their
historical option-derived labels and must not be used to compare mapping
engines without their raw logs.
