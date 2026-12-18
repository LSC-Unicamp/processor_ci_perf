# e603 pinned ASIC target qualification

`core.e603_target_qualification.qualify_e603_asic_target` rechecks the
previously executed [corrected ORFS/asap7 synthesis](e603-corrected-asic-synthesis.md)
against the exact e603 source proof. It does not launch another synthesis
job. The first corrected run took 545.82 seconds and peaked at 9,191,316 KiB
OpenROAD RSS; repeating it would add no evidence to the source and artifact
comparison. The validator pins the eight original filelist members and their
order, the consumed `design/core/global.v` header, source bytes, corrected
Make file, Slang/SYNTHESIS projection, Docker image ID and target clock-gate
asset, generated SDC, raw bundle and the two cached mapped outputs. A changed
input or missing output fails closed.

The mapped synthesis evidence is real: ORFS reached `synth`, the Yosys check
reported zero problems, and the saved top stat records area and sequential
cells. The final filelist order is exact; the corrected ORFS log did not print
one complete expanded frontend argv, so actual Slang parse order is not
claimed to equal filelist order. The separate exact source proof checks active
RAM binding and parsed-file membership. The original `std_lvt.v` is a pinned
target-library member, not a proven active LVT cell binding under the selected
defines.

The result is **synthesis-only structural and input qualification**. Slang
reported ten instances of one `-Wshift-count-overflow` warning in
`e603_core_wrapper.v`; this is an unresolved RTL semantic risk despite the
zero-problem Yosys check. The mapping log also records ten ignored ASAP7
clock-gate blackboxes and 21 skipped large platform cells. After mapping,
the stat contains no memory bits and records 563,268 `DFFHQx4` and 34,528
`DFFASRHQNx1` cells: the inferred RAMs were expanded into flops rather than
bound to an SRAM macro. This job therefore does not qualify realistic ASIC
memory area, timing or power.

**Phase boundary:** this check decides the source delta and target-file
membership. The mapped run is evidence that the selected files reached the
intended synthesis job; it is not a correctness test for e603 or its memory
implementation. The RTL warnings, flop mapping and incomplete floorplan are
recorded for later phases. They do not require a core or macro repair to
finish this source-delta decision.

The pinned floorplan continuation timed out during setup repair with 213
unclocked register/latch pins and 840 unconstrained endpoints. The SDC names
`core_clk_aon` at 10 ns, but that alone does not qualify clock coverage or
timing. No completed placement, route, functionality, technology-cell parity
or neutral config publication follows from this checkpoint. The frozen
roadmap checks and denominator are unchanged.

## Paired replay and review

Run `python -m scripts.qualify_e603_asic /tmp/perf-e603-stage OUTPUT_DIR`
from the Perf repository to produce a fresh source proof and target
qualification receipt in one bounded invocation. The command re-elaborates
the pinned original RTL, then rechecks the saved corrected ORFS result; it
does not rerun the 545-second synthesis job.

The independently reviewed [source proof](artifacts/e603_exact_delta_qualification_proof.json)
and [target receipt](artifacts/e603_asic_synthesis_qualification.json) are a
paired local replay. Their SHA-256 values are
`50acabc7ece2ba0ea2d7def423b2de2a2eac0fa8533637e5b0dc96f5dd3b3285`
and `56f5ce85256a3ea40019cd219bed4da3634c4cf31a9079d58a0a1a904be742`.
The target receipt contains the source proof's canonical SHA-256 so that a
different proof cannot be substituted. The two focused tests passed on the
final branch, and independent review accepted the source and synthesis-only
target boundaries. The prepared source tree used by this receipt is not a Git
checkout. At this checkpoint, no Discover neutral config was published; the
RAM difference was measured relative to a selected FPGA graph. The later
[Discover source publication](../../../processor_ci_discover/docs/perf-e603-source-publication.md)
embeds the reviewed patch, selects an explicit four-file simulation base and
qualifies a new six-file FPGA frontend input. It does not change this earlier
ASIC target receipt or qualify correctness and physical metrics.
