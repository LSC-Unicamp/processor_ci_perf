# ASIC frontend follow-up: Stardusten, Evensgn and NF5

This is a finite review of three of the seven unsupported rows in the audited
30-core ASIC corpus. It uses the same ORFS/ASAP7 image
`sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c`,
tops, source revisions and ordered prepared source bytes. No core RTL, published
config, or frozen roadmap check changed. A frontend read is an input boundary;
a zero-problem structural check alone is insufficient when the mapped top is
empty.

| Core | Exact input pin | Bounded finding | Disposition |
| --- | --- | --- | --- |
| Stardusten_riscv | Config SHA `528fd7f053cf3865b492624e3d0a53163075597d4f0f81698ad93bc29ddeb36d`; revision `b2c2582497f6c46e7d2c4b6fb0e3832385c0569d`; 12-source receipt SHA `6ed671751e73cd802cf84c42f7aa3d067097c509a9f7b28f7e747a71d4a37556`. | Slang rejects `regfile.v` design initialization and mixed read assignments; native Yosys reads the same twelve files. Fresh ORFS synthesis and zero-problem check pass with 105 local top cells plus hierarchy. | Exact native synthesis input is qualified; physical ASIC target remains unqualified. |
| Evensgn_RISC-V-CPU | Config SHA `bbef6cd497ea6807a89f48e1056cb00f43c5959c4181b1597677a7310ba9711f`; revision `bdd2d7c9e6a8954d6eae98a0b73f4c52ce2d2bbb`; 13-source receipt SHA `8a3cb864197b470d467f09acc6f5741a97eb6b9f37ede66d31f0b4aa0c413fc1`. | Slang rejects mixed `next_state` assignments in `src/cpu/cache.v:364`; native Yosys reads the same thirteen files with authored includes. Fresh ORFS synthesis and zero-problem check pass with 50,994 local top cells. | Exact native synthesis input is qualified; physical ASIC target remains unqualified. |
| NF5 | Config SHA `303d5bc160a906c9f76b268e355a8f8a6784204d2b125032b9c9bf79caa7f629`; revision `d38d19de8cd7c27edff05fd9298e482ddae2366f`; 29-source receipt SHA `b55299d0848999f5f16147b1e22090907523f1b0f474ed00c9ca236148221c85`. | `--single-unit --unroll-limit=10000` admits the source-authored 9,216-iteration Dcache reset loop. A fresh ORFS synth exits 0 with zero check problems, but the mapped `Core` has **zero cells**, two wire bits and only clock/reset ports. | Frontend profile selected; ASIC design-preservation and synthesis qualification rejected. |

## Exact checks and receipts

`scripts/asic_corpus_native.py` and `scripts/asic_corpus_nf5.py` check the
config hash, revision, complete ordered source digest and actual bytes. The
NF5 selector additionally checks the Dcache source hash and its 9,216-entry
reset-loop text. All three reject changed source bytes, unreviewed options,
or an ASIC `SIMULATION` define. NF5 retains its authored internal Dcache path;
the FPGA simulation bypass was not selected. The native selector returns
exact files and a `native` frontend choice; the separate ORFS reruns below
qualify only mapped synthesis for those pinned inputs.

The two native deferred reads used the exact image and source roots, with no
RTL edits. Stardusten's log SHA-256 is
`3cc6747c39d21df894d5743622ecf737428065f6ec41e0f4470b058b6f62362a`;
Evensgn's is
`ae8cbe359b44bab4f5c12fcb33b194590de28b7f3d68cac65aeaa90837eeb2c6`. Their raw logs and argv are under
`/home/gabcro/.cache/processorci-perf/asic-source-limit-review/native-deferred/`.

Each native ORFS rerun used a fresh root, checked the original `rtl.f` and
`openroad.mk` hashes, set `SYNTH_HDL_FRONTEND` to the native reader, and passed
the exact ordered `/source` files as `VERILOG_FILES`. Other target and source
settings stayed fixed. Host preflight exceeded 12 GiB available memory and
4 GiB free disk; the containers used `make -j1`, 12 GiB memory and a 180-second
wall cap. Both emitted final synth statistics and zero-problem checks with
nonempty top modules:

| Core | Wall time | Fresh Make SHA-256 | Raw log SHA-256 | Final check SHA-256 | Final stat SHA-256 |
| --- | ---: | --- | --- | --- | --- |
| Stardusten_riscv | 9.927 s | `d8ee96463f3f2516f6b18479aafde08afeb159426e6985ca2cee96af05131319` | `91d3e3034769617c5f239d1e2ee1ca6bcf59ed70b7f2c2a0975faba303c4f586` | `c851bdf17f6887cbeac6eac8cb131d8a8c2052d48a5a2f246b548dad392ad40e` | `8d36575a4cd80106a12c897e2042c75375f13cc8e2ce33fafd8c6af9a880837e` |
| Evensgn_RISC-V-CPU | 37.204 s | `4b3473633a7c9daaabab2d4f43fb23d4c45b143642d23ea3fb72d35958e1852e` | `45c0fea31e36c04076358ac3c291b616be1fd954450c5952579bd3f110487de6` | `65af9cb9d7aee78884f1c7b87077c4c04425070cb5c43d35d9b0ae2d745b957f` | `0268483b495cf350bd69d1f0500bf6f6fb3eb0f5949696bb8f9be7e894232341` |

The raw results, logs and reports are under
`/home/gabcro/.cache/processorci-perf/asic-source-limit-review/native-stardusten-orfs/`
and `/home/gabcro/.cache/processorci-perf/asic-source-limit-review/native-evensgn-orfs/`.

NF5's one read/hierarchy probe used the first-pass filelist SHA-256
`083c3eac117f0cc07f5fdab5f8fa0ad5901676d8db9e36896de977e85d5ceacb`,
`--single-unit --unroll-limit=10000`, and the same ASIC source path. It passed
in 10.901 seconds; raw log SHA-256
`6ea6b9c126644d7ef842a2af90623b2360241f41e056c86732bfd54eac52e9db`.
The subsequent fresh-root ORFS job changed only those frontend flags, kept
`make -j1`, a 12 GiB container and a 180-second cap, and finished in 13.861
seconds. Its Makefile SHA-256 is
`e11a96438e97ab0f095c7aca163c413e73f1a88e9d132122679d1ca9e05aa0aa`,
raw log SHA-256 is
`c7ac53a91246612d08d897d552e9c6501405f4ecedbc640ed2af5b0d57ab6e03`,
and zero-problem `synth_check.txt` SHA-256 is
`9db20a5f296fa13440d9828ecb90ab9a776ac066537f027e3751f2f6cea3949c`.
The decisive `synth_stat.txt` SHA-256 is
`dc225f51410478ff20e6961166563847b9bcecb8715ee79eb990ee0818f99ade`:
its `=== Core ===` section lists two ports and no cell count. The raw result,
filelist, Makefile and reports are in
`/home/gabcro/.cache/processorci-perf/asic-source-limit-review/nf5-raised-unroll-orfs/`.

NF5 needs a source-backed ASIC top/output or preservation policy before a
mapped-design claim. The existence of the FPGA `SIMULATION` branch does not
authorize using that branch for this ASIC job. None of these three exploratory
results establishes clocks, memory macros, timing, placement, power or
processor behavior.
