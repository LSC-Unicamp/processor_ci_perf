# Phase 2C memory-macro foundation checkpoint

Status: **Open**. This checkpoint provides source-bound inventory and a fail-closed,
scratch-only macro handoff. It does not certify an ASIC macro run.

## Bounded run disposition, 2026-12-18

The first pinned original-source inventory failed before a JSON netlist was
written. Slang rejected the published `src/mandelbrot.v:66` blocking
`state = STATE_LAST` assignment after nonblocking assignments to the same
clocked state variable. The original attempt's immutable `inventory.log`
SHA-256 is `eb10315845dd33917db7ceb960b3e4938ca7e3a490bcf3f71504ad8b135eaeab`
and `inventory.time` is
`8635322fb412ea5200b8d6c510ff6249d98446eb998b41c7baf00e7379464d2e`.
No macro synthesis started.

An independently reviewed disposable candidate changed that one assignment
to `state <= STATE_LAST`. The source before/after hashes are
`2d760760907224c8b741d4979e3a2ecd654dd0d1b8cd289396a4450d9c412903`
and `f0940ce5fb7cff830fd71c4703fcc84003ac920a544e442e11090f7c978059c0`;
the one-hunk patch SHA-256 is
`c968df2203267388a67f11f3b4fecb9a0e9fbcf6ca622af47fcf6559ef7556b5`.
The candidate and both source lists live under
`/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/` and leave the
published config and original replay untouched. Changing a clocked blocking
assignment to nonblocking is a plausible state update correction, but this
checkpoint does not assert behavioral equivalence.

The candidate Yosys inventory completed, then the fail-closed shape check
stopped before macro synthesis. Its netlist SHA-256 is
`dd9ee71d2335be4527f3121c9ee8dc8749986427625fbda2beb2aecc978c5ded`,
the normalized result is
`9e0fd63bb366ec84c62e5a82971f79226fde4b3da03e11abef4cf881e863c589`,
the log is `23249ba43c5c427eb93b0a976e0ff6b9a53ba1b85c3ae446a05fa531d4ed17bf`,
and GNU Time is
`616c729390952ec824193adef12ad29006f108a1395d6ea860f74317f30f3107`.
It found **12 arrays total**: eight 1,024 × 8 RAM lanes, each with
`RD_CLK_ENABLE=0` (one read, one write port), and four additional organizations:
a 1,024 × 30 initialized
ROM, a 128 × 16 peripheral ROM, 32 × 32 processor registers with three read
ports, and 4 × 8 EEPROM holding storage with four read ports. There were no
unresolved hierarchy cells. The Yosys memory cell's asynchronous read
classification differs from the source-level registered `data_out`; the
chosen synchronous FakeRAM binding is therefore unsupported without a
separate source-to-netlist timing/latency proof. The ROM width was reduced
from the 32-bit source declaration, so the prior catalog was also inexact.
No synthesis result or area metric is claimed.

The candidate's nine-source wrapper filelist SHA-256 is
`6ce2d34ba4cd1241d35722f925b8f0e5795da810c4facf866b2ed80083c0acc0`,
its original-source probe filelist is
`90901b1c3d673af32558ab63cf3986a786bf507799e19752d0dd082d25015964`,
its gated run script is
`84e6861908b3247a0ac0991f8311bbffd3b01e89c2fc3ae89b4884215d57daa3`,
and preflight receipt is
`17710cc8949090d3d6994d1263c87cf09d9ec7ac7509ef452bb215e863cc2955`.
These are retained for review, not authorization to bypass the failed
interface check.

