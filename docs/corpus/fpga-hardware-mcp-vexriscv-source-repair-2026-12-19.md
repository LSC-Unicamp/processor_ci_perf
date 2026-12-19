# VexRiscv FPGA hardware MCP source repair probe

This is a second real-core hardware build repair, using VexRiscv's dual
Wishbone `processorci_top` wrapper with the selected Colorlight i9 Controller,
shared `fpga_top`, constraint and pinned Yosys/nextpnr/ecppack tools. The
first [PicoRV32 hardware repair](fpga-hardware-mcp-repair-probe-2026-12-19.md)
changed a target option. This one changes only a Wrapper source association.
No board or Controller serial endpoint was present.

The generated VexRiscv core at `RV-Bench/cores/VexRiscv/VexRiscv.v` was
untracked in its upstream checkout. Its exact 313,709 bytes, SHA-256
`465818cbe2ff15dce9fc73f1508b9513eb5eefdaa8700ed75757ca7001167b8f`,
were copied into a disposable local source repository at revision
`0769909f3ef6c3f73ff11a9c26c88279e22643d5`. The original curated
Wrapper SHA-256 is
`1cce102e1351953278c6c8d1e631e098e4901ba53e58f3f97c7279480956f7f9`.
The local catalog and raw jobs are under
`/home/gabcro/.cache/processorci-perf/fpga-mcp-vexriscv-hardware-20261219/`.
A direct, independent build of the original source completed first and made
a 399,939-byte bitstream with SHA-256
`38e9db38d7c621eb12e4ca17391241d2119e75058cef221fbf92bcc75e8370ef`.

The explicit failing profile replaced one Wrapper association
`.iBusWishbone_CYC` with `.iBusWishbone_CYX`. Its exact Wrapper SHA-256 is
`dfcfa4b3129b9f6c0e2d81ff76661ce3517ad6829c6e7974664859dc36ca0c5f`.
MCP inspection and planning admitted only these byte-pinned source and target
inputs. The failing plan digest was
`68080e03e34984735cc8dd69e14ff1c849a75ab6aee5f618fd4fe0cc09f1f8a3`;
job `01eee1a7811cf59d1358717f91634b16502793690c66d11d91a6eeee67cdd9e0`
failed in Yosys after 0.87 seconds. Its first hashed stderr line says the
`VexRiscv` instance has no port named `iBusWishbone_CYX`. The execution
receipt SHA-256 is
`c665df613eb45ef06e88c2e0ce279576f54ddbacfd95c72b570cdfbe991a1c0f`.
The normalized result correctly records synthesis, place, route and pack as
unavailable, with no loadable artifact. This run exposed a result-reader gap:
an all-failed frontend-attempt receipt legitimately has `selected: null`.
The reader now accepts that state only for a failed execution with nonzero
attempt results from the pinned Yosys tool.

An exact build/receipt/diagnostic review classified the failure as
`bad_wrapper_binding` at synthesis and named `wrapper_owner`. The source-only
proposal's failing digest is
`212c7c25ee5978c5bd52ef95539b74053aa0758097f6b078c5bbe153b7250c1d`.
The original boundary receipt SHA-256 is
`61d1ea993ce3774ec8dee1e494f3c156ffdca79181e598eabe06800642ae7a89`.
The candidate restores the original Wrapper bytes. Its source-axis digest is
`61b8fdcf1ec20e5bac6e2f0500181f1d3d2af29813058d781c8f13fd315fbf5d`,
while both target-axis digests equal
`39a35f5f4c5ef5ab9227aac64a6e3f610efbe34c7871886642f92faf5f62a5ca`.
The review receipt SHA-256 is
`93a714c42afcd3da041455e61f55baa7ea563a38abd44e459442533b28cf6e04`.

MCP replay admitted the separate catalog and unused scratch directory;
the admission receipt SHA-256 is
`3d4fd90fe5a6903fdd9101e1ce0d4f74712719a2a49b3027ea2f8e54e3c3c7be`.
Candidate job `ca4fd7d1d1bde3c6d68f9d2a74ccc0bf0362ce611e26ba2c5c2fe9103e6cf082`
finished in 58.95 seconds with `qualified_build`: synthesis, place, route
and pack complete. The bitstream is 399,939 bytes and has the same SHA-256
as the independent direct build above. The candidate execution and artifact
receipt SHA-256 values are
`8bd85306c6aaf80335d9500ce13c82e2fa37cd360e7022470ab939bd55da67ef`
and `4129cb1d22cd8bfecf4661a40a225fccbc778b77d17c6e90ff13f354fd02d850`.
MCP classified the candidate as `no_failure`. Two source-only adversarial
checks rejected a mismatched Wrapper path and a changed target clock profile;
the directly implicated hardware tests passed 10 cases.

This proves the MCP hardware **build** repair path on an actual second core
and a distinct source binding failure. It does not prove VexRiscv instruction
behavior, the curated Wrapper's correctness for this generated core, a
published Discover source selection, or physical board execution. The
disposable source repository and catalogs are local evidence, not a new
general production target.
