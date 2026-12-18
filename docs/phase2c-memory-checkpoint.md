# Phase 2C memory-macro foundation checkpoint

Status: **Open**. This checkpoint provides source-bound inventory and a fail-closed,
scratch-only macro handoff. It does not certify an ASIC macro run.

## Selected published job and organization

Discover's published `perf/v1/riscv_fpga.json` has SHA-256
`02e71d4b2c460b7208ae87ef3f0eba963819ef39648b41881a91225ba04df98d`.
Its ASIC top is `riscv`, using the reviewed source preparation against upstream
`def2d90ed133fc0c052478dcbe6663295cdf8c21`; the local prepared checkout
is at `8df114c7bbface803f28a518e71f564570ccdd34`. Relevant prepared
source pins are:

| Source | SHA-256 | Source-bound observation |
| --- | --- | --- |
| `src/ciscv.v` | `4a817dfee4f3193491df1d1b68ba80e6fb0a89f6d051f514950e182d4dcc1377` | Top instantiates `memory_bus`. |
| `src/memory_bus.v` | `64677319ec7715426a5da3835aec9d207102042a420855ef8559fc3455c24172` | Instantiates two `ram` modules and one `rom`. |
| `src/ram.v` | `1ba64bccc2c147b3c25f13fee5b0f859f5e1d67fc4cdd74869d9537c49c0af30` | Each `ram` has four 1,024 × 8 arrays, clocked reads, and active-low byte-lane write mask. Candidate: eight arrays total. |
| `src/rom.v` | `b20508831f5f76fcaf350a508fc8ce944141e8c7a09a1e27a781ffdf30aff8ac` | One 1,024 × 32 initialized asynchronous ROM. Unsupported by the selected synchronous RAM macro. |

The eight-RAM count and port shape are a source hypothesis pending a pinned
Yosys `memory -nomap` elaboration. The ROM must remain in the selected source
list. The inventory API traverses the actual saved top hierarchy, counts
instances rather than just module definitions, reads binary Yosys parameters,
and distinguishes no arrays, arrays hidden by translation guards, unsupported
ports, and incomplete catalog or hierarchy. It cannot infer physical views
from source declarations.

## Pinned generator and disposable views

The pinned `rv-bench:cf84007` image includes ORFS platform views but lacks
`tools/FakeRAM2.0` and a `fakeram7_1024x8` pair. The RV-Bench MCP branch at
`943c1ccd8dc2d10095c17182d67f962d445e97f3` supplies a reviewed ASAP7
process recipe and tool integration, but not the generator itself. A disposable
sparse checkout of upstream OpenROAD-flow-scripts at
`307a24571ef04198b15a8bb36761f56468e00a96` supplied
`tools/FakeRAM2.0/run.py`. The process recipe plus one 1,024 × 8, one-bank SP
shape were written to `/tmp/perf-phase2c-fakeram-307a245/shape.json` and
generated views in the adjacent `views/` directory. No prepared source was
changed, and no synthesis ran.

| Disposable artifact | SHA-256 |
| --- | --- |
| `shape.json` | `03ddea8539a14ec50403573814d1fb5815c8e6a6aa876745baefb474d02bde27` |
| `fakeram7_1024x8.lef` | `85ce599a9facd5e6739eb0a718f803b865fff94d81f451d245d6ff59ca41b862` |
| `fakeram7_1024x8.lib` | `d25362533edba9f8eec72729267d393ce2d84b8d60f0ebabde4118593b077b32` |
| `fakeram7_1024x8.v` | `be868e18b00fb465bd3c97fc67fd9ca5cd2b8bdf6601324c6bca19108bf3c46e` |
| `fakeram7_1024x8.sv` | `c92f66e6783070ce4320acda94f4edcef76408dc66f56d871992150f4f7a0830` |

The generator revision is **additional provenance** relative to the pinned
image, not a claim that it matches the image's ORFS installation. The handoff
requires matching hashes for every ordered source, wrapper, LEF and Liberty,
and copies the views and wrapper to disposable scratch. Missing views fail
before any output is written. The proposed wrapper has not been authored or
approved, so neither these views nor the API constitute a binding.

## Functional limits and next bounded run

FakeRAM's behavioral model reads on every enabled rising edge, including
write cycles, and drives unknown output when chip enable is low. The current
`ram.v` retains `data_out` during writes, suppresses individual 8-bit bank
writes with active-low `write_mask`, and reads only during nonwrite cycles.
The eight separate 8-bit macro instances can represent each byte lane, but
read-on-write, output hold, latency, and unknown behavior require an explicit
wrapper review. Replacing all four lanes by one full-word macro would lose
partial-write semantics and is suitable only for an explicitly labeled area
estimate. The asynchronous initialized ROM has no matching generated view.

After the shared ASIC slot is released, a bounded next run can (1) capture
the exact selected Yosys `memory -nomap` JSON and verify the inventory, (2)
review an eight-lane scratch wrapper and ordered source substitution, then
(3) run one macro-enabled ASIC synthesis job and compare macro types/counts,
remaining `$mem`, black boxes, top and output pins. The job's exact argv,
source and generated-view hashes, logs, and resource use must be recorded.
The current `diagnose_macro_netlist` helper can inspect the saved post-synthesis
structure; it does not establish timing, placement or functional equivalence.

Focused pure tests: `python -m pytest -q tests/test_phase2_asic_memory.py`
passed 4/4. No HDL, generator, or simulator test was added to that suite.