The subsequent source-only area review checked both elaborated `ram` module
instances. Each has four asynchronous-read `$mem_v2` lanes and one 32-bit
`$dff` on the `data_out` port. A 32-bit mux feeds the DFF's D input from the
four lane read-data buses or the prior Q value, with `write_enable` as select;
the DFF clock is the module `clk`. This is the separate registered-output and
write-hold boundary seen in the source. It permits a **candidate area-only**
macro substitution under the reviewed scope, while leaving the FakeRAM's
latency, unknown behavior, and functional equivalence unqualified. The new
`qualify_riscv_fpga_area_inventory` guard requires the exact eight RAM paths,
the four other arrays and both FF/mux structures; a changed lane, control,
count or hierarchy rejects.

A new synth-only command is prepared and has not been launched. Its
`run-reviewed-area-synth.sh` SHA-256 is
`2a6a5e61b467bc4000606780fd79b54daf9ac0f1b31db5dc2f7bbe90da343f35`;
`synth-preflight.json` is
`511bf01453fe59004a93e64b94d85013c5b42582853f5ec84ede7be7c19eca87`,
and the pure saved-inventory qualification is
`035bf2cdcd507c8e4eab0e2e3e9d8363cf11c0898a7a21b2b503890f623ecfa8`.
The command rechecks all source, view, clock, script and inventory pins plus
the resource gates, then invokes one ORFS synthesis without repeating the
inventory probe. It remains pending independent command review.

## Selected published job and organization

Discover's published `perf/v1/riscv_fpga.json` has SHA-256
`02e71d4b2c460b7208ae87ef3f0eba963819ef39648b41881a91225ba04df98d`.
Its ASIC top is `riscv`, using the reviewed source preparation against upstream
`def2d90ed133fc0c052478dcbe6663295cdf8c21`. The previously inspected
RV-Bench work tree was stale: its `src/ciscv.v` differed and it lacked
`rom.txt`, so it was rejected as a job input. A disposable checkout at
`/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/source` now has the exact upstream HEAD and the reviewed
patch with SHA-256
`f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee`.
The patch's before and after hashes match the published preparation record,
including `rom.txt` at
`5fbc9a32dfde6899b697ccc69d223cd9f8637562f795f034d0d6028bf6c9fd86`.
Relevant replayed source pins are:

| Source | SHA-256 | Source-bound observation |
| --- | --- | --- |
| `src/ciscv.v` | `4c442de07555eb9db5412153d7ec358da1604fa2664494b336390a7f98731656` | Top instantiates `memory_bus`. |
| `src/memory_bus.v` | `64677319ec7715426a5da3835aec9d207102042a420855ef8559fc3455c24172` | Instantiates two `ram` modules and one `rom`. |
| `src/ram.v` | `1ba64bccc2c147b3c25f13fee5b0f859f5e1d67fc4cdd74869d9537c49c0af30` | Each `ram` has four 1,024 × 8 arrays, clocked reads, and active-low byte-lane write mask. Candidate: eight arrays total. |
| `src/rom.v` | `b20508831f5f76fcaf350a508fc8ce944141e8c7a09a1e27a781ffdf30aff8ac` | One 1,024 × 32 initialized asynchronous ROM. Unsupported by the selected synchronous RAM macro. |

The eight-RAM count was a source hypothesis; the bounded Yosys inventory
above confirms the count and rejects the assumed port shape. The ROM must
remain in the selected source list. The inventory API traverses the saved top hierarchy, counts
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
before any output is written. A source-pinned eight-lane wrapper is now
proposed by `riscv_fpga_8lane_wrapper`; it keeps output stable across write
edges with a small register/mux and maps each active-low byte mask bit to one
macro write enable. Its output at
`/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/handoff/memory_wrapper.v` has SHA-256
`8a2f6e23edb71574191734cd850ada535ab4f0cd708c491d0e97d1b684bbd83a`.
The exact nine-source filelist SHA-256 is
`2c811f38e0b7d95f7d7d9495c0fda65f8b36c4e79f2abd45a1a2a18f94d3b982`;
it replaces only `src/ram.v` and retains the original `riscv` top and ROM.
The `rom.txt` image was copied to scratch for `$readmemh`. These outputs are
proposals pending elaboration, not an accepted binding.
The separate original-source probe filelist is
`rtl-original.f`, SHA-256
`b492473887db39262173459bbe80aab72076593907834661525ba23c1aa4211c`.

