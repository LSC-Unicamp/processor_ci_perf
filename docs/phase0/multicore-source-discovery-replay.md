# Multi-core source-discovery replay

This replay exercises the existing fixed-top source graph and checked frontend
input capture on three more pinned cores. Its compact [machine receipt](artifacts/multicore_source_discovery_probe.json)
records selected files, consumed-header hashes, graph output hashes, and the
first rejection for each case. The frozen Phase 0 checklist is unchanged.

| Core and fixed top | Graph result | Checked frontend result | Interpretation |
| --- | --- | --- | --- |
| PicoRV32 `picorv32` | ASIC and FPGA metrics both select the same pinned `picorv32.v` | Slang and Yosys pass; neither consumes a header | Correct no-delta control across two frontends. |
| e603_hbird `e603_core_rams` | The authored FPGA metrics pool selects six of seven eligible files; `e603_gnrl_tech_ram.v` is unreachable | Yosys passes and opens `design/core/global.v`; the ASIC eight-file pool rejects `std_lvt.v:36` during parsing | One stage can be selected, but no ASIC/FPGA delta can be qualified from this pair. The technology model needs a compatible checked ASIC frontend or a reviewed substitution. |
| riscv_pipeline `xgriscv_480` | ModelSim and Vivado source pools each select six files. Their memory providers are outside this configured top. | Both Yosys `check -assert` runs reject one undriven `alu_480.Zero` problem | Provider selection works for the configured top, but neither variant qualifies as a final ASIC/FPGA compile input. The earlier outer-top memory-provider check is a separate diagnostic. |

PicoRV32 pins source revision `87c89acc18994c8cf9a2311e871818e87d304568`
and the source SHA in the receipt. The e603 candidate universe, prepared patch,
source revision, stage defines, and file hashes are in the [pinned inputs](artifacts/e603_pinned_discovery_inputs.json).
Its FPGA eligibility excludes the authored ASIC technology file; the full
candidate universe remains hash checked. The riscv_pipeline pools and source
hashes come from the earlier [variant qualification](artifacts/riscv_pipeline_variant_qualification.json).
These prepared source trees are local fixtures, so replay on another host needs
the pinned checkouts and their recorded preparation patches.

The riscv_pipeline probe also exposed a receipt bug: Yosys `-ppdump` succeeds
while echoing a non-UTF-8 source comment, but the old capture decoded all output
as UTF-8 and raised `UnicodeDecodeError` before classifying the frontend. The
capture now parses ASCII `file_push` records from raw bytes and hashes the raw
output. A focused real Yosys regression passes with a non-UTF-8 comment. After
that correction, both pipeline variants reach their actual `check -assert`
rejection. This change does not weaken the frontend check.

Together with the previously checked [RISCuinho](checked-frontend-input-comparison.md)
and [riscv_fpga](riscv-fpga-second-core-final-inputs.md) cases, this covers a
no-delta core, two stage-dependent selections, a stage-ineligible technology
model, same-module source variants, and byte-level include capture. It does
not establish general correctness for arbitrary Verilog, VHDL, all backend
parsers, or unreviewed candidate pools. Publication still requires a passing
checked frontend for every target stage and review of its effective job.

The later [e603 model-assisted replay](e603-model-assisted-source-delta.md)
resolves the Yosys parser boundary for graph selection while checking the
unchanged ASIC library with Slang. [Three further cores](additional-core-source-probes.md)
exercise larger source pools and frontend-specific header closure.
