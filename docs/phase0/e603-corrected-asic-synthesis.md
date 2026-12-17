# e603 corrected ASIC synthesis

The [first pinned final ASIC job](e603-final-asic-job-source-review.md) stopped
at ORFS's default `SYNTH_MEMORY_MAX_BITS=4096`: e603 inferred 562,952 memory
bits in 19 memories, with a largest instance of 131,072 bits. Its default
`CLK_PORT=clk` also did not name the `e603_core_rams` clock port. This follow-up
reused the same eight source files, top, image, platform, include directories,
`SYNTHESIS` define and `rtl.f` SHA-256
`83dab3608e57968c7beb386e1dbf14bd62266cf3d0252b26295680ca988daede`.
It changed the prepared job to `SYNTH_MEMORY_MAX_BITS=1048576` and
`CLK_PORT=core_clk_aon`. These are job-specific settings; no global Perf or
RV-Bench default changed.

The corrected `make -j1 check-yosys check-openroad synth` completed with outer
exit 0 in 545.82 seconds. Yosys `synth_check.txt` reported **zero problems**.
ORFS emitted mapped Verilog (456,782,237 bytes) and a mapped OpenROAD database
(1,946,594,557 bytes); their hashes and local paths are in the
[machine receipt](artifacts/e603_corrected_asic_synth.json). The emitted SDC
contains `create_clock -name main_clk -period 10.0000 [get_ports {core_clk_aon}]`.
The OpenROAD synthesis process reached 9,191,316 KiB peak RSS. The corrected
job was capped at 20 GiB container RAM and 40 GiB RAM plus swap, with one
worker and a 900-second outer timeout.

The [small raw artifact bundle](artifacts/e603_corrected_asic_synth.tar.gz)
contains the actual filelist, corrected Make config, synthesis logs, Yosys
check and statistics, and emitted SDC. Its [manifest](artifacts/e603_corrected_asic_synth_manifest.json)
pins every member's SHA-256. The two very large mapped outputs remain in the
local cache under their receipt hashes rather than in Git.

One bounded `make -j1 floorplan` continuation used the same corrected job and
read `1_synth.sdc` with `core_clk_aon`; OpenROAD passed `check_setup` and reached
setup `repair_timing`. It did not produce a floorplan database before the
300-second timeout (outer exit 124; 344.74 seconds including Docker shutdown).
The run reported 213 unclocked register/latch pins and 840 unconstrained
endpoints; sampled OpenROAD RSS reached 13,755,132 KiB. These warnings need
separate timing review and do not change the synthesis result. The
[floorplan receipt](artifacts/e603_corrected_asic_floorplan.json),
[raw log bundle](artifacts/e603_corrected_asic_floorplan.tar.gz), and
[manifest](artifacts/e603_corrected_asic_floorplan_manifest.json) retain the
first floorplan boundary. The container was stopped, and no further stage ran.

This resolves the original memory-limit failure and proves a mapped synthesis
result for the pinned e603 ASIC compile inputs. It does not establish
technology-cell functional parity, timing closure or routed ASIC behavior.
The frozen Phase 0 checklist is unchanged.
