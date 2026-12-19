# ASIC frontend follow-up for the 30-core corpus

This is the earlier input-profile checkpoint. The later [seven-case review](real-core-30-asic-seven-case-review.md) records six completed alternate profiles and NF5's empty mapped top.

This follow-up uses the exact selected inputs from the [first ASIC pass](real-core-30-asic-first-pass.md). `scripts/asic_corpus_frontend.py` supplies a read-only, fail-closed frontend selector. It checks the audited config hash and revision, the parsed top and name, and a digest of every prepared source path, order, and SHA-256. Selected switches come from an exact authored option or a reviewed, source-backed finite profile. A selected switch permits a new run; it does not certify a core, timing, or a physical ASIC job.

The tool image is `sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c`. Direct probes used this image's `read_slang`, then `hierarchy -check`; selected cases were replayed through the same ORFS/ASAP7 `check-yosys check-openroad synth` target with one process, a 12 GiB container limit and isolated roots. No core RTL was edited.

| Core | Input-profile conclusion | Remaining boundary |
| --- | --- | --- |
| RS5 | Authored `synth_slang_args=["--single-unit"]` was dropped by the exploratory ASIC runner. Select it. | Fresh ORFS synthesis passed, final check reports zero problems. This is synthesis only. |
| e203_hbirdv2 | Authored `synth_slang_args=["--ignore-timing"]` was likewise dropped. Select it. | Fresh ORFS synthesis passed with zero final check problems. A direct pre-optimization `check -assert` reported 96 drivers; final synthesis resolved them. |
| RISCuinho | No generic frontend switch. | Selected prepared source has nonblocking design initialization and missing `memory/prog_32.hex`. A later, differently pinned patch and staged image cannot be silently applied to this release receipt. |
| riscv_fpga | No generic frontend switch. | Selected source has mixed blocking/nonblocking assignment in `mandelbrot.v` and missing `rom.txt`; later patch/image evidence has different bytes. |
| Stardusten_riscv | No generic frontend switch. | `regfile.v` contains unsupported design initialization and mixed assignments. |
| PipyV | Its pinned Verilog-2005 config supports `--std 1364-2005 --single-unit` as an input-only profile. | Yosys Slang lowering then rejects mixed blocking/nonblocking assignments in `regfiles.v:36`; synthesis remains unqualified. |
| RV12 | `--single-unit` was tried. | Yosys Slang still reports an internal frontend error; the independent Synlig FPGA result does not qualify this ORFS route. |
| RV32IC-CPU | Quoted filelist paths and the authored 2005 dialect support `--std 1364-2005 --single-unit` as an input-only profile. | The structural check was capped after more than 55 seconds, and the source uses a Windows absolute `readmemh` path. Neither a clean synth nor portable image input was shown. |
| Evensgn_RISC-V-CPU | `--single-unit` was tried for textual-include provenance. | `cache.v:364` has mixed blocking/nonblocking assignments. |
| NF5 | `--single-unit` resolves the header macros. | The 9,216-entry Dcache reset loop exceeds Slang's 4,000 iteration limit. Raising the limit or using the FPGA `SIMULATION` bypass changes the memory/profile decision and is not automatic. |
| Anfield | Prepended pinned `vsrc/defines.v` and tried `--single-unit`. | Slang then hit a procedural internal assertion. The header is absent from the authored selected source list, so neither profile nor header addition is admitted. |
| Aquila | Its authored Verilog-2005 dialect and `synth_memory_images` mapping support `--std 1364-2005 --single-unit` with a pinned `uartboot.mem` staged in `/work`, as an input-only profile. | The missing-image error clears; `distri_ram.v` initialization is still unsupported. Synthesis remains unqualified. |
| Cores-VeeR-EL2 | Its two pinned top interface ports support `--single-unit --allow-toplevel-iface-ports`. Select these exact frontend flags for this prepared source only. | ORFS canonicalization passed; the sole bounded run timed out in ABC mapping without a final synthesis check. ASIC completion remains unqualified. |

## Fresh selected runs

The immutable local receipts and raw artifacts are under `/home/gabcro/.cache/processorci-perf/asic-frontend-rerun-20261219`. Each result JSON records full argv, source hashes and source root. The RS5 and e203 runs used the original ordered filelist, source mount, template, and target, changing only the selected frontend switch.

| Core | Elapsed | Log SHA-256 | Final `synth_stat.txt` SHA-256 | Final `synth_check.txt` SHA-256 |
| --- | ---: | --- | --- | --- |
| RS5 | 12.361 s | `210e2c77f0ce25dd3f3aa8f3f23fe65f8c358f3af8ae851921eea3c79f7174fb` | `61d1d59469bb020c5636e2fe774dda0b4ec4a756170823f0e7842a41e0c63190` | `adc9f9aeb90a3b4d3a55767cebe32a5d707d4e3e3b47336fb73cc4d26df32d62` |
| e203_hbirdv2 | 18.730 s | `8dfbf62989aca4c777cd83d439249fc171fddc34728279510e851c4d80450edc` | `7c612e49fede7345928e7ed3613605db50078b73cac7dcf69cd838d3bfdc612a` | `81c67635161d3704efb40e2c914d25c032dbad954548f54a11e018312f74a3a5` |

At this checkpoint the selector returned `profile_status="unsupported"` on unreviewed keys, missing or changed pins, unexpected authored switches, and the seven then-unresolved pinned cores. It never rewrote RTL; the runner staged only Aquila's exact declared image after a byte check. Input selection remains distinct from completed ASIC synthesis and does not expand the production ASIC service catalog.
