# Seven unsupported ASIC cases: reviewed follow-up

This review starts from the seven unsupported rows in the [30-core follow-up](real-core-30-asic-followup.md). The audited tops and upstream revisions remain fixed. Two runs use later approved Discover patch recipes and therefore have separate, explicitly selected preparation; the archived first-pass receipts are unchanged. The [published-input review](real-core-30-asic-stage-input-review.md), [native/NF5 review](real-core-30-asic-source-limit-review.md), and [RV12/Anfield review](real-core-30-asic-alternate-frontend-review.md) pin the source, tool, generated input, and raw result hashes.

| Core | Workflow correction | Fresh integrated runner outcome |
| --- | --- | --- |
| RISCuinho | Explicit published eight-file preparation, reviewed patch and image at the ORFS read path, 18,432-bit memory bound | `synthesis_completed`; zero-problem check, 129,130 mapped hierarchy cells by the current stats reader. The run preceded the new `mapped_cells` result field. |
| riscv_fpga | Explicit published patch and ROM; exact native-Yosys reader, `raw_clk` and 65,536-bit memory bound | `synthesis_completed`; zero-problem check, 373,994 mapped hierarchy cells. No unapproved `mandelbrot.v` edit. |
| Stardusten_riscv | Native Yosys reads the original 12 pinned files where Slang rejects an assignment construct | `synthesis_completed`; zero-problem check, 14,763 mapped hierarchy cells. |
| RV12 | Pinned Synlig RTLIL checkpoint imported by one isolated ORFS canonicalization script overlay | `synthesis_completed`; zero-problem check, 27,649 mapped cells. |
| Evensgn_RISC-V-CPU | Native Yosys reads the original 13 pinned files | `synthesis_completed`; zero-problem check, 94,915 mapped hierarchy cells. |
| NF5 | `--unroll-limit=10000` covers the source's 9,216-entry reset loop without the FPGA `SIMULATION` bypass | `empty_mapped_top`; the final check says zero problems, but the selected two-input, no-output `Core` has zero cells. |
| Anfield | Exact checked `vsrc/defines.v` first, then 43 authored files, authored `SIMULATION` and `PIPELINED_WISHBONE` defines | `synthesis_completed`; zero-problem check, 121,568 mapped hierarchy cells. |

The integrated runner rejects an empty mapped top even when Yosys reports zero structural problems. It also preserves the ordered native source list in `VERILOG_FILES`; the first integrated Stardusten attempt exposed an empty Make variable and is retained separately from its passing fresh-root retry. Source hashes, output hashes, clock and memory settings, exact commands, and run roots are in each raw `result.json` under `/home/gabcro/.cache/processorci-perf/`. Focused corpus and repair checks passed 32 tests and nine subtests after integration; no new core edit or frozen roadmap change was made.

The later [NF5 external-memory follow-up](real-core-30-asic-nf5-external-memory.md) establishes a source-backed, nonempty generic synthesis profile while preserving this default-mode empty-top receipt. ASAP7 cell mapping remains timed out. The six completed cases remain exploratory synthesis diagnostics: they do not qualify physical memory, placement, timing, power, behavior, or general frontend equivalence. In particular, RV12 and Anfield still use an unqualified `CLK_PORT=clk` launch fallback. The production ASIC MCP service catalog is unchanged.
