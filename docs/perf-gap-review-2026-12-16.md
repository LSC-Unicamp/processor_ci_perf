# ProcessorCI Perf — Repository gap review and proposed roadmap refinements

**Review date:** 2026-12-16
**Upstream:** https://github.com/LSC-Unicamp/processor_ci_perf
**RV-Bench snapshot:** https://github.com/LSC-Unicamp/processor_ci_perf/tree/RV-Bench_snapshot
**Pinned reference:** `0f2c24a`
**Status:** Static source review only; synthesis, P&R, FPGA hardware, and benchmark comparisons were not executed.

## 1. Decision

Keep the existing roadmap, including the frozen Phase 0–4 wording, IDs, and denominators. Treat this review as a **non-normative audit appendix** until a separately committed, versioned amendment is accepted. Do not add checks casually or mark checks complete based on source inspection alone.

The roadmap is strong on build reproducibility, source provenance, ASIC memory substitution, separation of FPGA metrics from hardware, and inspect/plan/start/status/result MCP operations. Its most consequential missing *explicit* concept is **measurement comparability**: area, utilization, timing, and power claims must be labeled by their exact design boundary, implementation stage, assumptions, constraints coverage, target, and model fidelity before comparing cores.

## 2. Confirmed code-level observations

| ID | Severity | Source evidence | Risk | Existing roadmap home |
| --- | --- | --- | --- | --- |
| R-01 | High | `core/fpga.py` Vivado parser initializes `wns_ns = 0.0`, `dynamic_w = 0.0`, and `device_static_w = 0.0`; missing inputs can survive as numeric zeros. | False "measured" timing or power on partial runs. | P1C-02, P3C-01 |
| R-02 | High | `core/fpga.py` ECP5 report puts FMAX into a `Resource,Used,Available,Utilization %` CSV with `constraint / achieved * 100` and no zero guard. | Incorrectly interpretable Fmax percentage; division-by-zero if `achieved` is zero. | P3C-01 |
| R-03 | High | `templates/vivado.j2` metrics mode infers clocks from names and assigns `10.0 ns`; ECP5 metrics mode uses `--lpf-allow-unconstrained`, `--out-of-context`, `--ignore-loops`, `--timing-allow-fail`. | Useful OOC measurements can be mistaken for fully constrained/in-context Fmax. | P2A-03, P3A-02, P3C-01 |
| R-04 | Medium | `core/fpga.py` automatically tries several HDL frontends and `abc9`/`abc` fallback; it records selected parser/mapping for ECP5. | A measurement may change when a fallback changes mapping semantics; provenance must be retained. | P1B-01, P3B-01 |
| R-05 | High | `core/fpga.py` can return synthesis-only utilization after nextpnr failure or timeout. | Valid partial results must not be promoted to placed/timing-complete results. | P1C-01/02, P3B-03 |
| R-06 | Medium | `core/fpga.py` Gowin flow has `report(...): pass`. | Listed tool support is not equivalent to qualified metrics support. | P3A-02, P3C-01 |
| R-07 | High | `core/asic.py` sets `CLK_PORT` default to `clk`; OpenROAD synthesis script uses a fixed `CORE_UTILIZATION=5`, `PLACE_DENSITY=0.10`, and platform-specific margins. | Clock timing might be unbound; platform/method assumptions affect comparative QoR. | P1A-02, P2A-03, P2B-02 |
| R-08 | Medium | `main.py` uses environment-selected RV-Bench flat `files` and `top_module`, and `--use-pci-wrapper` appends assets while changing top to `fpga_top`. | No single stage-typed effective job or qualified hardware integration graph. | P0, P1A-01, P4A-01/02 |
| R-09 | Medium | `core/fpga.py` maps a subset of Yosys ECP5 cell types to part resources. | Unsupported cell types and utilization completeness need explicit reporting. | P3C-01 |
| R-10 | Medium | Snapshot exposes more CLI controls than main, including `--nextpnr-timeout`, `--defines`, and extra FPGA fallback options. | Refactoring from main alone can regress working snapshot behavior. | P1D-02, P3B-02 |
| R-11 | Medium | RTL source-graph and synthesis scripts share mutable working-dir generated paths. | Collisions, stale reports, and non-reproducible concurrent jobs. | P1B-02, P1C-01 |

Source links (pinned):
- https://raw.githubusercontent.com/LSC-Unicamp/processor_ci_perf/0f2c24a/core/fpga.py
- https://raw.githubusercontent.com/LSC-Unicamp/processor_ci_perf/0f2c24a/core/asic.py
- https://raw.githubusercontent.com/LSC-Unicamp/processor_ci_perf/0f2c24a/main.py
- https://raw.githubusercontent.com/LSC-Unicamp/processor_ci_perf/0f2c24a/templates/vivado.j2
- https://raw.githubusercontent.com/LSC-Unicamp/processor_ci_perf/0f2c24a/templates/openroad.j2

## 3. Improve within existing frozen checks (no ID/count changes)

