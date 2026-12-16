# Phase 0 compile-path baseline: selected PicoRV32

This is bounded evidence for P0A-01 and P0C-02, not completion of either
check. The selected representative is the one-file Verilog PicoRV32 config.
The independent Phase 0A inventory covers the other required representative
categories. No neutral Perf job or stage delta has been promoted.

## Pinned source and historical execution

The legacy receipts below are three executed jobs in the local
`/home/gabcro/Code/Processor_CI/results.zip` archive (SHA-256
`665f635d3e0b72bee985cfb7159a842bb02c61e65f1866b5f1915e990c8695a3`).
The committed [attributed excerpt](artifacts/picorv32_legacy_excerpt.json)
retains each `run.json` and `job.log` member path/hash, the exact first
Perf command line, RV-Bench invocation, input identity, tool inputs, outcome
and receipt deviations. Its SHA-256 is
`1d23e45d495a63d2c3cb256bd4b5804e1caaa70386b469eb7d85843e433e61b1`.
The raw archive members remain the authority for any later comparison.

| Archived stage | Executed top and final command boundary | Outcome |
| --- | --- | --- |
| ASIC, OpenROAD/asap7 | `--flow asic --top picorv32 --filelist .../rtl.f`; the command was executed, but `rtl.f` itself is absent from the archive | Reported success; `provenance_complete=false` |
| FPGA metrics, Yosys/colorlight_i9 | `--flow fpga --top picorv32 --no-bitstream --files .../picorv32.v` | Reported success; `provenance_complete=false` |
| FPGA hardware, Yosys/colorlight_i9 | `--flow fpga --top fpga_top --files .../picorv32.v`, the selected wrapper, Controller and shared adapter RTL; `--fpga-frontend=yosys` | Reported success and bitstream artifacts; `provenance_complete=false` |

All three receipts name PicoRV32 source commit
`87c89acc18994c8cf9a2311e871818e87d304568` and prepared
`picorv32.v` SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
The archived config SHA-256
`c8690e584721565f03e697c2c55d98565b0b82b5b4fd98ce19018eb65368abe4`
matches RV-Bench Git revision `4b3f337c00e9b31673d35d28d1ffecc197f8a013`.
The current config SHA-256 is
`5d1ebde8a445dccafb619c42a8c10780b9bbcf96d79c13728da13091216d50d1`:
its JSON key order changed, so exact input-byte equality is unavailable
without selecting the historical revision. The archived receipts also list
external or missing toolchain inputs and thus do not constitute complete
provenance. One archived `bundle` input contains unrelated scratch paths; it
cannot be treated as a clean final source manifest.

## One current frontend elaboration probe

The current local PicoRV32 checkout is clean at the same source commit. One
bounded Yosys frontend run read its exact `picorv32.v` bytes:

```text
/home/gabcro/Code/Processor_CI/RV-Bench/toolchain/oss-cad-suite/bin/yosys -Q \
  -l docs/phase0/artifacts/picorv32_yosys_elab.log \
  -p 'read_verilog /home/gabcro/Code/Processor_CI/RV-Bench/cores/picorv32/picorv32.v; hierarchy -check -top picorv32; proc; check -assert; stat'
```

Yosys `0.69+274` exited 0. The [compressed full log](artifacts/picorv32_yosys_elab.log.gz)
(SHA-256 `cc08cb6a640d356e9a01842b7e94dc15530411139ea20954b9c58712b4c5da02`)
shows top `picorv32`, zero `check` problems, one retained 1,024-bit
memory and 1,599 process-level cells. Seven unused alternate PicoRV32
modules were discarded by `hierarchy`; the selected top was retained. The
[GNU Time record](artifacts/picorv32_yosys_elab.time) reports 33,304 KiB
maximum resident set size and exit 0 (SHA-256
`061f6264b11dd9d4c8e687abbd404dd3ba1809226407160e768c51ddba155a50`).
This is frontend elaboration of one current source, not ASIC place/route,
FPGA placement, a hardware integration build, or legacy/neutral final-job
equality. The local Yosys version also differs from the archived metrics job.

## Phase 0C disposition

P0C-01 remains open until a reviewed neutral stage proposal is resolved by
the shared contracts package. P0C-02 remains open for selected ASIC,
FPGA metrics and FPGA hardware elaborations under their actual frontend and
defines, with black-box, clock and memory checks. P0C-03 remains open until
each selected neutral final job is compared to an executed legacy job, with
the missing archived ASIC `rtl.f` and provenance limitations recorded.

On this host, the OSS CAD Suite Yosys and nextpnr launchers work, as do
system Verilator and GHDL. The expected OpenROAD flow scripts and GHDL
converter directories are absent from the local RV-Bench toolchain, and
Synlig and Vivado are not installed in the inspected PATH. No synthesis or
place/route job was launched to compensate for those missing inputs.