## Functional limits and next bounded run

FakeRAM's behavioral model reads on every enabled rising edge, including
write cycles, and drives unknown output when chip enable is low. The current
`ram.v` retains `data_out` during writes, suppresses individual 8-bit bank
writes with active-low `write_mask`, and reads only during nonwrite cycles.
The proposed wrapper masks the macro's read-on-write output using its held
register, but its unknown-control and timing behavior is not independently
proved equivalent. Replacing all four lanes by one full-word macro would lose
partial-write semantics and is suitable only for an explicitly labeled area
estimate. The asynchronous initialized ROM has no matching generated view.
The generated macro Liberty declares `time_unit : "1ns"`, whereas the
selected ASAP7 standard-cell Liberty files declare `"1ps"`. The planned
area synthesis must record whether ORFS accepts these mixed units, but no
macro timing number is qualified until a source-backed unit conversion and
STA interpretation are separately established.

The original bounded plan was to (1) capture
the exact selected Yosys `memory -nomap` JSON and verify the inventory, then
(2) run one macro-enabled ORFS synthesis job and compare macro types/counts,
remaining `$mem`, black boxes, top and output pins. The scratch `openroad.mk`
was rendered from the pinned Perf template with SHA-256
`5509d73a53883dfff620faee4eab2b25c34a9e096193f58b8bc711f40e70a98a`.
The bounded ASIC command is `make --file=/rv-bench/toolchain/openroad-flow-scripts/flow/Makefile DESIGN_CONFIG=openroad.mk synth`
from `/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/handoff` in image
`rv-bench:cf84007` (image ID `sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c`).
The container must mount the replayed source read-only, scratch read-write,
and the Perf worktree read-only at their existing absolute paths; pass
`ADDITIONAL_LEFS` and `ADDITIONAL_LIBS` as the copied scratch view paths.
The preflight must reverify all pinned hashes, `MemAvailable >= 12 GiB` and
`/home` scratch filesystem free >= 4 GiB. The selected filesystem had
94 GiB free, but available memory fell to 1.6 GiB during preparation, so no run was launched. The job's exact argv, source and
generated-view hashes, logs, and resource use must be recorded.
The disposable gated script `run-bounded-p2c.sh` has SHA-256
`b0655348c4329a3414b6c2b49fe955b1b559d31315443a69dff4cff4bfcf4ac5`.
The enhanced `job-preflight.json` receipt has SHA-256
`2e608fbbfcf33778e17e1f0947809213b3afcdd8ffea44e7b768608c4e37f342`
and records that script digest, the selected clock port and SDC hash
`c25840482bfc930ffd4dba7be3b3b0a531e892679471a705b296f843fb84f634`.
It supports a pin-only preflight that launches no HDL tool; the actual job
refuses to run without coordinator slot release, repeats the hash and
resource preflight, invokes the pinned image's Yosys with
`read_slang --keep-hierarchy --compat=vcs --ignore-assertions -D SYNTHESIS --top riscv -I/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/source/src --single-unit -DYOSYS -F /home/gabcro/.cache/processorci-perf/macro-riscv-neutral/handoff/rtl-original.f; hierarchy -top riscv; proc; memory -nomap; write_json /home/gabcro/.cache/processorci-perf/macro-riscv-neutral/handoff/inventory.json`,
and requires exactly eight 1,024 × 8 synchronous 1RW arrays plus one
1,024 × 32 unsupported ROM before the one ORFS synthesis. Any other count,
port shape, missing hierarchy, or changed pin stops before the macro run.
The source top has `raw_clk`, so the ORFS command passes `CLK_PORT=raw_clk`
to the pinned SDC. This binds a clock name for the synthesis environment;
the planned job does not claim timing qualification.
A source-only negative control sourced the pinned SDC with `CLK_PORT` unset
in Tcl and got `can't read "::env(CLK_PORT)": no such variable` before any
`get_ports` call. This confirms that omitting the binding is a configuration
failure; it does not replace a tool run.
Any future approved attempt would require independent review to match the saved inventory and synthesis log hashes,
the final top and ordered source list, eight instantiated macro cells,
remaining memory cells and black boxes, and the fact that ROM stays unbound.
Nonzero area or macro count alone is insufficient. The job cannot establish
physical route, timing, or functional equivalence.

