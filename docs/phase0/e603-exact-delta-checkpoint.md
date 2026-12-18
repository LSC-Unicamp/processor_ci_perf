# e603 exact ASIC delta and active RAM proof

`core.e603_exact_delta.prove_e603_exact_delta` rechecks the pinned prepared
e603 source tree against the archived discovery, first ORFS job, corrected
synthesis job and technology-library receipts. The prepared tree is **not** a
Git checkout. The upstream revision and preparation patch come from those
linked, byte-checked receipts; this proof does not claim a current Git HEAD.

The corrected final job lists eight source files in the original `rtl.f`
order and consumes `design/core/global.v` with `SYNTHESIS`. Six files are
common with the six-file FPGA active graph. The archived FPGA frontend argv
listed a seventh file, inactive `e603_gnrl_tech_ram.v`; a six-file final FPGA
job still needs its own replay. The two members beyond that six-file active
graph have different owners:

| Member | Exact disposition |
| --- | --- |
| `design/tech/e603_gnrl_tech_ram.v` | Active ASIC core source absent from the selected six-file FPGA graph. A neutral ASIC include cannot be derived until the Discover simulation base is established. |
| `syn/techlib/library/std_lvt/verilog/std_lvt.v` | Original target technology library, pinned by the checked final ORFS job; a target-profile asset, not a neutral core include. |

The proof copies the eight checked source files and consumed header into a
private input tree, checks their hashes, and elaborates the original files
with Yosys Slang under `SYNTHESIS`. The command's ordered arguments match the
final filelist. Slang's `--show-parsed-files` order reflects parsing and is
not itself the final `rtl.f` order; its opened set and single consumed header
are checked separately. The proof receipt retains lossless compressed frontend
logs and their hashes, plus the elaborated JSON hash and bounded structural
witness; the 153 MB raw JSON is not retained. The elaborated JSON retains
`e603_core_rams`, its one-bit `core_clk_aon` input, 18 reachable specialized
`e603_gnrl_tech_ram` providers, 18 exact instance port and width bindings,
18 memory declarations, and no reachable blackbox. The target library is
listed and byte-pinned but has **no active LVT cell** under these selected
defines; its binding must not be described as active or behaviorally proved.

The frontend reports ten `-Wshift-count-overflow` warnings at lines 17368,
21769, 61016, 61206, 61403, 61602, 63042, 97621, 113698 and 152848 of
`design/core/e603_core_wrapper.v`. All are retained as unresolved RTL semantic
diagnostics. They do not contradict the RAM interface witness, but the proof
does not waive them for behavior or equivalence. Unexpected warning text,
changed source or header bytes, changed archived membership or a changed RAM
binding fails closed. One focused local real-tool test and its header-drift
control exercise these boundaries.

The result is a source-membership and active RAM interface proof. It does
not publish a neutral config, qualify target timing or routing, or establish
technology-cell functional parity. The corrected ORFS mapped synthesis is a
separate target-job result. The later
[Discover source publication](../../../processor_ci_discover/docs/perf-e603-source-publication.md)
uses an independently linted four-file simulation base; it does not alter
this proof's original comparison basis. The frozen roadmap checks and
denominator are unchanged.

This phase stops at the checked-job comparison: the ASIC active graph uses
`e603_gnrl_tech_ram.v` where the selected FPGA active graph does not, and `std_lvt.v`
is a target asset. Neither graph is an established Discover simulation base,
so a neutral stage patch remains undetermined. The interface witness rules
out a missing or wrongly bound provider in this job; it does not judge the
logic implemented by that provider. RTL and memory correctness work belongs
to a later phase.
