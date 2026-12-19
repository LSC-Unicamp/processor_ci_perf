# PicoRV32 synthesis-only diagnostic (unqualified target)

This is one P3B-03 diagnostic attempt, not an accepted Phase 3 metrics job.
The real selected PicoRV32 source synthesized successfully, and an intentional
unsupported nextpnr flag prevented placement. The run also uncovered a Perf
driver defect: `main.py` parses `--constraint` but does not forward it to
`run_fpga_flow`. The actual nextpnr command therefore selected the repository
`constraints/colorlight_i9.lpf` instead of the profile's clock-only LPF.
The prelaunch inspector checked only the planned argument and incorrectly
reported `supported`. Its result is retained as evidence of that gap, and the
run is excluded from target qualification until the forwarding is corrected
and a fresh run is inspected.

## Selection and execution

The separate diagnostic profile
`profiles/fpga_metrics/picorv32_ecp5_45f_partial.json` has SHA-256
`dbc951364800dd3d1e6c8815250471112a9c2767dd1ba5912987ba3e61fc8546`.
Its manifest has SHA-256
`6d8c590530c850cf2ebca6cf6b6d01ec4875644819e07214bf5a29a6ed735adc`
and pins the exact failure injection. The source is still the published
Discover PicoRV32 config, revision `87c89acc18994c8cf9a2311e871818e87d304568`
and one `picorv32.v` at SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
No Wrapper or Controller source was included.

The planned Perf command was:

```text
/home/gabcro/.pyenv/versions/3.13.2/bin/python3.13 /home/gabcro/.cache/processorci-perf/worktrees/phase3-partial/main.py --flow fpga --technology colorlight_i9 --top picorv32 --files /home/gabcro/Code/Processor_CI/RV-Bench/cores/picorv32/picorv32.v --fpga-frontend yosys --no-bitstream --constraint /home/gabcro/.cache/processorci-perf/worktrees/phase3-partial/profiles/fpga_metrics/picorv32_core_clock25.lpf --reports --report-path reports --nextpnr-timeout 60 --nextpnr-args=--processorci-partial-probe-unsupported
```

The installed Yosys and nextpnr wrappers were pinned to the RV-Bench OSS CAD
Suite paths in the saved catalog. The isolated state root was
`/home/gabcro/.cache/processorci-perf/phase3-pico-partial-20261218`;
job ID `b7ba49776db6fc88f80e3f26fd5e232117eb132bf16751bb3d508e7308675160`,
plan digest `a08d0d7bfd8d5d3c3cd2d61aba205ab6bd4a5aaa741e662e4df770aa00ed7e24`.
Immediately before launch, `/proc/meminfo` reported 14,942,948 KiB
MemAvailable against a 12,582,912 KiB threshold, and the selected scratch
filesystem had 98,069,164 KiB free against a 4,194,304 KiB threshold.
The plan set one worker. The one process completed in 1.49 seconds.

Yosys selected `read_verilog_sv` and `abc9` on its sole attempt, with
`read_completed=true`, return code zero and a real synthesis JSON. The
installed nextpnr then emitted `unrecognised option
'--processorci-partial-probe-unsupported'`. Perf caught that subprocess
failure and exited zero with a synthesis fallback report. There is no
place-route report, PNR JSON or bitstream. The raw CSV contains 1,240
`TRELLIS_COMB` and 573 `TRELLIS_FF`; the typed static replay classifies
these as `partial_synthesis`, with timing and bitstream unavailable. Because
the actual target constraint was wrong, this is diagnostic utilization only;
it cannot establish the reviewed clock-only target or P3B-03 closure. The
nextpnr launcher also printed `/.config` warnings because the test catalog
did not set `HOME`; they did not prevent the deliberate option rejection.

## Preserved evidence

The [artifact directory](artifacts/pico_partial_diagnostic) contains the
preflight, catalog, inspection, plan and terminal receipt, selected frontend
flow JSON, and deterministic gzip copies of the raw utilization CSV, stdout,
stderr, synthesis log and synthesis JSON. The terminal receipt records the
uncompressed raw SHA-256. The key raw hashes are:

| Raw artifact | SHA-256 |
| --- | --- |
| stdout | `43136069a42cfabeea241c674a768fc9f42f04a7bb1208f45e84c5230990ad0e` |
| stderr | `e1bdd33da71809605f3b0690f6b833996403cc9ee7cf40637ac70d78a3c45608` |
| frontend flow | `01e745a19df4ccf81012181658d929abe00838926c7318cb1f7d9432101d58ad` |
| synthesis log | `8257970252daa58ca4726b0c4e5a0f335d422a84a21e2de4cdcd2cf216767960` |
| synthesis JSON | `6fbca86633e2ceee0c653d056904b6096ebfb82b74e9604be541e5dcc910ade9` |
| utilization CSV | `f3d105222557c09cfc6f75c080e407479d06ebfa585c3d99044bfebab0e35fa6` |

One pure replay test passed, confirming the selected Yosys attempt, real
nextpnr rejection, missing implementation artifacts, partial utilization and
unqualified constraint. Syntax and diff checks passed. No second synthesis
job was launched.
