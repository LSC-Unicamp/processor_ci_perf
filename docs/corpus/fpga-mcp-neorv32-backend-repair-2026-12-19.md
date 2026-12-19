# NEORV32 FPGA metrics MCP backend repair

The second real-core MCP repair probe used Discover's published 20-file
NEORV32 VHDL-08 source set, top `neorv32_cpu`, the pinned GHDL/Yosys/nextpnr
tools, and the ECP5 45F out-of-context 25 MHz target. The source checkout,
order, library map and constraint were unchanged across the two MCP jobs.
Disposable catalogs and raw job state are under
`/home/gabcro/.cache/processorci-perf/fpga-mcp-neorv32-20261219/`.

The first fresh job, `667222e98118d1db14c7e5967ec5cb4bbf7b31c77a6d2a6f95bf3e8f0bd2dbb8`,
converted and synthesized successfully. Nextpnr then threw
`std::invalid_argument` / `stoi` while writing its optional post-route JSON.
The outer Perf process returned zero with a synthesis fallback, but the typed
result was correctly `partial_synthesis`, with 1,455 mapped LUTs, 716
flip-flops and no qualified timing. MCP classified the hashed stderr as
`backend_crash` at attempted route. For the exact `stoi` diagnostic it now
returns a candidate-only, target-owned repair proposal. The failing plan
digest is `89e6c32ec928bfd4a1e2714bffb3789b07c9c2c7ebeb8bbdd4053d861c6ecf44`;
the execution and diagnostic receipt SHA-256 values are
`0646f8c2ea730a10e0ef3ebaf87f8d4ff4157db576685e162fef858977014a03`
and `401986bd55fd5528b93fd2dc57ff6ebba710e4f75526ac6027d3005ebb303342`.

A separate, bounded direct check first confirmed that `--omit-pnr-json`
retains the placement report and exits successfully. Its exact argv and
artifact hashes are in `omit-json-check/receipt.json` (SHA-256
`bfbd0693eba763f9d3dc641621e9bc89af409a1a5f3f62a03a9e31d0d296f522`).
The reviewed MCP candidate then changed only the target profile's
`execution_defaults.omit_pnr_json` to true. The candidate profile otherwise
matches the original profile byte-for-byte by parsed field value. The
source snapshot, config hash, source revision, selected files and VHDL library
map are equal. The neutral effective-job digest also changes because it
contains target execution defaults; replay admission now compares the exact
source-bearing fields before accepting that derived digest change. The
review receipt SHA-256 is
`b8b047296686af2c127e8261e4b77d40748b6683d75305ea6d7a291531e8a901`.

MCP admitted the reviewed target change into a separate scratch job. The
replay admission receipt SHA-256 is
`bf9d806c1d0faf2a4c2c92ffb8b73a60bd1bf998783285a125aee079cfb0647a`.
The replay job, `94c0413e47e5a23682219595b783d5d77e59807b5fa36b14583896de7a26761a`,
completed route and returned `measured_ooc`: 1,875 LUTs, 716 flip-flops, 41
distributed RAM write cells, no block RAM, and 108.47 MHz for source-bound
`clk_i` against the 25 MHz request. Its placement report is 65,994 bytes,
SHA-256 `33070cb64ebd3e1a1e1bceab1abe10c363fe3f2100e03001ab193e1c35e4b33a`;
its execution receipt SHA-256 is
`65a95acb4890ad056934b37d3bdfc52b16766dfda9d76d3542fd303e6f6f7185`.
No post-route JSON was written, as requested. This is core-only metrics
evidence and does not qualify board pins, a bitstream or physical hardware.

The two new catalog hashes are
`5bcb8370c4d32b33eeefed68c65ab77b7cd4f0a39c4ed37819be36de94b46514`
for the original and `f7ab72f15f5c8575cf12ae3d13d511efb86ff6232e277ffb1ced764f13999658`
for the candidate. The original failed job remains immutable. The focused
FPGA metrics boundary and VHDL runner checks passed 15 tests, with syntax
and diff checks clean. No frozen roadmap or core RTL changed.
