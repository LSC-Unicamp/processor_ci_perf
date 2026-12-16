# Ibex active-define frontend source-graph probe

This is one bounded Phase 0B-01/P0C-02 diagnostic, not a synthesis job or a
stage certificate. The [machine-readable receipt](artifacts/ibex_verilator_lint.json)
contains all 58 ordered source paths and SHA-256 values, the exact 72-element
argv, source/config pins, resource preflight, and result metadata. The
[raw log](artifacts/ibex_verilator_lint.txt) is retained byte-for-byte under
SHA-256 `7589d8ca307d8aa79a9ec3f6a2c825a91eb952efd217c8fb61ad17f7c58e8e87`.

## Selection and execution

- Perf starting commit: `bbcd132`.
- Ibex source checkout: `19592a1fc7ba7e85427906cd4d86b8356b91a45d`.
- Legacy RV-Bench config SHA-256:
  `4bd90ca5fcb2b824fa41ce89616d113f8dcf261daa4e0c873edca06c55b12216`.
- Discover neutral Wrapper-qualified config SHA-256:
  `abf1559d35ea892f6723ffc17fb4e58df56b5cc8f2e5e32674503d0281254a85`.
- The two selected lists have the same 58 RTL paths in the same order. The
  legacy config supplies five include directories, top `ibex_top`, no
  authored defines, and no selected parameter overrides. This probe uses
  those values with Verilator 5.054 `--lint-only`, `-j 1`, and warnings kept
  nonfatal. Its `--Mdir` points to isolated `/tmp` scratch. The neutral
  document's additional include directory `.` is recorded, not silently
  added to this legacy-input run.
- Exact launch preflight: `MemAvailable=13,053,091,840` bytes, above the
  12 GiB threshold; `/tmp` available `4,574,965,760` bytes, above 4 GiB.
  One Verilator invocation ran for 0.251 s, with 57,872 KiB peak child RSS
  and zero produced scratch bytes.

## Observed boundary

Verilator exited 0 and reported 60 modules. The log contains no `%Error` or
missing/ambiguous declaration or include diagnostic. It contains three
`%Warning-UNOPTFLAT` warnings. The first is at
`rtl/ibex_id_stage.sv:220:16` on
`ibex_top.u_ibex_core.id_stage_i.instr_executing_spec`; the other two concern
`rtl/ibex_controller.sv:864:33` and `rtl/ibex_id_stage.sv:177:37`.

Discover's textual source-order scan previously reported three missing
`formal_tb_frag.svh` references. This selected Verilator branch did not
report them as missing. That is evidence that the literal references alone
cannot decide active include closure. The probe does not establish the
ASIC/FPGA synthesis define variants, a complete compile dependency graph,
absence of optimized-away logic, final tool argv parity, or correctness of
the three combinational-loop warnings. The five-versus-six include-directory
difference also remains unresolved. P0B-01 and P0C-02 remain Open pending
their full frozen evidence; no neutral stage delta is promoted here.
