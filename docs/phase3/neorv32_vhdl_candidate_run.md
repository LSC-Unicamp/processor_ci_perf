# NEORV32 bounded VHDL metrics candidate run

The source-only plan in [NEORV32 VHDL candidate](neorv32_vhdl_candidate_plan.md)
was executed once after coordination released the Perf heavy slot. This run
does not publish a Discover config or close P3B-02. Its
[machine receipt](artifacts/neorv32_vhdl_candidate_run_receipt.json) records
the exact nested conversion and Perf argv, local job path, artifact hashes,
prelaunch resources and stage outcomes. Raw logs and netlists remain under
`/home/gabcro/.cache/processorci-perf/phase3-neorv32/957b846551650c4e5985afd7bd6a1f07356f0639e1c9123a1480889d3fd0399d`.

Prelaunch had 15,031,697,408 bytes MemAvailable and 100,392,566,784 bytes
free on the isolated `/home` state and TMPDIR mount. `/tmp` had only
3,490,054,144 bytes free, below the 4 GiB launch gate, so the job set TMPDIR
under the isolated `/home` root and did not use `/tmp` for scratch. The shared
runner bounded the one-worker job to 180 seconds and 2 GiB; conversion had a
separate 90-second limit. The corrected Perf `main.py` hash was
`e8d84d73ab7225dee44369c1bb0290d72601d5fececee5c7f7197825ec9341d0`,
including explicit `--constraint` forwarding. The job finished in 5.902
seconds with Phase 1 process exit 0.

The GHDL plugin converted the 20 ordered VHDL sources with library `neorv32`
and `--std=08` into a 623,327-byte Verilog netlist containing the exact
`neorv32_cpu` top. Its notes report the default CPU ISA/tuning and inferred
small register-file and frontend RAMs; there was no conversion error. Perf
then selected Yosys `read_verilog_sv` with ABC9 on its first attempt, with no
frontend or mapping fallback. The synthesis JSON retains `neorv32_cpu` as
top with 2,617 cells, including 1,455 LUT4, 716 TRELLIS_FF and 41
TRELLIS_DPR16X4.

Nextpnr used the explicit `clk_i` 25 MHz clock-only LPF and the checked ECP5
45F part. It accepted the target settings, placed the out-of-context core,
and completed routing of 8,743 arcs. It printed a post-route maximum-frequency
estimate and slack histogram before aborting with
`std::invalid_argument` / `stoi`. It wrote no place-route report, and the
PNR JSON is zero bytes. Perf returned success through its documented
synthesis-utilization fallback and emitted a CSV containing 1,455
TRELLIS_COMB and 716 TRELLIS_FF. This is **partial synthesis utilization**.
The printed clock estimate is not a valid placed timing result. The missing
memory row is not proof of zero memory use: the synth top contains 41
TRELLIS_DPR16X4 cells, so memory accounting requires separate P3C review.
No bitstream was built.

Saved evidence narrows the failure to after routing and timing text, before
the requested report and PNR JSON were completed. The installed nextpnr
binary is stripped, and the job retained no core dump or backtrace. The
converted netlist was accepted through synthesis and routing, so the failure
is not a parse rejection. The exact `stoi` call and input that triggered it
cannot be identified from these artifacts. A design-specific netlist/name
interaction or a nextpnr post-route reporting/output defect remains possible;
the target options were accepted through routing. No second run was made.

The run proves that this pinned candidate can convert and synthesize in the
installed frontend. It does not establish why nextpnr aborted, placed
metrics, general VHDL support, a reviewed Phase 0 source-stage receipt, or
legacy final-job equality. A source-stage reviewer must decide whether the
candidate 20-file set and default generic selection are acceptable before
Discover publication. P3B-02 and P3B-03 remain Open, and the frozen checklist
is unchanged.
