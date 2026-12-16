# PicoRV32 selected ASIC final job with higher memory

The locked RV-Bench image `sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e2c`
ran the current Perf ASIC CLI on the pinned 94,657-byte `picorv32.v` (SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`).
The container used one ORFS worker, two available CPUs, 28 GiB memory and
60 GiB memory-plus-swap limits, and a 1,800-second timeout. The current
generated filelist and OpenROAD make config have the same byte hashes as
the preserved 8-GiB attempt. The [machine receipt](artifacts/picorv32_asic_highmem_receipt.json)
(SHA-256 `a13febac2fc5390d049b7f216bcfba7cfbbdc13c07537a5a1242344a386a277a`)
pins the image, lock, asap7 tree, Perf sources, derived inputs, exact command,
resource preflight, and saved artifacts.

The Perf command exited **0** after synthesis, floorplan, placement, CTS,
detailed routing, extraction, and final reporting. Yosys `check` found zero
problems. The selected top remains `picorv32`; synthesis mapped 12,055 cells,
including 1,597 flip-flops. Detailed route ended with **zero DRC violations**
and antenna checks found zero pin or net violations. Wall time was 24:57.75,
peak process RSS was 13,565,816 KiB, and GNU Time recorded zero swaps. The
[final report](artifacts/picorv32_asic_highmem_finish.rpt),
[Perf CSV](artifacts/picorv32_asic_highmem_report.csv.gz),
[mapped final netlist](artifacts/picorv32_asic_highmem_final.v.gz),
[stdout](artifacts/picorv32_asic_highmem_stdout.log.gz),
[stderr](artifacts/picorv32_asic_highmem_stderr.log.gz), and
[time record](artifacts/picorv32_asic_highmem.time) are separate from the
earlier stopped run.

**The selected timing target did not pass.** The final report lists 1,597
setup violations and worst slack `-870.54` against its 10-unit clock period;
hold violations are zero. The flow also reports 28.48% worst-case IR drop.
Input/output delays and some endpoints are not fully constrained. These
figures qualify neither useful frequency nor signoff PPA. Phase 0 uses this
job to establish the selected source path and a completed final compilation
outcome; ASIC timing/PDN quality remains a later target-profile issue. Exact
historical ASIC final-input equality is unavailable because the archived
`rtl.f` and external tool/PDK bytes were not retained. That absence remains
visible in the comparison receipt.
