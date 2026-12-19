# Published stage-input review for two ASIC corpus cases

The audited first pass prepared RISCuinho and riscv_fpga with the archived
RV-Bench patches at SHA-256 `9e8967ae…` and `f3e1db99…`. Discover's later
published neutral configs pin reviewed patches `93671768…` and `f682f10d…`.
Those are different source bytes at the same upstream revisions. The corpus
runner must keep the original first-pass receipts intact and label any use of
the later publication as a new prepared-input replay.

## RISCuinho: explicit published-input replay

The opt-in `--published-riscuinho-config` path uses the existing checked
RISCuinho preparer. It requires the exact published neutral config SHA-256
`e54d50d8c05b03d3722078cb779239a45b21d416d43827840725c832160eaa04`,
the upstream revision, reviewed patch and image pins, all ten candidate source
hashes, four consumed header hashes, the published eight-file no-define ASIC
selection, and the previous synthesis receipt. The previous receipt provides
the 18,432-bit memory limit and `clk` target input. The source's no-define
`config.vh` spells `../memory/prog_32.hex`; from this runner's `/work` cwd that
resolves to `/memory/prog_32.hex`. The opt-in route stages the checked image in
the isolated output and bind-mounts only that directory read-only at `/memory`.
Default audited preparation and other corpus rows are unchanged.

One isolated current-image ORFS/ASAP7 run with the eight-file source list,
`make -j1`, 12 GiB/24 GiB container cap and 180-second wall cap exited 0 in
65.095 seconds. Its final structural check reports zero problems; the mapped
`RISCuin` top has 291 local cells and seven submodules. The exact raw result
is `/home/gabcro/.cache/processorci-perf/asic-supported-review/riscuinho-orfs-current-patch/runs/02-RISCuinho/result.json`,
SHA-256 `7ad2d6aa4e3d8151d7e8bab6438ef144c4872b97add996cf395c79721317a949`.
The generated filelist, Make input, run log, final statistics and final check
SHA-256 values are respectively `f7f1ca5d…`, `81e376b5…`, `b2e4a342…`,
`8ef26680…` and `57102e90…`; the full digests remain in the raw receipt and
local artifacts. This is a new exploratory synthesis result. It does not
replace the archived failure or qualify timing, physical memory, or behavior.

A focused two-case source test passed. It verifies the exact publication and
prepared image, and rejects changed revision or neutral bytes before any
source preparation. Syntax and diff checks passed. The frozen roadmap was not
changed.

## riscv_fpga: published source is still a frontend boundary

The published neutral config has an embedded approved patch against upstream
`def2d90ed133fc0c052478dcbe6663295cdf8c21`. Discover's bounded
materializer applied it in an isolated tree and rechecked the nine selected
source hashes and staged `rom.txt` hash `5fbc9a32…`. This confirms a
prepared-input mismatch in the archived corpus. The reviewed source still
contains the clocked `mandelbrot.v` mixed assignment rejected by ORFS Slang.
A separate private diagnostic changed that assignment and synthesized, but
the edit is not in the reviewed publication and is not selected here.

The exact nine-file source and ROM admit an **opt-in native Yosys frontend**
without changing RTL. A fresh ORFS/ASAP7 run set `VERILOG_FILES` to those
ordered `/source` paths and left `SYNTH_HDL_FRONTEND` empty; the pinned ORFS
preamble then uses `read_verilog -defer -sv`. It used the prior candidate's
65,536-bit memory limit, the source-backed `raw_clk` input, `make -j1`, a
12 GiB/24 GiB container cap and a 120-second wall cap. The one run exited 0
in 69.175 seconds, reported zero structural problems, and mapped the `riscv`
top with 13,344 local cells. Its log, final statistics and final check SHA-256 values are
`f58193258527f0148d1b9325df143b7dfbf70bd3d438ff68eaf1841e31dfc996`,
`f25d032152ed9c103163fb7d9147eff498d36685de74b77bec64d7c1cf86a538`
and `45925c2a332cbcdc25ef3ebe90950d483aefc3201e74efc0cb4a024610ad077d`.
The full source, Makefile, tool argv and resource preflight are retained in
`/home/gabcro/.cache/processorci-perf/asic-supported-review/riscv-fpga-native-orfs/result.json`
at SHA-256 `6ba5d67babf0e13533c135372851d18572dea04460369a819269b6e436cc3dd8`.
This is a separate current-patch exploratory synthesis profile, not a
revision of the archived Slang failure or physical ASIC qualification.
