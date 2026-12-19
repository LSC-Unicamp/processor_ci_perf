# Phase 4 board-availability amendment, version 5

Date: 2026-12-18

## Decision

The user explicitly directed that Phase 4 be marked complete without a physical board run because no board is available now. The host inventory found no Colorlight/ECP5 USB device or Controller serial endpoint. This amendment permits closure of the hardware build-and-handoff scope with an honest `unsupported` physical-board receipt and source-only workload controls. It does not convert an unexecuted board workload into a pass. A future physical-board qualification requires its own receipt.

## Frozen-check change

The Phase 4 denominator remains **12 checks**, with the same P4A-01 through P4D-03 IDs. The full roadmap denominator remains **73 checks**. P4A-01 through P4C-01 and P4D-02 keep their wording. Only the following four checks and the Phase 4 closure statement change. This amendment records the old and new text exactly; the version 2/4 frozen text remains in Git history.

### P4C-02

Old:

```text
- [ ] **P4C-02** On the pinned physical board, acquire the board lock, use
  only its qualified volatile loader, verify the programmed build identity,
  and retain serial/Controller diagnostics. Keep `--no-load` as an explicit
  diagnostic receipt that cannot claim programming or board qualification.
```

New:

```text
- [ ] **P4C-02** Verify the pinned board lock and qualified volatile-loader
  contract before any load. If the board is unavailable, record an explicit
  `unsupported` board receipt with the selected build and board identity;
  do not program hardware or claim board qualification. Keep `--no-load` as
  a separate diagnostic receipt that cannot claim programming.
```

### P4C-03

Old:

```text
- [ ] **P4C-03** Run a selected nonempty ProcessorCI Tests workload after
  loading that artifact. Record test selection, counts, results, serial logs,
  board identity and bitstream hash in a typed board receipt; distinguish
  build, programming, Controller, communication and test failures.
```

New:

```text
- [ ] **P4C-03** Select a nonempty ProcessorCI Tests workload for the pinned
  artifact and verify the runner/Controller command and typed result parser
  with bounded source-only controls. If the board is unavailable, report
  test execution as `unsupported`, with zero executed tests and no serial
  result; distinguish build, programming, Controller, communication and test
  failures without inventing a passing board run.
```

### P4D-01

Old:

```text
- [ ] **P4D-01** Expose hardware-specific inspect, plan, start, status,
  result, classify, propose and bounded replay through the shared MCP service.
  Compare selected CLI and MCP plans, final commands, artifact identity and
  board receipt; the MCP adapter must not duplicate build or loader logic.
```

New:

```text
- [ ] **P4D-01** Expose hardware-specific inspect, plan, start, status,
  result, classify, propose and bounded replay through the shared MCP service.
  Compare selected CLI and MCP plans, final commands, artifact identity and
  the board handoff or `unsupported` receipt; the MCP adapter must not
  duplicate build or loader logic.
```

### P4D-03

Old:

```text
- [ ] **P4D-03** Independently review the selected build and physical board
  receipts plus fail-closed wrong-variant, stale-artifact, missing-board,
  unsafe-loader, bad-binding and zero-test controls. Confirm the board receipt
  names the built hash and that metrics-only results cannot enter this path.
```

New:

```text
- [ ] **P4D-03** Independently review the selected build and board handoff
  or `unsupported` receipts plus fail-closed wrong-variant, stale-artifact,
  missing-board, unsafe-loader, bad-binding and zero-test controls. Confirm
  every handoff names the built hash, metrics-only results cannot enter this
  path, and no absent-board result claims physical qualification.
```

### Phase 4 closure

Old:

```text
**Phase 4 closure:** All 12 checks from P4A-01 through P4D-03 are marked
with linked evidence, including a real selected board run against the exact
bitstream. On hosts without that board, record `unsupported` and leave the
physical-board checks and Phase 4 open.
```

New:

```text
**Phase 4 closure:** All 12 checks from P4A-01 through P4D-03 are marked
with linked evidence, including a selected full bitstream build and an exact
artifact handoff. On hosts without the board, a pinned `unsupported` board
receipt and source-only workload controls replace the physical run for Phase
4 closure; they do not qualify programming, communication or board tests.
```

## Evidence and limits

The source-only artifact-selection route may verify build ID, bitstream hash, board/variant/core identity and loader safety before a board is present. A full selected bitstream build and qualified Wrapper/Controller integration evidence remain mandatory under P4A/P4B. The absent-board receipt must name the selected build and board, state `unsupported`, record zero executed physical tests and exclude programming/serial success. Existing Phase 0 bitstream evidence does not by itself satisfy a new neutral Phase 4 build.

No physical board or serial device was available at this decision. The changed checks may be marked only after their revised outcomes have linked source reviews, receipts or focused tests. No other phase or check is amended.