1. **P1C-01 / P1C-02 / P2B-02 / P3C-01 — metric provenance and validity:** encode `measurement_stage` (synthesized, placed, routed), `design_boundary` (bare core or FPGA integration), `target`, `corner`, `clock_constraint`, `constraint_coverage`, `activity_source`, `memory_model`, `frontend`, `mapping`, and `validity_reason`. Unknown values must be null/absent, never numeric zero. Include test fixtures with missing, malformed, and contradictory reports.
2. **P3C-01 — Fmax:** report actual `fmax_mhz` and requested `clock_target_mhz` as separate dimensions, with a timing objective pass/fail; do not place Fmax into the generic resource-utilization CSV or divide by achieved frequency without validation.
3. **P3A-02 / P3B-03 — out-of-context timing:** retain out-of-context resource estimates, but record whether clocks, input/output paths, generated clocks and asynchronous groups are constrained. A 10 ns clock created by name matching is a *measurement assumption*, not validated core timing intent.
4. **P3B-01 / P3C-02 — frontend/mapping provenance:** record each attempted parser, reason for fallback, stage reached, selected mapping, and tool/plugin version. Do not silently mix runs using `abc9` and classic `abc` in a comparability group.
5. **P3A-02 — qualified target matrix:** separate *advertised backend/board* from *installed*, *build-capable*, *metrics-capable*, *bitstream-capable*, and *board-tested*. Explicitly return unsupported for unimplemented Gowin reports.
6. **P2B-02 / P2C-04 — ASIC area/power validity:** present standard-cell area, sequential-cell area, macro footprint, physical footprint, and filler/tap overhead as distinct values. Power must state vectorless assumptions or activity trace (VCD/SAIF), operating voltage, and corner; otherwise power is unavailable.
7. **P0C-02 / P2C-03 / P3C-01 — design preservation:** verify top is retained, report unexpected black boxes, unconnected clocks, optimized-away logic and memories, and unusual resource ratios. Do not infer correctness from nonzero area alone.
8. **P1D-02 / P3B-02 — snapshot migration:** maintain an explicit parity table per frontend/target. Preserve snapshot handling for read failures, timeouts, synthesis-only fallback, and Vivado source ordering before neutral promotion.

## 4. Suggested *versioned amendment* topics (not added to frozen checklist)

These are candidate concerns for a future roadmap extension, not modifications to Phases 0–4:

### PERF-QUALITY: Measurement identity, assumptions, and comparable cohorts

- Define a `measurement_profile/v1` type (or equivalent typed result section) for design boundary, tool chain, target, source/parameter digest, memory model fidelity, implementation stage, clock/SDC coverage, PVT corner, switching activity assumptions, and backend provenance.
- A comparison API may consider two measured results directly comparable only after checking compatible profile dimensions. It should explain every incompatibility rather than producing a misleading combined ranking.
- Clarify whether ASIC macro cell area and physical area are reported separately; distinguish partially modeled memory from technology-mapped memory and treat unqualified functionality as such.
- Do not compare a bare-core FPGA OOC utilization result with a full Wrapper+Controller bitstream utilization as if they are the same design boundary.
- Add optional multi-seed/multi-run P&R variability analysis *after* single-run reproducibility is stable; record seeds and report distributions rather than only the best result.

### PERF-QUALITY: Report parser conformance corpus

- Pin representative real raw reports for ORFS, Yosys/ECP5, nextpnr, Vivado and (when implemented) Gowin, with positive/negative expectations and stage markers.
- Include malformed/truncated reports, zero achieved Fmax, empty utilization, missing/invalid power, unsupported resources, synthesis-only fallback and stale report controls.
- Assert that derived values agree with raw source fields and units; changes in backend version trigger parser qualification, not silent acceptance.

### PERF-QUALITY: Power and timing methodology

- Formalize area-only, timing-qualified, vectorless-power and activity-qualified-power levels. If there is no supported power flow for ASIC, report `unavailable` rather than fabricating a metric.
- For timing distinguish achieved clock, target period, WNS, TNS, unconstrained endpoints and stage (pre-placement/post-placement/post-route); avoid using an arbitrary clock name heuristic as validation.
- Version implementation method choices (optimization effort, placement density, mapping engine, hierarchical synthesis, physical corner and seed) within target profiles.

## 5. Minimal first set of executable regressions

1. Parse a real successful ECP5 nextpnr report and verify Fmax, stage, resources and board limits.
2. Parse an ECP5 synthesis-only case (nextpnr timeout/no-fit) and verify `partial` utilization with timing unavailable.
3. Feed Fmax `achieved=0`: produce an invalid/unavailable timing metric, never divide by zero.
4. Feed an incomplete Vivado power/timing report: keep values unavailable, never fill power or WNS with 0.0.
5. Compare two successful FPGA jobs differing only in parser or mapping and verify the comparison layer flags methodology drift.
6. Apply a changed memory model or byte-write substitution in ASIC and verify it cannot receive an unqualified functional-equivalence label.
7. Launch two jobs concurrently and prove neither reads the other's generated script/reports.
8. Request Gowin metrics on a backend with no reporting implementation; require an explicit `unsupported` result.
9. Verify target clock port binding and constraint coverage against the selected elaborated design.
10. Verify missing and extra unqualified HDL files trigger source closure review rather than silent auto-inclusion.

## 6. Recommended sequencing

**Immediate:** correct report parser semantics and build fixture tests in parallel with Phase 0; they are low-resource and make subsequent measurements more trustworthy.
**Next:** complete immutable job plan and isolated execution (Phase 1), then run one qualified ASIC and one qualified ECP5/Vivado metrics representative.
**Then:** deepen macro and clock methodology (Phase 2) and metrics comparisons (Phase 3) on only a pinned representative set.
**After a qualified hardware integration:** enable FPGA hardware build and physical-board checks (Phase 4) without treating board access as optional evidence.

Do **not** expand to full 202-config synthesis, additional targets, new PDKs, or automatic agent patching before baseline source selection, metric validity, and receipt semantics are proven. All 202 configurations are inventory scope, not required real-tool run scope.

## 7. Remaining verification limitations

This review inspects publicly accessible source at `main`, `RV-Bench_snapshot`, and the pinned `0f2c24a`. It does not independently enumerate the private/local RV-Bench adapter repository, execute toolchains, confirm branch-head SHAs, test physical boards, or verify the older MCP branch. Findings about command/output behavior beyond explicit code paths require executed receipts and should not close frozen checks by themselves.
