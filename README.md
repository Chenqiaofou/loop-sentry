<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/demo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/demo-light.svg">
  <img alt="Loop Sentry overview" src="docs/demo-light.svg">
</picture>

# Loop Sentry

A write can time out after the service has already applied it. Loop Sentry is a portable Agent Skill that reviews a sanitized trace offline. It flags even a single write that needs verification and checks whether follow-up reads exceeded their polling budgets. It never executes recorded calls.

## When to use Loop Sentry

[Microsoft Agent Framework issue 9204](https://github.com/microsoft/agent-framework/issues/9204) describes how retrying a non-idempotent MCP tool after a lost response can duplicate its effects. Before deciding whether to retry, use Loop Sentry to locate the uncertain write and see which reads went over budget. Stable labels stand in for arguments and results. Both the default and JSON reports omit those labels.

[loopstop](https://github.com/Ayubjon/loopstop) covers offline trajectory analysis and runtime loop detection. [agentloop](https://github.com/thisbejim/agentloop) checks recorded traces offline in CI and acknowledges legitimate polls and retries. [agent-crash-test](https://github.com/pavloparaschakis/agent-crash-test) uses chaos and contract tests to detect duplicate effects. Loop Sentry focuses on reviewing one incident before another write, pairing a verification decision with a stopping rule for reads. This comparison draws on public descriptions and README material only. Features may overlap.

## Install and invoke

The skill lives in `skills/loop-sentry`. Its metadata and workflow are in `skills/loop-sentry/SKILL.md`. The CLI accepts a UTF-8 JSONL trace and never discovers logs, runs recorded commands, or requests raw arguments, credentials, or output.

From the repository root, review a checked-in example with:

```sh
python3 skills/loop-sentry/scripts/sentry.py --trace skills/loop-sentry/examples/review.jsonl
```

From the skill directory, pass a selected trace on standard input as described by the skill:

```sh
cd skills/loop-sentry
python3 scripts/sentry.py --json - < examples/review.jsonl
```

The default output gives a compact table when `--trace` is selected and always prints the finding ranges and advice. `--json` emits a machine-readable report without event labels. Exit status `0` means no findings, `1` means findings were reported, and `2` means the input could not be read or failed validation.

Each JSONL line needs `call`, `kind`, `status`, and `result`. `call` and `result` are stable opaque labels. `kind` is `read` or `write`. Reads use `ok` or `error`, while writes may also use `unknown` when the outcome is uncertain. Add `progress: true` only for a concrete advance. A read may carry `poll_limit` from 1 to 1000, and every occurrence of that call must keep the same limit. Polls are counted per call even when other calls are interleaved.

## Locate stalled calls

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/features/patterns/demo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/features/patterns/demo-light.svg">
  <img alt="Locate stalled calls" src="docs/features/patterns/demo-light.svg">
</picture>

Three consecutive identical errors produce `identical-failure`. Three consecutive identical successful reads produce `unchanged-read`. A repeated A/B sequence with distinct calls produces `alternating`. Reports use one-based input line ranges and merge a finding while its pattern continues. A progress marker or a changed result separates pattern runs.

Try the complete pattern example with:

```sh
cd skills/loop-sentry
python3 scripts/sentry.py --trace examples/patterns.jsonl
```

## Decide when to stop

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/features/retry/demo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/features/retry/demo-light.svg">
  <img alt="Decide when to stop" src="docs/features/retry/demo-light.svg">
</picture>

Handle each `verify-write` first. Every write with `error` or `unknown` triggers one. In `write.jsonl`, saving a draft times out on line 1 and listing drafts fails on line 2. That failed lookup leaves the save unresolved. Pause writes and use an authorized read to check the authoritative record.

- If the draft exists as intended, record the outcome and skip replay.
- If the outcome remains unclear, keep writes paused and ask the operator.
- If absence is confirmed, correct the cause and check authorization before considering another attempt.

Each `call` with a `poll_limit` has one budget for the whole task. Interleaved calls, changed results and progress markers never reset it. With a limit of three, all three checks in `wait.jsonl` fit the budget. Line 4 of `over.jsonl` triggers `poll-limit` on the first overrun. Stop at the budget and report the last observation. The reviewer can flag an overrun only after it appears in the trace.

The checked-in examples cover a poll at its limit, an over-limit poll, and an uncertain write:

```sh
cd skills/loop-sentry
python3 scripts/sentry.py --json examples/wait.jsonl
python3 scripts/sentry.py --json examples/over.jsonl
python3 scripts/sentry.py --json examples/write.jsonl
```

## Input safety and limits

The trace is expected to be sanitized before review. Labels are deliberately restricted to short ASCII tokens. The parser rejects duplicate or unknown fields, invalid statuses, inconsistent poll limits, empty input, lines over 4096 bytes, and traces over 10,000 events. `--trace` displays the labels supplied by the caller, so use it only when those labels are safe to show.

Loop Sentry is a bounded heuristic. It matches exact labels and ordering, so it cannot understand intent, infer a missing precondition, measure wall-clock deadlines, or decide whether a write actually landed. It does not access a service, network, filesystem logs, credentials, or tool output beyond the trace supplied to it. A finding is evidence for an operator's next decision and is never permission to retry.

[agent-failure-loop-breaker](https://github.com/g-shevchenko/agent-failure-loop-breaker) focuses on repeated failed code fixes and red-first proof; Loop Sentry reviews sanitized tool-event traces and flags an uncertain write before replay. This comparison is based on public descriptions, not a claim of exclusivity.

## Context and references

For an example of repeated calls without progress, see [OpenCode issue 56825](https://github.com/anomalyco/opencode/issues/56825). See also [IronClaw issue 2240](https://github.com/nearai/ironclaw/issues/2240). The package layout and metadata follow the [Agent Skills specification](https://agentskills.io/specification).

## Development

Run the test suite with:

```sh
python3 -B -m unittest discover -s tests -v
```

The checked-in tests use synthetic traces and do not contact external services.
