# Pinned VeeR-EL2 FPGA frontend and mapping follow-up

The audited rank-29 `Cores-VeeR-EL2` job keeps its 55 ordered sources, top
`el2_veer_wrapper`, config SHA-256
`b3ae6dd5c1ff57efa31d02a8407e03823dff38c478ce1095ecd0e340fafe2018`,
and upstream revision `aefefae20b77fa61ba306bff36a72f42ae4cc028`.
The prepared header and the wrapper/interface declarations are checked by
exact hashes before the new opt-in frontend option is forwarded. No core RTL
was edited. The existing commands and default ABC9 mapping remain unchanged.

The source-backed top has `el2_mem_if.veer_icache_src el2_icache_export` and
`el2_mem_if.veer_sram_src el2_mem_export`. For this exact job,
`--checked-veer-interfaces` adds Perf's existing
`--fpga-slang-top-interface-ports` option. A fresh run in
`~/.cache/processorci-perf/corpus30-veer-checked-20261219/` passed Slang read
and ECP5 synthesis preparation, then spent the full 600-second wall bound in
ABC9 mapping. It wrote no mapped JSON. The result receipt SHA-256 is
`96d1c6a6a05aefc058189bff490a9eee2d6ccce6e7bf79453d0e0bc82ef6b918`,
and the run log SHA-256 is
`3e60f74d0e912cead41aed2c17644ff653fa1faed9cf0b0c82bc480203f0b3b8`.

An isolated diagnostic used the same pinned read and the documented Yosys
ECP5 stage labels to run `synth_ecp5 -run begin:map_luts`, `abc -lut 4`, and
`synth_ecp5 -run map_cells:`. It produced a checked mapped JSON in 115.71
seconds. This result motivated an explicit `--fpga-classic-abc` option. The
corpus runner requires the checked VeeR interface profile before selecting
this mapper; Perf allows it only with the Yosys ECP5 route and default latch
policy in a metrics-only job. Its flow receipt records the observed mapper.

The full opt-in rerun used
`--start 29 --stop 29 --fpga-frontend yosys --checked-veer-interfaces
--checked-veer-classic-abc --wall-timeout 360` in a second isolated root,
`~/.cache/processorci-perf/corpus30-veer-classic-20261219/`. The selected
flow was `read_slang` plus observed `abc`, and Yosys reported zero structural
check problems. Synthesis completed in the 118.993-second Perf job with a
104,174,856-byte mapped JSON. Its SHA-256 is
`f9687fb72034a55786f508f69e6c86c801d8c7edd59ab014c5c2b914671971d7`;
the flow record SHA-256 is
`03f48618112d67c86c8a333cfcf554a3a5c0a20fc45dbece62eba2b6eb03461a`.

Yosys reports 62,231 `LUT4`, 23,611 `TRELLIS_FF`, and four `MULT18X18D` cells.
nextpnr estimated 67,211 LUT4s against 43,848 available on the selected
Colorlight i9 ECP5 and stopped when no `TRELLIS_COMB` BEL remained. Perf
therefore returned `synthesis_only`, with a synthesis utilization CSV and no
placement or timing report. The result receipt SHA-256 is
`887288a250bd54209617934a00d5f280b4c563187ebc8b0ccd7777e44ba89a56`;
the run log SHA-256 is
`17c9908b15c4fb6117e204c5b7cf0b4270faf3d8bcac714ff949aecbcd45a7c8`.
This is a target capacity result for the selected job, not an FPGA timing or
board qualification.

The two runs used private scratch on `/home` after checks for at least 12 GiB
available memory and 4 GiB free scratch. The original 120-second candidate,
the 600-second ABC9 timeout, the successful classic-ABC synthesis, and the
nextpnr no-fit result remain distinct evidence. The archived Pico FPGA
inspection test skips when its immutable driver and flow-engine hashes drift;
current Yosys flow checks run separately.
