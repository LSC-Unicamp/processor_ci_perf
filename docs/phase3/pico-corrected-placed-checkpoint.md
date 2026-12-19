# Corrected PicoRV32 placed metrics checkpoint

This reviews the corrected selected job
`dc2a7824593414d3fffefef3516f1ba3b7562a12a76fc7fca3ad1704759fa8cf`
in `.perf-phase3-state/`. The plan digest is
`7fccba9ec88c2c1f8f54dede5ac01fc83cc0939cba06551f4b71d4fa142ab610`.
The saved execution receipt (SHA-256
`2adf876e341a6f0e44d838345963ea98c9e2b182334eca68e04d052ff555e208`)
records exit 0. Each of its seven expected outputs matches its byte hash:

| Output under `results/` | SHA-256 |
| --- | --- |
| `processor_ci_defines.vh` | `3cc33433ac47d06a323d52d623fcb986d28488310a147b4deedf6e8f6cb6bd2d` |
| `reports/colorlight_i9_flow.json` | `01e745a19df4ccf81012181658d929abe00838926c7318cb1f7d9432101d58ad` |
| `reports/colorlight_i9_synthesis.log` | `0fc06300e233a005cc99d510c86b5bb8f725cb1b4101519ebc47afe23ffd2a00` |
| `reports/colorlight_i9_place_route.json` | `ecdc7ef433d7a9919e77b79277543f7f7f520fce7c6d1c868a10409614aa26bc` |
| `reports/colorlight_i9_report.csv` | `54d169652a036128fdce7c7435971ef0117e2b1f3fa7a1a48adb0ae15f59777f` |
| `build/colorlight_i9.synth.json` | `6fbca86633e2ceee0c653d056904b6096ebfb82b74e9604be541e5dcc910ade9` |
| `build/colorlight_i9.pnr.json` | `1b896ccceecbc21cc356b528d01eee5a8938a81fbac41bf933ac82a46ad708bb` |

The plan (SHA-256
`20da31259760304a3629fdbd36c79baa21fb4b09c53beeb18513926bd519f6e1`)
and inspection (SHA-256
`ca9523e3fb508855d7c23fe401ee3a6cd750d93b64e8e5a29b110d1333fa6f86`)
pin Discover's published PicoRV32 config
`71b671e2b0ababa573fcfc40dcabff08a7139ec567f0e9008acc76da7ed86867`,
clean source revision `87c89acc18994c8cf9a2311e871818e87d304568`,
one `picorv32.v` at
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`,
top `picorv32`, and no includes, defines or parameters. The current target
profile digest is
`5844551bef113ba0297ee0bb61ea219b958d53e7c034b1c556a2b9a6f534eb38`;
the manifest hash is
`e90a65aaa6693d848fea21cc3f700e4e83e4694a86eef22fba6bdf09367475df`.
Its 31-byte clock-only LPF has hash
`d3e79b97ea359ca98eb8a32e2cef62e3b415fb8794a242856552ee69b637352c`.
Yosys and nextpnr executable hashes match the manifest. The staged driver
copies match inspection pins: `main.py` at
`e8d84d73ab7225dee44369c1bb0290d72601d5fececee5c7f7197825ec9341d0`
and `core/fpga.py` at
`45aafa864bed306a5ac02c0114f9865ef42928a1dabb2b01793ad6148bfecdbb`.

The outer Perf command uses `--flow fpga --technology colorlight_i9 --top
picorv32`, the one absolute source, `--fpga-frontend yosys --no-bitstream`,
the clock-only `--constraint`, reports, and `--nextpnr-timeout 60` in an
isolated scratch directory. Its saved stdout (SHA-256
`a1fba392f51af93c861d94f20be2582a171d48475e2be65a479d4b48a9a41210`)
records the *actual* nextpnr invocation with
`--json build/colorlight_i9.synth.json --lpf <clock-only LPF> --45k
--package CABGA381 --speed 6 --lpf-allow-unconstrained --report
reports/colorlight_i9_place_route.json --out-of-context --ignore-loops
--timing-allow-fail --write build/colorlight_i9.pnr.json`. This corrects the
earlier job's unintended board LPF selection. The flow JSON records exactly
one successful `read_verilog_sv` plus `abc9` Yosys attempt, without fallback.

Synthesis, placement and routing completed. The saved CSV and PNR report
agree on 1,826 `TRELLIS_COMB`, 573 `TRELLIS_FF`, 32 `TRELLIS_RAMW`, and zero
`DP16KD`. The only bound internal clock is `clk`: requested 25 MHz, achieved
101.55377197265625 MHz, meeting this out-of-context objective. The CSV
`FMAX` line is timing, not utilization. WNS, power and bitstream are not
reported. Many IO ports are deliberately unconstrained, and no board pin
binding is present; this says nothing about board timing. The captured
`result.json` still has `partial/no_backend_observations`, so public metrics
require the current metrics service to attach the normalized backend result.

The Phase 0 receipt hash is
`5c2faf9b704239d396265700cfd030cdc0f179450353831cd42eef07ac729f1d`.
Its decompressed CSV and flow JSON are byte-identical to this corrected job.
PNR Fmax and all utilization entries are identical; the 14 differing PNR
critical-path leaves are source locations under the old `RV-Bench/work/`
checkout rather than current `RV-Bench/cores/`. The current clock-only LPF
differs from Phase 0's constraint hash
`f7847f29c6ae76357ac2511c23625c02e90124c4f29eaf494d664135e678cc35`.
The same measured values support a useful comparison; source path and
constraint drift prevent exact historical final-job equality.

This review read saved artifacts only. It launched no tools and did not alter
the frozen checklist. The previous placed-job diagnostic remains separate.
