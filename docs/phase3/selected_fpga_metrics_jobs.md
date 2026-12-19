# Selected FPGA metrics job planning boundary

## PicoRV32 SystemVerilog route

`core.phase3_fpga_catalog.build_picorv32_catalog` returns one fixed
`Phase1Service` catalog selection, `picorv32-ecp5-45f-ooc-clock25-v1`.
`inspect_picorv32_metrics` invokes the existing source-only Phase 1 planner;
it does not start a job. The selection consumes Discover's published PicoRV32
config (SHA-256 `71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867`),
the nested RV-Bench source checkout at `87c89acc18994c8cf9a2311e871818e87d304568`,
and the one `picorv32.v` source (SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`).
The target profile, clock-only LPF and FPGA manifest are owned by the Phase 3A
inspection lane. The catalog pins their paths and hashes, and the prior Phase 0
final-job receipt, for inspection before execution.

The exact planned command uses the selected Python executable and current Perf
`main.py`, `--flow fpga --technology colorlight_i9 --top picorv32`, the one
absolute source path, `--fpga-frontend yosys --no-bitstream`, the clock-only
constraint, reports, and a 60-second nextpnr limit. The environment pins
Yosys and nextpnr to the RV-Bench OSS CAD Suite, with one worker. Expected
outputs are the defines header, frontend flow record, place-route record,
metrics CSV, synthesis JSON and PNR JSON. The full command and output paths
are in the returned `perf-job-plan`, with no synthesis at inspection time.

One cross-worktree source-only inspection passed against the Phase 3A target
draft, the published Discover config and current source checkout. The older
Phase 0 placed run used the same source and top but Perf/OSS CAD Suite and
target bytes differ; exact historical result equality remains unavailable.
The Phase 1 paired tiny fixture proved equal generated artifacts in distinct
roots, but that result is not a full PicoRV32 final-job comparison. A fresh
selected execution and result review are still required for P3B-02/03.

## NEORV32 VHDL candidate

The old Phase 0 inventory listed NEORV32 only as a candidate. Its flat-config
SHA-256 `ad10a5c0ee6c4495931137c37816c0008f761fe711fd376cab870f9f68bafc87`
is the prior record at RV-Bench commit `979234f`; the present config SHA-256 is
`9077b2f91b1e5d154ed38bf36a9b173d4c19cc15c3b3a9529a7e9d720705efba`.
The record migration changed Wrapper bindings, while the 20 ordered files,
`neorv32_cpu` top, VHDL-08 selection and `neorv32` work library stayed equal.
The current nested source checkout is clean at
`352535060d629fe2d268020e85b7959b83774581`. The local
[unreviewed neutral candidate](artifacts/neorv32_fpga_metrics_unreviewed_candidate.json)
resolves through the shared contract to exactly 20 ordered sources and 20
`neorv32` library associations; its resolved source-list digest is
`2e353585640bad803a8513bcc0373fc22506294249143f7e86d19ba3817ff9f3`.
The [source manifest](artifacts/neorv32_fpga_metrics_source_candidate_manifest.json)
pins each file's bytes and order.

The installed standalone GHDL is 6.0.0. The RV-Bench OSS CAD Suite provides
Yosys 0.69+274 and its `ghdl` plugin; a separate system OSS CAD Suite provides
Yosys 0.71+211 with a loadable `ghdl` plugin. `yosys -m ghdl -p 'help ghdl'`
loaded the latter plugin without a synthesis run. RV-Bench's legacy VHDL path
uses `ghdl --std=08 --work=neorv32 <ordered files> -e neorv32_cpu`, then
`flatten; write_verilog` before FPGA synthesis. No saved selected NEORV32
conversion, neutral FPGA target profile, final metrics report or legacy
final-job comparison was found. The local candidate is not a published
Discover config or an accepted Phase 0 `fpga_metrics` receipt. It cannot enter
the selected Phase 3 catalog until those source and conversion boundaries are
reviewed; plugin availability alone does not show that this design converts.

P3B-01 has one source-only Pico plan. P3B-02 and P3B-03 remain open. The frozen
checklist is unchanged.
