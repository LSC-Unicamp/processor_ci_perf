# Selected VHDL inputs for the 30-core ASIC diagnostic

The first [ASIC pass](real-core-30-asic-first-pass.md) stopped NEORV32,
NOEL-V, and ReonV before ORFS because no VHDL-to-Verilog route had been
selected. `scripts/asic_corpus_vhdl.py` now prepares one conversion for each
of those three exact audited inputs. It validates the fixed top, config and
source revision, and every original selected source byte against the immutable
30-core archive before invoking the previously checked GHDL conversion.
Changed source bytes, source order, top, revision, or conversion output fail
closed.

| Core | Source and generic selection | Fresh conversion evidence |
| --- | --- | --- |
| NEORV32 | 20 ordered VHDL-08 files in `neorv32`; default selected CPU generics | Exact converted SHA-256 `099d71fc4c790b21b5f1b8e8444bc9939ae465be7bce5803b3d1969ab42d5898`, matching the checked source manifest and conversion tool pins. |
| NOEL-V | The 108-file GRLIB projection removes two unreferenced simulation transactors and adds two pinned `techmap` implementations; VHDL-93c, `busw=32`, `-fsynopsys --no-formal` | Source-root-normalized converted SHA-256 `9294f99083ad392b0755d047cd87b34450e395c7d6f4f17f729db02bbd2684ae`, matching the checked projection. |
| ReonV | 109 ordered VHDL-93c files in their declared libraries; `clk2x=0` | Source-root-normalized converted SHA-256 `5ce61aca03f6d476a60c9d6f11299c49f5435fd4a2ee7e0f5c5c690cbf74733f`, byte-identical after path normalization to the earlier checked GHDL output. |

The new source-only conversions ran serially under
`/home/gabcro/.cache/processorci-perf/asic-vhdl-final-20261219/`.
Their retained JSON receipt hashes are NEORV32
`36342a380f04c5596e10c86ee0ff3ac5be793bf27c77655bfbc227a192a920bc`,
NOEL-V `bdac7722352f099c2a2f6d87a0dac1354a8e7fb8efbae50311a3579740da621c`,
and ReonV `796137eb55dfe17bf7f25805394349e73b4679f06e47503df82a8721a6302201`.
Three mutation controls for each core rejected changed revision, source
order, and top before conversion. Syntax and diff checks passed.

The module returns a single `converted_path` for a fresh ASIC synthesis
filelist, plus original/projected source pins and the conversion receipt.
It is **diagnostic input preparation only**. The current selected neutral-job
ASIC inspection records `vhdl_conversion: None`, and no selected ASIC service
plan admits these derived files yet. A qualifying stage job must separately
bind the converted file to its original VHDL source receipt, ASIC clock and
target, memory policy, and design-preservation evidence. This conversion
alone supplies no mapped area, timing, physical, or behavioral claim.

## Bounded ASIC synthesis rerun

The exploratory corpus runner later consumed each newly converted file as
`/work/vhdl_converted.v` in its Slang/ASAP7 ORFS synthesis job. These three
jobs ran serially under
`/home/gabcro/.cache/processorci-perf/corpus30-asic-vhdl-rerun-20261219/`.
The result receipts pin the exact original sources, conversion, filelist,
template, Docker image and command. The conversion inputs are selected
diagnostic profiles, not neutral-job ASIC service selections.

| Core | ORFS result | Result JSON SHA-256 |
| --- | --- | --- |
| NEORV32 | `synthesis_completed`; exit 0, fresh synthesis statistics SHA-256 `d88cc8182ac5092a8ab5201ef7371c0256483aeeca6d398ad9c4cb3c86b2440e` and zero-problem check SHA-256 `d65e9838b8ae8683807ab7ff2e3a32a35f4a6e2519576288b2b535b264b1cf12` | `749e6fdbe3776fea28733ccedfe15809908a8e5718f8f115a610fdf9fd9bc1fd` |
| NOEL-V | Converted source reached synthesis; exit 2 at `Synthesized memory size 4096 exceeds SYNTH_MEMORY_MAX_BITS` | `d854981606d655a7b24ace15d45c24431ca13a0ec7e8554066fd5fdd237c04b2` |
| ReonV | Converted source reached synthesis; exit 2 at the same memory-limit diagnostic | `c56c72ab70a77dab3764a6cc5257927048e128de3e626977fdfd5ec090a4715e` |

The two failures produced Yosys inferred-memory records. NOEL-V's
`mem.json` SHA-256 is
`30d6b38dd874d57c2051770cc5040f23c4b6b7ab41f4bfaf8defaedd6ef3c10b`:
62 `$mem_v2` cells, 364,353 total bits, and a largest 512 by 32-bit cache
array of 16,384 bits. ReonV's `mem.json` SHA-256 is
`d41a6a63db718687956688080ef4230143a29f9057cf6ff6090d7241ee237d81`:
one 136 by 32-bit register-file array of 4,352 bits. Given the current
strict policy that the cap must exceed both the largest and total inferred
bits, 524,288 bits for NOEL-V and 8,192 for ReonV are source-specific next
limit candidates. Neither value selects a physical memory macro or proves a
completed synthesis job.
