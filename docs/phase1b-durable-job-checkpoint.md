# Phase 1B durable job checkpoint

The job API is `core.phase1_jobs.plan_job`, `inspect_job`, `start_job`, and
`get_job`. Planning consumes a Phase 1A input receipt plus a caller-selected
absolute executable path and exact argv. It makes no synthesis call and creates
no job directory. The plan pins the neutral and target digests, ordered source
hashes, top, clock, frontend name/version/executable hash, argv, environment,
private cwd, execution limits, expected outputs and expected metrics. Its
`plan_digest` hashes canonical JSON excluding only that digest. A deterministic
`job_id` identifies the pinned request.

`start_job` stores `plan.json` and `status.json` under the selected absolute
state root, then launches a detached Python worker. The worker uses a private
`scratch/` and `results/` directory. It re-runs Phase 1A input verification,
source snapshot verification and executable hashing immediately before opening
the tool. The tool receives an exact argv list with no shell. A wall-time
timeout kills its process group; a per-process address-space limit and sampled
aggregate process-group RSS enforce the profile memory ceiling. The pinned worker count is checked against common
argv and environment controls. The terminal execution receipt hashes stdout,
stderr and present expected outputs. `get_job` reads the persisted plan and
queued/running/terminal state in a new caller process.

The focused `tests/test_phase1_jobs.py` fixture uses a tiny local Python
command, not an HDL tool. Two detached jobs ran in distinct private directories
and returned durable terminal receipts. A changed source was rejected before
queueing; a changed config after queueing was rejected at worker prelaunch, and
the tool marker was absent. A sampled process-group overage was terminated and
normalized as a resource failure. Together with the Phase 1A input tests, seven tests
passed. Syntax and diff checks passed.

The RSS check samples every 200 ms, so a transient burst may exceed the
ceiling between samples. The worker-count check covers pinned tool flags and
environment values, not an arbitrary backend's internal process tree. A
backend adapter must supply reviewed tool argv and output names.
Generic process success records `last_stage=process`; result normalization
must inspect pinned backend reports before claiming placed, routed or measured
evidence. The source snapshot also retains its Phase 1A include-closure limit.
