# Pinned Pico Wrapper reference admission

The selected Discover config, core revision, RV-Bench hardware wrapper bytes,
and real Wrapper directed response run now have a separate immutable Wrapper
report and reference. This Perf admission selects the reference only when the
caller names the stable Wrapper checkout. It pins both report and reference
SHA-256 values and the exact Wrapper verifier sources, then invokes Wrapper's
`perf`-only verifier as a subprocess. The verifier rechecks the selected
config/source/wrapper/program bytes and replays the retained raw Wishbone log.
A bare report object or matching status string cannot admit the build.

Wrapper report ID: `d3dc6d8a9bff83a8824ffd4aa5462255868e8524f8a0ff0517c71d035d9b9df7`.
Report SHA-256: `10b57fc54e173dc3f1cb917e6e51a69229f92c7164148d22169c2454279317ea`.
Reference SHA-256: `b2973a417f7ae3b142165bc1bb665091928ea6d54dd5f775e07bd66d65f1a81d`.
The current stable Wrapper checkout is
`/home/gabcro/Code/Processor_CI/processor_ci_wrapper` at `55ac668`.

The selected inspection now returns the admitted report ID. It still reports
`reset_behavior_unqualified`, so no fresh hardware build or loadable artifact
was launched or published by this change. The local focused inspection and
artifact boundary suite passed five tests; syntax and diff checks passed.
