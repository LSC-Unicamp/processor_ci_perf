# Reviewed prepared-source input admission

`adapt_discover_input` now has a narrow opt-in path for a reviewed patch on a
pinned Git checkout. The neutral config keeps its upstream `source_revision`
and records exactly one `preparation.reviewed_patches` item with
`kind: reviewed_external_patch`, `review_status: approved`, the exact embedded
diff and its SHA-256, touched-path before/after hashes, and a
`selected_source_sha256` map. That map must cover every resolved stage RTL
source and named consumed header. The separate `after_sha256` map covers every
changed path, including non-RTL preparation assets. A changed patch,
path, or byte fails before lint and at later baseline and candidate replays.
The clean-checkout path retains its previous behavior.

Prepared input admission requires `report=None` and an exact local Verilator
lint replay. A Discover report marked `source_dirty=true` is not converted
into a reusable source pin. The replay accepts only warning-control flags
matching `-Wno-*`; source, top, include directories and defines come from
the loaded neutral config. The recipe is materializable from a clean upstream
checkout by Discover's reviewed external patch path. This is a Perf input
receipt, not a Discover
publication. Its `include_closure` remains `unverified` until final opened
files and headers are independently reviewed.

I exercised the path on two existing prepared checkouts, without editing
their RTL:

| Prepared case | Exact selected simulation input and result | Patch and dependency boundary |
| --- | --- | --- |
| e603 at `b246aaa5343b195c0e73ab0776871a3a60b29e0d` | Explicit `e603_core_rams.v`, `e603_soc_misc.v`, `e603_hand_mux_bit.v`, and auto-loaded `e603_core_wrapper.v`, with `design/core`, `design/soc`, `design/tech` includes; Verilator 5.054 lint exited 0. | Exact tracked diff SHA-256 `003f1de5d239cab9a46affcb7ac8bf2d480f4e965171c55d243acba0524714e0`; the prepared pin also covered `design/core/global.v`. The separate [dependency check](e603-discover-simulation-base-checkpoint.md) identifies the opened header. |
| riscv_fpga at `def2d90ed133fc0c052478dcbe6663295cdf8c21` | Explicit `src/ciscv.v`, `src/eeprom.v`, and `src/mandelbrot.v`, `src` include, and `PROCESSOR_CI`; Verilator 5.054 lint exited 0. | Exact tracked diff SHA-256 `f682f10d947338c843615f64611ab8bebe4faf4baa904377eec6e72ca6f105ee`; the prepared pin covered both modified RTL files and the staged `rom.txt`. The separate [dependency check](riscv-fpga-simulation-base-lint-checkpoint.md) identifies the opened three-file closure. |

Seven directly implicated tests pass, including clean legacy admission, a
prepared replay, patch drift rejection, candidate-index drift rejection, and
baseline replay drift rejection. Syntax and diff checks pass. These local
receipts establish a safe way to inspect the prepared candidates; they do
not choose a neutral base or derive a stage delta. Discover must still review
and publish a complete explicit simulation source list, and Perf must resolve
that published list against the checked ASIC and FPGA final jobs. RTL
correctness, macros, timing and metrics are outside this decision.
