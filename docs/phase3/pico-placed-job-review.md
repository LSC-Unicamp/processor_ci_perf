# PicoRV32 placed FPGA metrics job review

This source-only review covers job
`47efc2d9b7980515f5b39794c71205ba8df103831ca1b1ab0bc429bd9bfa796d`
under `.perf-phase3-state/`. Its plan digest is
`2c54128c4c20d2d258aed2c4c796b089ae59ffaf1f25ae7153ca1b53567a9afb`.
The execution receipt records exit 0 and all seven expected outputs; each
output's bytes match the SHA-256 recorded in that receipt. No synthesis or
placement was launched for this review.

| Saved output under `results/` | SHA-256 |
| --- | --- |
| `processor_ci_defines.vh` | `3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d` |
| `reports/colorlight_i9_flow.json` | `01e745a19df4ccf81012181658d929abe00838926c7318cb1f7d9432101d58ad` |
| `reports/colorlight_i9_synthesis.log` | `8594ace6ffbdd5012a1daa11c29bc1451e846a1d4c6dd8661befe876fc89da60` |
| `reports/colorlight_i9_place_route.json` | `ecdc7ef433d7a9919e77b79277543f7f7f520fce7c6d1c868a10409614aa26bc` |
| `reports/colorlight_i9_report.csv` | `54d169652a036128fdce7c7435971ef0117e2b1f3fa7a1a48adb0ae15f59777f` |
| `build/colorlight_i9.synth.json` | `6fbca86633e2ceee0c653d056904b6096ebfb82b74e9604be541e5dcc910ade9` |
| `build/colorlight_i9.pnr.json` | `778fdb20b8fca8d20bd88f2302d6c3bc4be6f6eefbeeef2c6b39db554ed3ffcf` |

The plan and current manifest agree on top `picorv32` and one ordered
`picorv32.v` source at revision
`87c89acc18994c8cf9a2311e871818e87d304568` (SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`),
no includes, defines or parameters. The manifest and inspection record
select ECP5-45F/CABGA381/speed 6; the selected target profile and plan
select the out-of-context 40 ns `clk` target. The published Discover config hash is
`71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867`;
the current Perf target profile hash is
`f09c81902c81cbb718ebe10df497890ad2049aafde0a145f43fdb4cbc417d2cf`.
The profile digest `5844551bef113ba0297ee0bb61ea219b958d53e7c034b1c556a2b9a6f534eb38`
and manifest hash `5504ec1596269f3f1719b30610305aa47f8e6b68be67e80882b133cf89dc76a5`
also match the inspection record. The installed Yosys and nextpnr executable
hashes match the manifest pins. The current LPF contains only
`FREQUENCY PORT "clk" 25.0 MHz;` and has SHA-256
`d3e79b97ea359ca98eb8a32e2cef62e3b415fb8794a242856552ee69b637352c`.

The exact planned command invokes Perf `main.py` with
`--flow fpga --technology colorlight_i9 --top picorv32`, the one absolute
source path, `--fpga-frontend yosys --no-bitstream`, the intended clock LPF,
`--reports --report-path reports --nextpnr-timeout 60`. It runs in its own
scratch root with one worker and pinned OSS CAD Suite tools. The saved flow
record has one successful `read_verilog_sv`/`abc9` Yosys attempt, with no
fallback. The synthesis netlist retains `picorv32` as top. The nextpnr log
records routing complete and `clk` at 101.55 MHz, passing the 25 MHz target;
the PNR report gives exact achieved Fmax 101.55377197265625 MHz.
The independent pinned-report normalizer returns `measured_ooc`: 1,826
`TRELLIS_COMB`, 573 `TRELLIS_FF`, 32 `TRELLIS_RAMW`, zero `DP16KD`, with
the FMAX CSV row excluded from resource counts. WNS, power and bitstream are
unavailable. The raw stderr also says `sck` is absent and warns that many
core IO ports are unconstrained. The clock-only LPF has no board pin binding,
so this is internal out-of-context timing, not board timing or a bitstream.

The pinned Phase 0 final-job receipt hashes to
`5c2faf9b704239d396265700cfd030cdc0f179450353831cd42eef07ac729f1d`.
Both runs used the same source bytes, top, one successful Yosys frontend
selection, and `abc9` mapping. The current flow JSON and decompressed CSV
are byte identical to Phase 0. The two PNR reports have identical Fmax and
utilization maps; their critical-path source references differ only by the
old `RV-Bench/work/picorv32/src/` versus current `RV-Bench/cores/picorv32/`
path. The current report is therefore a matching measured result, while
the raw PNR report, synthesis log and netlists are different bytes. The
Phase 0 receipt used a different constraint hash (`f7847f29c6ae76357ac2511c23625c02e90124c4f29eaf494d664135e678cc35`)
and older candidate/config and Perf paths. The clock-only target was an
intentional change, so exact historical final-job equality is unavailable.
Subsequent review of the raw stdout found that `main.py` did not forward
`--constraint`: the actual nextpnr command used the built-in board LPF. This
first run cannot qualify the selected clock-only target. Its matching report
values remain diagnostic only.

The generic Phase 1 `result.json` says `partial` with
`no_backend_observations` and `last_stage=process`; the execution receipt
itself says `succeeded`. The saved backend reports and logs independently
establish synthesis, placement and routing, and the typed normalizer can
represent the placed measurement. The Phase 3 `metrics-result` CLI and MCP
route initially attached that typed report; the subsequent driver pin and
effective-command check rejects this stale run. They do not change the
generic Phase 1 receipt. This review does not revise the frozen checklist or
qualify other targets.
