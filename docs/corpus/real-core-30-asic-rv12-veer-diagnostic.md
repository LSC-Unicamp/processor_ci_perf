# RV12 and VeeR ASIC frontend diagnostic

This source-only follow-up keeps the audited rank-14 RV12 and rank-29 VeeR-EL2 config bytes, prepared source hashes and order, and original tops. It does not change the ASIC selector or run ORFS synthesis.

## RV12

The config SHA-256 is `0d49ab5fb64ad6fb4c3c86d3e75f7aad06498ccde24ce0cd7589304f3d65494f`, source revision `526bd14da6f6eb0bf04460d5d50519f61bcbc84a`, and the 33-entry prepared source receipt digest is `3f4ec43434d54437f1f8bf0d1dd1f4abce398d778d81ad6085d64faab4294a36`. Every source hash was checked before the probes.

| Frontend | Exact read and hierarchy result |
| --- | --- |
| Pinned ORFS Slang image, with and without `--single-unit` | Internal frontend error at `slang_frontend.cc:3562` after a 32-bit shift warning in `riscv_state_20240411.sv`. The direct single-unit log SHA-256 is `52471d8cfc424d7cdc5d38077755e735be9ae25189c1041f5a4d14deac0a1ee6`. |
| Native Yosys `/opt/oss-cad-suite/bin/yosys`, SHA-256 `7c3e3396b38c129dd7485be5a0a0f0da8e495a94c8fd486059e3bea043a588d6` | `read_verilog -sv -defer` stops at `riscv_state_20240411_pkg.sv:444` on a cast syntax error. Log SHA-256 `d572c01218c9bc07bef06dc41a492bc85db599eb2a1ff089251ea479dbf3e97c`. |
| Existing Synlig `2d838ed`, SHA-256 `88f7805ccdadeee0f0bc770af0cf3eee29ec7671ca0f38e2cae4cad5dee32b3c` | One `read_systemverilog -defer` over the same ordered files and includes, then `read_systemverilog -link -top riscv_core; hierarchy -check -top riscv_core` passes in 4.54 seconds. Log SHA-256 `fb3567a70b022db60d04d84b84b52eadc4c34939001c70dfb981e1f6ce7ac79c`. A separate direct pre-optimization `check -assert` reports 70 driver and undriven-wire problems; its log SHA-256 is `d97b8d67463e11292acdde3970420dbd7560302e49655e6e195a561894567fde`. |

Synlig is a source-backed **read/link alternative**, already demonstrated in the pinned FPGA corpus, so the RV12 frontend failure is potentially workflow-fixable without RTL edits. ORFS currently invokes its Yosys executable and Slang synthesis script; this follow-up has not shown a compatible Synlig ASIC synthesis command or a clean final post-synthesis check. The 70 direct structural findings cannot by themselves reject the profile, because a separate e203 case resolved pre-optimization warnings in the final ORFS synth. RV12 remains unselected for ASIC until the alternate executable/script integration and final result are checked.

## VeeR-EL2

The config SHA-256 is `b3ae6dd5c1ff57efa31d02a8407e03823dff38c478ce1095ecd0e340fafe2018`, source revision `aefefae20b77fa61ba306bff36a72f42ae4cc028`, and the 55-entry prepared source receipt digest is `738cd28aef46b34bfc480d42d6328aadc0222ed3bd8b01135fc7921ae790f74a`. The selected `config/common_defines.vh` hash is `cedcd7fd23f21803bc27a3f6d3c19cc2f447990a5b715f35626cc7e919af40a9`. The top file `design/el2_veer_wrapper.sv`, hash `61ff0e5656757d7dc0e84e245c5f385f6ecc0273139b11d2114820f0e4f4a2c4`, declares both `el2_mem_if.veer_icache_src el2_icache_export` and `el2_mem_if.veer_sram_src el2_mem_export`; its interface source `design/lib/el2_mem_if.sv` has hash `7badcf1dedd812a056d87160727350bd4fafc6e03952db84ee7e65fb4d3867c9`.

The pinned ORFS-image Slang direct read with `--single-unit --allow-toplevel-iface-ports`, the exact 55-file list, the three selected include directories, and `--top el2_veer_wrapper` succeeded with zero read warnings; `hierarchy -check` passed. A direct pre-optimization `check -assert` reported 14 conflicting or undriven nets, including IFU AXI responses and grouped clocks (log SHA-256 `a4ba5582dc7f6e1421b222527e73c1414b1fa4fe930e2a8caaf7a7a88e1d29ac`). The existing pinned FPGA VeeR profile uses the same top-interface switch and achieved a zero-problem post-synthesis check with classic ABC, while its selected ECP5 target did not fit. This proves that the interface switch is source-backed, and shows a finite ASIC launcher candidate; it does not prove ASIC synthesis or eliminate the 14 direct warnings. A single bounded ORFS ASIC run with the exact interface profile is the next qualification step. VeeR remains unselected for ASIC now.
