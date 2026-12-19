# Thirty real cores on two FPGA target flows

The fixed selection is [the audited 30-core CSV](real_core_30_selection.csv),
with RV-Bench release `bc479527debe00bee704f16a86b2ae739114adad`.
The [Colorlight i9 ECP5 Yosys/nextpnr pass](real-core-30-fpga-first-pass.md)
already exercised all 30 rows. This checkpoint adds one Vivado 2024.2 pass
for every row on the Digilent Nexys4 DDR `xc7a100tcsg324-1` target. Both
flows synthesize the **bare core out of context**. They do not program a board,
generate a bitstream, or validate a Controller workload. Timing without a
reviewed source-backed clock is exploratory.
The Yosys first pass recorded 14 placements, two synthesis-only results,
10 flow failures, three timeouts, and one conversion blocker; its later
ReonV placement is documented in that pass's checkpoint.

The five source/configuration failures in this historical pass have a
[separate checked rerun](real-core-30-vivado-source-repair-followup.md); this
document and its original receipts retain their first-pass classifications.

The Vivado launcher is pinned by SHA-256
`3b15c02533ef5b5bab4a09617086bd431b14aa296e6ea5a29811fe269cf8deb5`.
Each run rechecks its audited config, source revision, every selected source
hash, staged image hash, and the previous Yosys selection receipt before
launch. Runs have isolated roots, one selected top, a wall bound, and a memory
guard. The runner is [run_real_core_vivado_corpus.py](../../scripts/run_real_core_vivado_corpus.py).
Its final SHA-256 is
`71df3f1c17c4a7089e9526b8950bf0e3bc5cd4a4424dc4cb672a10693adf557b`.

## First Vivado pass

| Outcome | Rows | Interpretation |
| --- | ---: | --- |
| Routed | 20 | Vivado reached place and route; Pequeno-Risco-5 subsequently proved to contain zero mapped logic. |
| Synthesis only | 1 | CVA6 used the simulation SRAM wrapper, leaving a black box for its FPGA implementation. |
| Wall timeout | 3 | e603, NF5, and Aquila hit the first bounded limit. |
| Failed | 5 | RV32IC path quoting, three VHDL library jobs, and VeeR's shared macro all stopped before route. |
| Input blocked | 1 | Anfield's launch memory was below the preflight threshold after NF5 terminated. |

These are raw exit classifications, not correctness or certified target
profiles. The original results are immutable; later probes use separate
roots and preserve the failed attempts.

After the bounded follow-ups, the reviewed outcome is **21 nonempty routes,
two synthesis-only target-capacity failures, five source/configuration
failures, and two wall-limited jobs**. The five failures comprise two empty
tops (Pequeno-Risco-5 and NF5), Anfield's RTL error, and NOEL-V/ReonV's
simulation transactor source. VeeR and the FPGA-source CVA6 run are the
wall-limited jobs. These are the latest reviewed results, not replacements
for the first-pass receipts.

## Workflow findings and corrections

- Vivado file reads now preserve paths with spaces. The RV32IC retry reached
  synthesis and later emitted a synthesis-only report under a longer wall
  limit.
- Vivado can read the selected VHDL files in their authored libraries and
  VHDL standard. NEORV32 additionally used the source-backed generic map from
  its checked current config, with four pinned 32-bit zero aggregates
  translated to Vivado's accepted bit-string form; it routed.
- An opt-in ordered Verilog compilation unit carries VeeR's selected macro
  header into subsequent RTL. The macro error disappeared; a longer bounded
  run still did not reach route.
- A zero mapped logic core now fails immediately after Vivado synthesis,
  before placement. Pequeno-Risco-5 reproduced the zero-logic result, while
  the pinned PicoRV32 control retained a nonempty route. A primitive count
  limited to logic, registers, memory, and arithmetic was necessary because
  the empty design still contained interface primitives.

The corrections preserve existing command defaults. VHDL libraries,
standards, and shared Verilog units require explicit options; the corpus
runner derives them from checked source/config evidence.

## Source and target boundaries

NOEL-V and ReonV advance past their initial library errors but encounter
`HWrite` in `dma2ahb_tp.vhd`, a simulation transactor in the selected set.
They need a reviewed synthesis-only source projection before a Vivado route
claim. Anfield's next run reaches a source RTL error at
`Id.v:96` (`Rs1ReadEnable` used in an output connection). NF5's first pass
timed out and its next run hit the memory guard; one relaxed, bounded run
completed synthesis and mapped its selected top to **zero cells**. The new
preservation check rejected it before placement. The longer e603 and RV32IC
jobs produced synthesis utilization
but their LUT needs (75,178 and 156,279 respectively) exceed the selected
device's 63,400 LUT sites. This is a target capacity limit, not a source
selection or Perf launch failure. Aquila routed with a longer bound.
CVA6's Bender FPGA/Xilinx
source selection and its FPGA SRAM wrapper are evaluated separately below.

The CVA6 target selection adds Bender targets `fpga`, `xilinx`, `synthesis`,
and the same `cv64a6_imafdc_sv39` configuration package chosen by the audited
simulation source set. The original ProcessorCI top requires its pinned
`ariane_axi_pkg.sv` adapter package, which is appended before the top. The
unmodified Bender list alone failed at the missing configuration package; the
configuration-qualified list then failed at the missing adapter package.
The final list reaches nonempty synthesis with 51,822 LUTs, 23,598 FFs,
36 RAMB36 sites, and 27 DSP blocks on the selected part. Its synthesis
black-box report is empty. The six-minute run entered global placement and
then hit its wall limit, so routing is still unproved. The initial
simulation-source synthesis-only result and both missing-package failures
remain separate receipts.

## Reproduction and receipts

The first Vivado pass is under
`/home/gabcro/.cache/processorci-perf/corpus30-vivado-20261219/runs/`.
Each row has a `result.json`; launched rows retain `run.log`, generated Tcl,
and hashes for any reports produced.
The companion [result table](real-core-30-vivado-target-pass.csv) records
every first-pass and reviewed follow-up outcome (SHA-256
`08483711e9ab2f34ab4349bbd243119963854dfe5b25bc0ecbfcad25e6861e51`). The
[compressed receipt bundle](real-core-30-vivado-receipts.json.gz) copies the
57 JSON receipts into the repository without changing the raw run artifacts.
Its SHA-256 is
`b3d5395c74abcec26161daf9c696874d46f93af2a891c92140fef916ef162b87`;
decode it with `gzip -dc`.
The default replay command is:

```bash
python scripts/run_real_core_vivado_corpus.py ROOT --start 1 --stop 30
```

The runner requires the prepared 30-core source trees and the mounted pinned
Vivado installation. It deliberately leaves failed rows visible. Hardware
board programming, pin closure, workload correctness, and a 30-core timing
comparison are outside this checkpoint.
