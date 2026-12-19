# Phase 2D optional memory replay identity

The selected Phase 1 catalog may supply a 64-character lowercase SHA-256
`memory_profile_digest` for a reviewed ASIC memory profile. `plan_job` includes
it in the candidate job identity and plan only when supplied. Omitted and
explicit `None` calls produce the same legacy plan, job ID, and plan digest;
invalid digest values fail before planning. Persisted plans validate its shape
as well as their full plan digest.

The bounded ASIC replay validator requires the reviewed memory digest to be
present in the failing plan, changes it to the reviewed candidate digest, and
keeps neutral source and target digests identical. For any reviewed target or
source replay, the other two dimensions must remain identical. The reviewed
receipt still pins the candidate plan digest, which includes its command,
environment, outputs, and memory profile identity. A memory proposal with no
original memory digest remains unadmitted rather than guessing a baseline.

The field is an identity for a separately reviewed memory profile. It does not
discover views, hash physical files, authorize synthesis, or prove macro
functional equivalence. The proposed macro service must separately verify its
wrapper, filelist, LEF, Liberty, source, and report receipts before a job.

Focused pure checks: `python -m pytest -q tests/test_phase1_jobs.py
tests/test_phase1_service.py tests/test_phase2_asic_repair.py` passed 15 tests.
No Docker or HDL tool was run for this source-only change.
