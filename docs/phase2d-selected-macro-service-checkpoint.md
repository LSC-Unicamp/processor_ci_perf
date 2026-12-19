# Selected ASIC macro service checkpoint

The versioned [local selection](../profiles/asic/riscv_fpga_macro_area_selection.json)
and `SelectedMacroService` expose the **saved** riscv_fpga/asap7 area-only job
through one source-only inspect, plan, status and result boundary. The
selection pins the published Discover neutral config, prepared nine-source
checkout, reviewed patch and one-token scratch patch, eight-lane wrapper,
filelist, ROM, FakeRAM LEF/Liberty, SDC, Make file, run script, inventory and
area qualification. It also pins the raw synthesis log, GNU Time, mapped
netlist, ODB, Yosys check, stat and post-synthesis memory diagnostic. Missing,
symlinked or changed selected files reject. An unknown target rejects before
inspection. The local absolute paths are intentionally operator-owned; an
absent scratch checkout is unsupported rather than reconstructed from a flat
config or an unreviewed replacement.

The saved run reached `synth` and exited zero. Its checked top is `riscv`,
eight `fakeram7_1024x8` instances occupy the exact reviewed lane paths,
four other arrays remain separately classified, and Yosys check reports zero
problems. The top stat reports 5,056.135216 library-area units of hierarchical
cell area and 626.94 sequential-cell area units. The macro row's area is
rounded in the stat, so the service leaves exact macro area and physical
footprint null. Timing and power are unavailable: this was synthesis only,
the macro and standard-cell Liberty time units differ, and no qualified
activity is pinned. The source substitution is an area estimate; functional
equivalence is unproved. This adapter does not reinterpret the saved result
as a Phase 1 durable job receipt.

`start_macro_job` returns `macro_start_unsupported`. The selected script is
an already executed, absolute-path scratch command. Running it from the
Phase 1 service would bypass that service's source snapshot and job identity:
its current `ordered_inputs` are the neutral nine original sources, while
the selected job replaces `src/ram.v` with a generated wrapper and consumes
generated LEF, Liberty and ROM assets. Phase 2A's inspector and manifest are
also specific to the one-source PicoRV32 ordinary job. No Docker or HDL
command ran in this checkpoint. Two focused source-only tests passed, as did
syntax and diff checks.

## Exact shared-service work still required for P2D-02

1. Add a reviewed, target-catalogued **transformation receipt** to the Phase 1
   input snapshot. It must carry the original and final ordered nine-file
   hashes, the one `src/ram.v` replacement, ROM, copied LEF/Liberty, source
   revision and both patch identities. The plan digest must include that
   receipt. Verify each original and final byte before planning and launch.
2. Extend the Phase 1 durable runner with a finite `staged_inputs` list of
   `(role, source_path, sha256, scratch_relative_path)` entries. Under its
   job lock, copy only reviewed generated files into its private `{scratch}`;
   reject path traversal, symlinks, missing or changed source bytes, and a
   changed staged copy before `Popen`. The generated filelist and Make file
   must point at those exact private paths. Mount source read-only and the
   private scratch writable. Retain the one-worker, wall, memory and scratch
   resource gates and exact Docker image identity.
3. Extend ASIC inspect to validate the nine-file transformation and generated
   assets with the selected clock bound to source `raw_clk`. Its timing result
   remains unqualified until mixed Liberty units are resolved. Add the
   transformed profile to the fixed operator catalog; do not accept client
   supplied shell text or infer macro presence from area alone.
4. Dispatch macro `inspect/plan/start/status/result` from the existing CLI and
   MCP facades to the **same** service methods. Preserve the existing ordinary
   ASIC and legacy routes. The new result must bind the Phase 1 execution
   receipt, saved final filelist and raw output hashes to the area-only
   normalizer. Repair replay must name the failing plan digest and exactly
   one reviewed change, then use a separate private job and retain both
   receipts. A changed input or missing macro binding fails closed.

This checkpoint supplies a selected evidence adapter and the concrete runner
gap; it does **not** close frozen P2D-02.
