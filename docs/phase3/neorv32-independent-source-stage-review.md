# Independent NEORV32 FPGA metrics source-stage review

This source-only review uses saved candidate job
`957b846551650c4e5985afd7bd6a1f07356f0639e1c9123a1480889d3fd0399d`
under `/home/gabcro/.cache/processorci-perf/phase3-neorv32/`. Its plan digest
is `d0d474b18180d44aba572f2aed68d9d50f5df5d5bf9c8fb841a68ee738cba2a5`.
The plan and execution receipt hash to
`7ecff92273a5ee76c5a72f9448ddcf05a85f089e2f91289c6ada77ea54739e69`
and `13db21461c5e9c7692306c57c149de70dc520a6d969f4679787ac2b97a5bdd6c`.
Every recorded artifact, stdout and stderr matches its receipt hash.

The clean NEORV32 checkout is at
`352535060d629fe2d268020e85b7959b83774581`. The checked flat config
has SHA-256 `9077b2f91b1e5d154ed38bf36a9b173d4c19cc15c3b3a9529a7e9d720705efba`.
Its 20 `files` entries exactly match the candidate manifest order; all 20
source byte hashes match the manifest, and the effective job assigns every
file to VHDL library `neorv32`. The selected top is `neorv32_cpu`, VHDL
standard is 2008, and no stage include/exclude or order override is proposed.
The pinned manifest hash is
`91e0f5302e0666d41bf86800342d46b8a92274c5a6d03245a26ae152915ab007`;
the source-stage digest is
`2e353585640bad803a8513bcc0373fc22506294249143f7e86d19ba3817ff9f3`.

The saved execution plan (SHA-256
`335a9047fba2f94c08cbe5f49cca4e617349f04ba570368aaecebe7c91b28ea3`)
records exactly one Yosys `-m ghdl -p` conversion command: `ghdl --std=08
--work=neorv32` with those 20 absolute files in order, followed by `-e
neorv32_cpu; flatten; write_verilog` to the scratch netlist. The selected
Yosys launcher, GHDL plugin and nextpnr hashes are respectively
`7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6`,
`27f9f681707a69c2383ff6f85368060fc00ed4ef0b59a2ed7c1876c55ef0123c`,
and `ca7e27ea434997fd00996f80354e2e16f166070692c292678fe305761915d836`.
The conversion log shows `neorv32_cpu` imported; the 623,327-byte emitted
Verilog (SHA-256
`650273ade7bc4fa08a70abb6ba30df440b10328235d94ea2f583a978b4b633ff`)
declares that module. Its exact file hash is part of the saved receipt.

The nested metrics command names only that converted Verilog as `--files`,
retains top `neorv32_cpu`, selects `--fpga-frontend yosys --no-bitstream`,
the 25 MHz `clk_i` LPF and a 60-second nextpnr limit. The saved flow JSON
records one successful `read_verilog_sv`/`abc9` attempt and no fallback.
The 4,462,937-byte synthesis JSON (SHA-256
`f198310e854b5ad4f6ab18924dabf1332f0b28a379d7941acec2929dc0b60284`)
retains `neorv32_cpu` as its top, with 2,617 mapped cells. Those include
1,455 LUT4, 716 `TRELLIS_FF` and 41 `TRELLIS_DPR16X4` distributed RAM cells;
no unexpected unresolved core module is evident in the selected top.

The fallback CSV (SHA-256
`795d2c693e3a91ad6110cbcc691550838e6594e505dc0fea19b5e8d40ccac95a`)
contains only `TRELLIS_COMB=1455` and `TRELLIS_FF=716`. Its absent memory row
does not mean zero memory: the synthesis netlist has 41 distributed RAM
cells. It is a synthesis-only partial count, with no valid implementation
timing, WNS, power or bitstream.

The raw nextpnr stderr ends in `std::invalid_argument: stoi`. Perf's stdout
says nextpnr did not complete and that the placement report is missing; the
saved `build/colorlight_i9.pnr.json` is zero bytes, and no place-route JSON
was recorded. Nextpnr printed 108.47 MHz for `clk_i` before aborting, but
that line does not qualify Fmax without a completed report. The outer
runner's exit 0 and `succeeded` receipt describe the wrapper process, not a
successful placement. The first failed backend stage is nextpnr, with the
raw exception preserved. The target is an out-of-context ECP5-45F candidate
with a clock-only LPF, not a board result.

## Publication decision

The saved run is sufficient to draft a **fixture-specific Phase 0 source-stage
addendum** without repeating conversion or synthesis: it pins the same 20
ordered source bytes and libraries, a successful converted top, one selected
frontend/mapping attempt, a retained nonempty mapped top, and the distinct
nextpnr failure. There is no source-set delta to publish. Historical final-job
equality is unavailable; the previous Phase 0 inventory was only a candidate.

It is **not yet an accepted Discover neutral publication**. The run consumes
the local `unreviewed_for_fpga_metrics` candidate, and its plan's source
snapshot still says `compile_outcome=not_run`. To mint an accepted neutral
effective receipt, first publish a reviewed Discover config version (or an
explicit reviewed no-delta stage addendum) with the prior flat/candidate
digests, exact 20-file order and hashes, VHDL library, and this run's compile
outcome. Check source-byte, member/order and target-asset drift rejection
against that publication, then bind a new receipt to its digest and the
saved conversion/synthesis artifacts. Those are source-only receipt and
publication tasks; the observed nextpnr crash does not require a second run
to establish the source stage. It still blocks a placed FPGA metrics claim.

No heavy tool was run in this review, and the frozen checklist is unchanged.
