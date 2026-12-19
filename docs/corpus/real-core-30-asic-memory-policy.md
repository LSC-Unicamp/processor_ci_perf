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
| NOEL-V | 16,384 | 364,353 | 524,288 | Exact checked VHDL conversion candidate |
| ReonV | 4,352 | 4,352 | 8,192 | Exact checked VHDL conversion candidate |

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

**VHDL conversion distinction.** NOEL-V and ReonV first failed the ASIC pass
at VHDL input preparation. A separately pinned GHDL conversion of each exact
108/109-file source list reached ORFS and exposed a memory-limit stop. NOEL-V
has 62 inferred memories, including 512-by-32 cache data arrays; its total is
364,353 bits. ReonV has one 136-by-32 inferred register file, totaling 4,352
bits. The selector requires the original VHDL source order and bytes, plus a
path-normalized SHA-256 of the converted Verilog file; it records the raw hash
separately for each run. Its returned conversion profile digest must also be
compared to the conversion receipt before ORFS launch.
These limits permit only bounded exploratory mapping; neither changes the
neutral VHDL list or proposes a physical memory macro.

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

## Bounded ORFS reruns

Each run used the unchanged selected source bytes, `make -j1`, a separate
cache root, and a source-specific limit. Every launch checked at least 12 GiB
available host memory and 4 GiB free cache disk. A `0 problems` result means
the generated Yosys structural check completed; reaching ABC alone does not.

| Core | Limit | Exit / wall time | Memory stop | Last confirmed boundary |
| --- | ---: | --- | --- | --- |
| Pequeno-Risco-5 | 65,536 | 0 / 38.11 s | Cleared | Synthesis completed; check 0 problems |
| VexRiscv | 131,072 | 0 / 97.86 s | Cleared | Synthesis completed; check 0 problems |
| Grande-Risco-5 | 32,768 | 124 / 180.32 s | Cleared | ABC mapping; no final check |
| SparrowRV | 524,288 | 124 / 180.54 s | Cleared | ABC mapping; no final check |
| CVA6 | 16,384 | 124 / 180.42 s | Cleared | ABC mapping; no final check |
| ReonV | 8,192 | 0 / 16.97 s | Cleared | Synthesis completed; check 0 problems |
| NOEL-V | 524,288 | 124 / 180.74 s | Cleared | ABC mapping; no final check |
| e603_hbird, current ORFS image | 1,048,576 | 124 / 900.58 s | Cleared | Second ABC extraction; no final check |
| e603_hbird, same current image and inputs | 1,048,576 | 0 / 1,565.09 s | Cleared | Synthesis completed; check 0 problems |

The ReonV and NOEL-V reruns reused their exact converted Verilog bytes and
original checked VHDL source lists. Their selector returns both the raw
converted-file hash for the local run and a path-normalized hash for portable
comparison with conversion receipts. A physical macro decision, timing result,
or production ASIC claim does not follow from these limits or from completed
exploratory synthesis.

For those two VHDL jobs, `CLK_PORT=clk` in the Docker command was the corpus
runner's execution fallback. Neither selected profile has a source-backed
ASIC clock port yet, so its qualifying `clock_port` remains null. Their
completed synthesis results do not establish clock or timing qualification.

The unchanged TinyRV ASIC job was replayed in a fresh root with only its
in-container wall cap raised from 120 to 300 seconds. It remained in ABC and
exited 124 at 300.34 seconds with no `synth_check.txt`. That is a persistent
mapper-time boundary under this budget; no source correction or memory policy
was applied. Its receipt is
`/home/gabcro/.cache/processorci-perf/asic-memory-reruns-20261219/08-tinyriscv-longer-cap/result.json`.

The following SHA-256 values pin the run logs and any completed structural
checks in those separate cache roots. `None` means that no final check file
was emitted.

| Run directory | `run.log` SHA-256 | `synth_check.txt` SHA-256 |
| --- | --- | --- |
| `09-Pequeno-Risco-5` | `e18e5566fb3c3d7ff5a0d6e009a1ee18889a73f8fb95e0ffba3a86239b8694df` | `f292004d6fb90937a653569a3f7e99025b106dd97a2e909feed7f84a30cc98c0` |
| `24-VexRiscv` | `c709306bef708ea3536f5cafb85abe2d66f32c7c998501348e96fe3abce02cf5` | `cac4aeb2db71c465b4386ee27b4bc17fc32f2aaaf503c0ef7ff48b399a6eccde` |
| `17-Grande-Risco-5` | `87b3e03fc324efce2d645ef8261ec7df23fd759495dc325fe2a4d0654cfd2a40` | None |
| `10-SparrowRV` | `8052863b50b29c437e460db7808149652a85e364f4a8f3fcffca618d197b7161` | None |
| `30-cva6` | `3979944f1407ef4046a7d5bbcdb261c7ede7092b3922902c5b7c3b43e987e6bc` | None |
| `23-ReonV` | `e57f47cde4cf959384d1f5eb536cf0a2255c9027ac99ce32bba4e8500995bc89` | `11efba93041deb641e6e8020ffe7b91f6ebaba48925038ee98a242ed7b7f7e05` |
| `22-NOEL-V` | `770e48fd00af34136d99d2d8049cfff0819b7b46419b026eb280eb003305d612` | None |
| `08-tinyriscv-longer-cap` | `43dd94128cbd803a186f1242d4860c5b1279ffcaeaddde047e9b2c9686c7b42a` | None |
| `05-e603_hbird` | `6a8e2f044be36f99fd2b075eadf22d51a3350be32aec71809781296425607740` | None |
| `05-e603_hbird-longer-cap` | `ac244b79734eb42dff0625959a63f757d72b114387356e831465a97bc4599088` | `2bab9a0bfe2bbe26d28043343d397d1944d985af3834825270c7b5e68a883525` |

The current e603 job rechecked seven neutral source files and inserted the
separately pinned target-owned `std_lvt.v` file at index five. It used the
current corpus ORFS image, `core_clk_aon`, and the reviewed 1,048,576-bit
limit. It hit its 900-second cap in the second ABC extraction. One final
fresh-root replay with only the cap raised to 1,800 seconds completed at
1,565.09 seconds under the same 12 GiB/24 GiB container limits. The checked
`rtl.f` and `openroad.mk` SHA-256 values were
`6345ba628ab05f190a9f998f6620b806c8edd2ababe57de9d28521397fc79da8`
and `6102914b8f2cea39a2ea95ec0f8bd93dc4450d01454188885ef15b41495fa026`
in both runs. The final `synth_stat.txt` SHA-256 is
`2052adeba3ae70b7d712423a548267cb30ea2839b769cb45880fc98fb40e01e8`;
the final receipt SHA-256 is
`14047741ad6d58093216619e8aa4b9abd46a8ec3e2e1bc36f0cd25f982a44de9`.
The raw result is at
`/home/gabcro/.cache/processorci-perf/asic-memory-reruns-20261219/05-e603_hbird-longer-cap/result.json`.
This establishes completed mapped synthesis for the exact current-image
target job, while physical memory choice, area suitability and timing remain
outside this check. No further retry was made.
