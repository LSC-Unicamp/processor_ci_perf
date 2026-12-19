# Remaining pinned Yosys frontend cases with Synlig

This follows the [RV12/Ibex Synlig replay](real-core-30-synlig-followup.md).
The same byte-pinned Synlig `2d838ed` executable (SHA-256
`88f7805ccdadeee0f0bc770af0cf3eee29ec7671ca0f38e2cae4cad5dee32b3c`)
was selected for the remaining SystemVerilog read failures or fallbacks in
the 30-core ECP5 corpus. Each full run used an isolated root and private
scratch on `/home`; two heavy jobs ran concurrently only while memory and
scratch preflights passed. No core source bytes or production defaults changed.

For RS5, Grande-Risco-5, scr1, and cv32e40p, the config SHA, source revision,
ordered source paths and hashes, include directories, images, top, and
constraint SHA match the archived [first pass](real-core-30-fpga-first-pass.md).
NF5 matches the accepted [checked FPGA profile](real-core-30-yosys-checked-profiles.md),
including its source-backed `SIMULATION` define. A `placed` result below
belongs to the **selected parser** in the flow record, which can differ from
the requested Synlig parser.

| Core | Sources | Synlig SystemVerilog attempt | Selected parser and result | Receipt SHA-256 |
| --- | ---: | --- | --- | --- |
| RS5 | 19 | Read and link passed first try | Synlig `read_systemverilog`, observed ABC9; placed in 43.600 s | `c57638c66e875a5d6d4632adcfcfcd804b4da821d8fbdd8ead11a676a571d341` |
| Grande-Risco-5 | 17 | Read and link passed first try | Synlig `read_systemverilog`, observed ABC9; placed in 88.549 s | `4e940fd0903b2d9544f48662e0d8e3c3b9d7a4b805fc3c6a279da41521e57a37` |
| NF5 | 29 | Surelog rejected pinned source literals | Synlig binary's native `read_verilog_sv`, observed ABC9; placed in 55.388 s | `89e574ac1e5aa0a8645d9a979622ac349c93d92fc887b5caf457d197e4414bf7` |
| scr1 | 21 | Macro undefined under the shared compilation unit | OSS Yosys `read_slang`, observed ABC9; placed in 62.637 s | `2df0afff48218b6ba3777131412c4679104d044ecba0eec9e861e75eab821521` |
| cv32e40p | 28 | Synlig reader exited `-11` before completing read | OSS Yosys `read_slang`, observed ABC9; placed in 51.588 s | `f21e163c93b7e037899218f80b2eb505a0e171d29cbafcf92bf0ddf1ae6f4e5e` |

The [five compressed JSON receipts](real-core-30-synlig-remaining-receipts.json.gz)
have SHA-256 `4b51dd198027fe405434ea1f913c514a279f90a8de8d77d5379555c1f1e7b70b`.
Raw logs and generated projects remain in separate
`~/.cache/processorci-perf/corpus30-synlig-remaining-*-20261219/` roots.
All five full runs have nonempty placement reports, but NF5, scr1, and
cv32e40p are **not** Synlig SystemVerilog successes.

## Bounded frontend diagnostics

The scr1 header `scr1_dm.svh` has a global `SCR1_INCLUDE_DM_DEFS` guard around
module-local parameter declarations. The pinned order includes it through
`scr1_tapc` before `scr1_dmi`; one shared compilation unit then leaves
`SCR1_DBG_DMI_OP_WIDTH` undefined in `scr1_dmi.sv:70`. Separate reads and a
single `-fileunit` read removed that preprocessing error. The separate reads
then failed translating `scr1_pipe_top.sv:581` to RTLIL. `-fileunit -defer`
followed by `-link`, with or without `-fileunit` on link, found no selected
top; a one-call `-fileunit` read reached elaboration but hit the same RTLIL
translation error. The final direct probe script/log SHAs are
`937ad2cbc73e2b4aba96f3a3d9b07d1503960e2cc12fa1e5e00cacb911623b58` /
`556acb25dad6629def743c95c44fca5efd780cedc61c4b4518a229e8b880c44d`.
No scr1 synthesis was attempted after these parser probes. The existing
Slang fallback remains the qualified route.

Cores-VeeR-EL2 has a separate unresolved selected top-interface case. Its
pinned config, source revision, all 55 ordered source hashes and seven
prepared-file hashes match the archive. A read/link-only Synlig probe parsed
the files with zero Surelog errors, then exited `139` during
`read_systemverilog -link -top el2_veer_wrapper` before synthesis (9.046 s,
858,000 KiB peak RSS). Script/log SHAs are
`7b68884ded21970072c029c8d8f2003ab1c7cb502e8425bfb88bfeb5d4bc87aa` /
`e792992723873559931a0a69f64b1276174ae3c4e53619c0f0590623f4c8449d`.
The archived Slang `--allow-toplevel-iface-ports` candidate reached ABC9
mapping but timed out; it is not a placement qualification. No full VeeR
Synlig mapping run was launched after this reproducible link crash.

The pinned Synlig release therefore improves RS5 and Grande-Risco-5's
frontend selection, while the existing fallback already preserves the other
three full-run outcomes. These results do not justify a global Synlig-only
default or a core RTL change. The remaining scr1, cv32e40p, and VeeR issues
are bounded Synlig translation or crash limits; VeeR additionally needs a
qualified mapping/target profile after its source-backed top-interface option.

The later [VeeR checked profile follow-up](real-core-30-veer-checked-2026-12-19.md)
qualified its Slang interface read and classic-ABC synthesis. The selected
ECP5 target did not fit, so placement and timing remain unavailable.
