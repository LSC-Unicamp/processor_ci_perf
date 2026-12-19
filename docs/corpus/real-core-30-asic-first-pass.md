# Thirty-core ASIC synthesis diagnostic

This is the ASIC counterpart to the [audited 30-core selection](real-core-30-audit.md).
The [bounded workflow follow-up](real-core-30-asic-followup.md) records the
source-pinned fixes and reruns without changing this first-pass receipt.

All 30 rows were attempted with the fixed top, pinned RV-Bench config and
prepared source revision. The [result table](real-core-30-asic-first-pass.csv)
records one outcome per row, and the [compressed receipts](real-core-30-asic-receipts.json.gz)
retain the selected file hashes, Docker argv, generated filelist and template
hashes, status, and raw-log hashes. Their SHA-256 values are respectively
`eaa39872f920beb599fe38c96e494ce76a69ab47463ec7bd90ab851b58e35748`
and `3714cf5431bff84d28b333c01319f4f91f3d259ed0356ea52bdcb70b579844f1`.
Raw logs and generated ORFS projects remain under
`/home/gabcro/.cache/processorci-perf/corpus30-asic-20261219/runs/`.

The reusable launcher is `scripts/run_real_core_asic_corpus.py`. It renders
Perf's `openroad.j2` and invokes the pinned ORFS/ASAP7 Docker image's
`check-yosys check-openroad synth` targets in isolated build roots with one
worker, a 12 GiB memory cap and a 120-second stage cap. It uses published
Discover ASIC source selections where present, otherwise the audited release
config source list. VeeR-EL2 and CVA6 reuse the previously pinned dependency
preparations. A fresh replay uses:

```sh
python scripts/run_real_core_asic_corpus.py ROOT \
  --prepared-root /home/gabcro/.cache/processorci-perf/corpus30-prepared \
  --start 1 --stop 30 --timeout 120
```

This is **exploratory synthesis**, not 30 qualified ASIC jobs. The generic
runner does not create reviewed per-core clock, memory-macro, VHDL conversion,
or target profiles, and it does not exercise physical stages or the selected
ASIC MCP catalog. Its default `CLK_PORT=clk` is a tool launch value for
configs with no clock binding, not evidence that `clk` is their clock. A
completed ORFS check cannot establish timing, power, preservation of intended
logic, or processor correctness.

## Outcomes

| Result | Count | Configs |
| --- | ---: | --- |
| Synthesis and zero-problem Yosys check | 7 | PicoRV32, riscv_pipeline, Hazard3, KianV, Ibex, SCR1, CV32E40P |
| Frontend or input stop | 13 | RISCuinho, riscv_fpga, Stardusten, PipyV, RS5, RV12, RV32IC-CPU, Evensgn, NF5, Anfield, Aquila, e203, VeeR-EL2 |
| Default memory limit | 6 | e603, Pequeno-Risco-5, SparrowRV, Grande-Risco-5, VexRiscv, CVA6 |
| Bounded mapper timeout | 1 | TinyRV |
| No selected VHDL ASIC route | 3 | NEORV32, NOEL-V, ReonV |

The seven completed reports have a named top, a `synth_stat.txt`, and
`synth_check.txt` ending in zero problems. The CSV's `top_area_reported` is
the **design-hierarchy** top-area line where present. The ordinary per-module
area lines are not a whole-core area value. These numbers are not promoted to
the qualified metric schema without design preservation and target evidence.

## Workflow gaps exposed

1. **Stage profile projection is incomplete.** The six memory stops reach
   ORFS's default `SYNTH_MEMORY_MAX_BITS=4096` policy. The selected e603 ASIC
   job already proves a larger, source-backed policy can synthesize; the other
   five need their own reviewed memory or macro disposition. This diagnostic
   does not globally raise the limit or mock RAMs.
2. **The generic ASIC route lacks VHDL admission.** The three VHDL configs
   fail closed before ORFS. Existing FPGA conversions cannot be assumed to
   preserve the intended ASIC source, library and generic selections. Each
   needs an ASIC-specific input receipt before synthesis.
3. **Filelist paths need quoting.** RV32IC-CPU initially failed because Slang
   split `RTL/Other Units/...` at the space. A one-file Slang probe showed
   quoted filelist entries are accepted. The corpus runner now quotes such
   entries; a fresh RV32IC retry passed file opening and then stopped on
   undefined `BR_BEQ` and related macros. Its separate raw receipt is under
   `/home/gabcro/.cache/processorci-perf/corpus30-asic-space-recheck-20261219/`.
   This runner correction does not yet extend the selected ASIC service's
   filelist contract to arbitrary space-containing paths.
4. **Frontend settings and source preparation need explicit ASIC profiles.**
   PipyV, RS5, NF5, Anfield, Aquila, the corrected RV32IC run and VeeR-EL2
   expose macro compilation-unit or interface selection errors. RV12 hits a
   Slang internal frontend error; a reviewed alternative frontend may be
   appropriate. RISCuinho, riscv_fpga, Stardusten and Evensgn hit assignment
   constructs rejected by this frontend, with RISCuinho and riscv_fpga also
   missing program-image inputs. e203 needs an explicit timing-control source
   policy. These are *diagnostics*, not accepted RTL repairs or evidence that
   the processors are invalid.
5. **General ASIC service coverage is narrower than this corpus.** The
   selected inspect/plan/start/result path has pinned PicoRV32 ordinary and
   riscv_fpga macro profiles. It cannot automatically admit all 30 audited
   source and target shapes. The exploratory runner tests the actual ORFS
   synthesis boundary but does not validate general MCP planning or repair.

TinyRV reached ABC mapping before its 120-second cap, so this run establishes
a resource boundary only. The first RV32IC filelist failure and its corrected
retry are both preserved. No core RTL, frozen roadmap check, or published
neutral config was changed by this diagnostic.