The existing Phase 1 selected ASIC service can represent fixed stage/target
choices, but the Phase 2A inspector currently rejects source snapshots with
more than one RTL file in `_planned_inputs_match`. Its selected manifest is
PicoRV32-specific, so this nine-file macro job is not yet a catalogued
CLI/MCP ASIC service route. A separate bounded extension would need to
compare every ordered source/mount, pin the shadow wrapper and generated
LEF/Liberty as job inputs, and keep the fixed catalog policy. This checkpoint
does not claim service parity or close Phase 2D.
The current `diagnose_macro_netlist` helper can inspect the saved post-synthesis
structure; it does not establish timing, placement or functional equivalence.

Focused pure tests: `python -m pytest -q tests/test_phase2_asic_memory.py`
passed 4/4. No HDL, generator, or simulator test was added to that suite.

## Later source-bound area-only disposition

The earlier synchronous-port inventory expectation above was superseded by the
saved candidate inventory. A single disposable Mandelbrot assignment change
(`=` to `<=` at line 66; original SHA-256 `2d760760907224c8b741d4979e3a2ecd654dd0d1b8cd289396a4450d9c412903`,
candidate `f0940ce5fb7cff830fd71c4703fcc84003ac920a544e442e11090f7c978059c0`)
made the pinned Yosys inventory parsable. The checkout and published source
remain unchanged. Inventory JSON SHA-256
`dd9ee71d2335be4527f3121c9ee8dc8749986427625fbda2beb2aecc978c5ded`
contains exactly 12 arrays: eight 1,024 × 8 RAM lanes with asynchronous Yosys
read ports, plus a 1,024 × 30 ROM, 128 × 16 peripheral lookup, 32 × 32
registers, and 4 × 8 EEPROM holding. Two source-bound 32-bit output DFF and
write-hold mux boundaries provide the RAM's externally clocked output. The
eight FakeRAM substitutions are admitted for area estimation only.

The first area-only ORFS synthesis reached `synth_odb` and failed with
`ORD-2013`: the FakeRAM Liberty was read, but its LEF master was absent.
Its saved synthesis log SHA-256 is
`c3125a1bd75eee448cfedbef1b8db79229200e1055da845faffb5c1dae4b7646`.
The failed run nevertheless produced `mem.json` SHA-256
`e9d500c30b7b5e00a39bd6d8a2b109ee98820b246277a24a0147e127dfab8633`.
The targeted pre-mapping diagnostic found exactly eight `fakeram7_1024x8`
instances at the reviewed RAM lane paths and four separately classified
unbound arrays; it found no unexpected black boxes. This is not a successful
physical synthesis, timing result, or functional equivalence result.

The retry preparation is isolated at
`/home/gabcro/.cache/processorci-perf/macro-riscv-neutral/handoff-clocked-area-lef`.
Its `openroad.mk` SHA-256 is
`e8ab3ae33c966587818b18c96dfc0b8f2623e7dd158b61066f44c68bbfe818a0`;
it exports the exact copied `ADDITIONAL_LEFS` and `ADDITIONAL_LIBS` paths.
An inherited-variable-unset recursive GNU make probe printed both exact paths
from a child recipe. The probe makefile/log hashes are
`fe46c8c7b16aea3e31c9b20746abd49ff0fc16d4b59678a12a91b711c349904b`
and `3b7a38205c82ea1c0484329ceb21fc5c8a29012caaad1e8d0b0b18253155a1af`.
The failed first run remains immutable. A single retry of `check-yosys
check-openroad synth` is pending renewed helper/script pin review and launch
resource gates. Mixed Liberty time units still prevent timing qualification.

