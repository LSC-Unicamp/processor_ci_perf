# Source-pinned ASIC memory-policy candidates

The [30-core ASIC pass](real-core-30-asic-first-pass.md) reached the ORFS
`SYNTH_MEMORY_MAX_BITS=4096` stop on six cores. The pure selector
`scripts/asic_corpus_memory.py` supplies a limit only when the audited config
identity, source revision, top, source order, and every source byte still match
the reviewed evidence. It does not modify a core, choose a physical RAM macro,
or qualify area, timing, or physical implementation.

| Core | Largest inferred memory | Total inferred bits | Candidate bound | Evidence status |
| --- | ---: | ---: | ---: | --- |
| e603_hbird | 131,072 | 562,952 | 1,048,576 | Seven neutral core files plus pinned target-owned library |
| Pequeno-Risco-5 | 32,768 | 32,768 | 65,536 | Exploratory source-pinned candidate |
| SparrowRV | 262,144 | 262,144 | 524,288 | Exploratory source-pinned candidate |
| Grande-Risco-5 | 16,384 | 17,408 | 32,768 | Exploratory source-pinned candidate |
| VexRiscv | 32,768 | 71,168 | 131,072 | Exploratory source-pinned candidate |
| CVA6 | 10,624 | 13,224 | 16,384 | Exploratory source-pinned candidate |

For the five new candidates, the first-pass Yosys log and `mem.json` SHA-256
are recorded in the selector. Each cap is the next power of two strictly above
the total inferred bits. That gives the mapper bounded room to attempt a
flip-flop implementation. It is not a design decision to replace an intended
physical memory macro with registers. A completed synthesis must still pass
the structural check and undergo independent target and memory-architecture
review before a neutral ASIC job or selected service profile can adopt it.

**e603 target-library distinction.** The published neutral ASIC stage
intentionally selects seven core sources. The previously accepted final ASIC
job selected those seven plus the target-owned standard-cell model
`syn/techlib/library/std_lvt/verilog/std_lvt.v` at SHA-256
`efc129d7d85dbc7985bdf55aca6303a9688137a37aba2101b5ab6c2d4b9d1d1e`.
The selector requires the exact seven-file neutral core digest, then separately
checks the target-owned model's bytes and returns its insertion at index five.
The resulting final eight-file digest must equal the
[accepted job](../phase0/e603-corrected-asic-synthesis.md) input digest. It
also returns that job's reviewed limit and `core_clk_aon` clock name. A caller
must record both core and target-owned inputs in its final job receipt; the
seven-file neutral core selection must remain unchanged.

Unknown cores, changed config semantics, changed source order or bytes, and
missing or symlinked sources fail closed. The first-pass raw outputs remain
immutable. Subsequent reruns use separate cache roots and separate receipts.

The first bounded rerun, Grande-Risco-5, used the unchanged 17 source hashes
and a 32,768-bit limit in a fresh ORFS project. It passed the earlier memory
limit and reached ABC mapping, then hit the 180-second wall cap with no
`synth_check.txt`; this is a resource boundary, not a completed synthesis.
The exact command, source receipt hash, generated Make/filelist hashes, log
hash, and resource preflight are under
`/home/gabcro/.cache/processorci-perf/asic-memory-reruns-20261219/17-Grande-Risco-5/result.json`.
