# Phase 2B ordinary ASIC checkpoint

The selected ordinary route is PicoRV32 with the published Discover neutral
`asic` source set, one `picorv32.v` input and top `picorv32`. The source is at
RV-Bench checkout `87c89acc18994c8cf9a2311e871818e87d304568` and SHA-256
`0836050971b3c6cdd28ac3b1e5719a67fb645161912bef1e472e63995ceb0622`.
The neutral input and Phase 1 plan select the explicit `asap7-orfs-picorv32`
profile, one ORFS worker and the same final legacy Perf ASIC command shape
used by the saved Phase 0 job. The Phase 1 plan binds its neutral and target
digests, exact Docker argv/environment, source bytes, target SDC, tool path,
scratch root, limits and expected output names. It creates the filelist with
a pinned literal before the Perf command, then saves the actual filelist hash
as an output. The source set is resolved from the neutral contract; no flat
config is inferred.

The [Phase 0 ordinary job](phase0/picorv32-asic-highmem-final-job.md) supplies
the independent baseline. Its archived Docker image digest is only 58 hex
characters after `sha256:` and therefore cannot be treated as an exact image
identity. The installed tag resolves to full image digest
`sha256:7aebc8b99f99d4d516b79edb7d0d39d2b1cb1fb6db412712bb550a7e1d697e2c`;
the new job pins this full identity. The legacy command remains usable. Exact
historical target equality is unavailable because the archive also lacks
complete image/PDK bytes. Any new equality claim is limited to captured
current inputs and outputs.

`core.phase2_asic_results.normalize_ordinary_asic` reads the exact area CSV
and finish report, hashes them and separates reported cell area, sequential
area, macro area, physical footprint, timing and power. The Phase 0 report
records 1529.52948 total cell-library area units and 582.1065 sequential
area units. It has no macro or physical-footprint area row, so those fields
remain null. The clock is **10 ps**, or 0.01 ns, because the selected ASAP7
Liberty declares a 1 ps unit. The archived finish report records a minimum
period of 880.54 ps, WNS of -870.54 ps and 1597 setup violations. This is a
measured failure of the selected timing objective, not a 10 ns run. The raw
power report says 1.02 W, but a qualified power value is unavailable without
pinned voltage/corner and vectorless or VCD/SAIF activity assumptions. The
normalizer retains the raw number separately and does not label it measured.

The fresh run used Phase 1 plan digest
`c5d0c33ab54a923c588268b3f678f77ed6612c387ace24b266351d2e0786e0e6`,
neutral digest `8804cb08d07df049915d4a9451b0d6aa2de59987cb24eb1cd912d7395a6de35a`
and target digest `efd00196ce5b8ca52f8bfa780b32c72b49ca924b970151b7c5bd9ab1b728c2f5`.
The pinned full installed image digest is given above. The launch preflight
recorded 11,607,964 KiB MemAvailable, 47,205,328 KiB swap free and
100,893,982,720 bytes scratch free. One isolated Docker job had a 28 GiB
container memory cap, two CPUs, one ORFS worker and an 1,800 s outer wall cap.
It exited zero after 1,566.66 s; the inner Perf command took 1,566.24 s,
peaked at 12,992,268 KiB process RSS and reported zero swaps. The final
Yosys check reported zero problems. The complete command, environment,
source/target hashes, target tool files and stage log are pinned in the
[plan](phase2b/artifacts/picorv32_plan.json),
[Phase 2A inspection](phase2/artifacts/picorv32_asic_inspection.json),
[execution receipt](phase2b/artifacts/picorv32_execution.json) and
[raw stdout](phase2b/artifacts/picorv32_stdout.gz). No additional ASIC job
was launched for this checkpoint.

Post-run `/work/rtl.f` contains exactly `/source/picorv32.v` followed by a
newline, with SHA-256
`f572baadd701f47d287ed01baaa2d87b90aaeb92be5722ada9ffba150bbd0cff`.
This satisfies Phase 2A's required post-run verification of the planned
literal filelist. Its source order, one source SHA and top match the selected
legacy receipt. The final Perf argv and generated `openroad.mk` bytes match
the selected legacy job; its SDC hash matches too. The fresh area CSV,
finish report and synthesis check are byte identical to the legacy saved
artifacts. The [comparison](phase2b/artifacts/picorv32_comparison.json)
records all hashes. Intentional differences are the neutral input and durable
plan, explicit `CLK_PORT=clk`, private scratch paths, full installed image
digest and a 1,740 s inner timeout. Since the archived image digest is
malformed and its exact PDK bytes are unavailable, exact historical target
identity remains unavailable. The saved reports agree byte for byte; this
does not turn the old 10 ns timing label into a valid measurement.

The fresh [normalized result](phase2b/artifacts/picorv32_normalized.json)
reports 1,529.52948 library area units total cell area, 582.1065 sequential
area units, and no reported macro, physical footprint or filler/tap area.
The verified `clk` binding and Liberty unit make the 10 ps objective explicit:
minimum period 880.54 ps, WNS -870.54 ps, 1,597 setup violations and no
hold violations. The objective **failed**. The 1.02 W raw report is retained
but normalized power is unavailable because activity assumptions are not
pinned. These results are ordinary synthesis evidence, not functional,
power, timing signoff or a claim about every ASIC profile.

Three focused tests use immutable Phase 0 reports and controls for zero area,
contradictory clock, missing final report, partial synthesis, unbound clock
and unpinned power assumptions. All three passed with syntax and diff checks.
P2B-01 through P2B-03 have evidence for this selected PicoRV32 ordinary job;
the frozen roadmap disposition remains with the coordinator.