The focused pure suite now passes 5/5, including one synthetic exact-count and
missing-macro negative check for the targeted post-synthesis diagnostic.

## One reviewed LEF retry: synthesis completed

Independent source review accepted the repinned retry after the helper was
committed at `9c3df6d42a5a5175a754bc0eefbfe6a852507d03` (module SHA-256
`f246bdddf0750923c93e50925faae4d8a5de18e57bece3cdd6929bc13454e29c`).
The scratch `synth-preflight.json` SHA-256 was
`34056ac7feaa9f8d8d8416f317cc07609bbf6e7f58611b2d97f6c2002b82ff72`;
the reviewed script SHA-256 was
`0b18d040b425516d270ba7f00f57eff1ce868bab8d2721553a65e066c821e500`.
The source-only preflight passed. At launch, `MemAvailable` was 13,475,116
KiB and the selected `/home` scratch filesystem had 100,515,209,216 free
bytes, exceeding the 12 GiB/4 GiB gates. The single `make -j1 ...
check-yosys check-openroad synth` invocation in the pinned image exited zero.
No further heavy run is planned.

ORFS `synth.log` (SHA-256
`83e40f0b91d04de7b2fb8b2ad4053b2ded7a97703239daf022a2e65019b917ce`)
shows the generated Liberty and exact macro LEF read; OpenROAD reports one
library cell created from that LEF, links `riscv`, and writes `1_synth.odb`.
The ODB SHA-256 is
`a044fbdc63c165e3a39df39e5849d58aad759eea43968a8ce9fddd882ebd9b07`
(9,690,395 bytes). The saved `1_2_yosys.v` remains SHA-256
`31651f4c068d5068082230c5d1509a4075a674d2061cb96d02c8643f8f92d3bb`.
The `mem.json` SHA-256 remains
`e9d500c30b7b5e00a39bd6d8a2b109ee98820b246277a24a0147e127dfab8633`.
The targeted `post-synth-memdiag.json` SHA-256
`0b18ff90605153ed3fb8420c8262c9252c83c1821e7d188554f0ef97bbd2cd7a`
reports all eight expected `fakeram7_1024x8` lane instances, separately
classifies the four expected non-target arrays, and finds no unexpected
black-box type. It is a pre-mapping structural diagnosis and does not itself
prove behavior.

The raw Yosys `synth_stat.txt` SHA-256
`8d1b8c98e0c0b80dbf67af00cb8b98f083bf09671784f3a10d6751dcce946588`
reports `Chip area for top module '\riscv': 5056.135216` in its own area
units and counts eight macro cells in the hierarchy. This is a **single
macro-enabled area-estimation metric**, with no paired ordinary area delta in
this checkpoint. GNU Time `synth.time` SHA-256
`ce9f8f0ac134ef7eeee92e30faa4a9d987be8746d8bb6caf2945fe7600effc40`
records 12.47 seconds wall time and 243,096 KiB maximum process RSS for the
bounded make command. The 1_synth OpenROAD log SHA-256 is
`1a64f3b37889536f3167b9b875e4eec60b561be83086a433d54048e0023baac4`.

The one-token scratch Mandelbrot change, asynchronous internal RAM read,
write-hold output FF boundary, unbound ROM/other arrays, and mixed Liberty
time units remain explicit limitations. The result does not qualify functional
equivalence, timing, route, general macro generation, or the Phase 2D service
catalog. The original failed synthesis receipt and outputs remain preserved in
the separate `handoff-clocked-candidate` scratch root.
