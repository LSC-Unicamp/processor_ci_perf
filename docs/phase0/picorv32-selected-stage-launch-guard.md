# Selected PicoRV32 final-job launch guard

The selected-stage launcher captures the resolved effective job, ordered
source bytes, target and generated assets, working directory, and exact argv.
Immediately before invoking the final command without a shell, it rehashes
the same inputs. The focused test rejects changed RTL bytes, changed stage
membership/order, and changed target bytes before the runner is called. The
unchanged control invokes the runner once. This is a selected-job guard; it
does not assert completeness of arbitrary include graphs or migrate every
legacy Perf command.

A fresh Colorlight i9 FPGA metrics final job exercised that launch path. The
[launch receipt](artifacts/picorv32_guarded_metrics_launch_receipt.json)
(SHA-256 `8ea71d3b8f92d2fd44d9022b10fc335122f77c515bebd6025b896c24fb7440b4`)
pins the one-file PicoRV32 effective job, board constraint, Perf frontend and
template, tool launchers, both guard modules, working directory, and exact
`/usr/bin/time` plus Perf argv. The run exited 0 in 4.81 seconds at 246,172
KiB peak resident memory. Its [flow record](artifacts/picorv32_guarded_metrics_flow.json)
has SHA-256 `01e745a19df4ccf81012181658d929abe00838926c7318cb1f7d9432101d58ad`,
identical to the earlier selected metrics job. The [resource report](artifacts/picorv32_guarded_metrics_report.csv.gz),
[time record](artifacts/picorv32_guarded_metrics.time),
[stdout](artifacts/picorv32_guarded_metrics_stdout.log.gz), and
[stderr](artifacts/picorv32_guarded_metrics_stderr.log.gz) preserve the
new execution separately.

The guard checks the selected input snapshot at the final launch boundary.
It cannot eliminate a mutation in the interval between rehash and a
frontend opening the file, and it does not prove unlisted textual includes.
