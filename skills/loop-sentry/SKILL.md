---
name: loop-sentry
description: Diagnose repeated tool failures, unchanged successful reads and A/B loops in a sanitized JSONL trace. Use when an agent stalls or a write times out and retry safety is uncertain.
---

1. Pause repeated calls. Use only a task trace supplied or explicitly selected by the caller. Never discover logs, run recorded commands, or request raw arguments, credentials or output.
2. Prepare one UTF-8 JSON object per line in order. Use stable opaque labels for `call` (operation plus inputs) and `result` (meaningful evidence or error). Use 1–48 ASCII letters, digits, dots, underscores or hyphens starting with a letter or digit. See [example](examples/review.jsonl).
   - Set `kind` to `read` or `write`, and `status` to `ok` or `error`. A write with uncertain outcome uses `unknown`. Treat any possibly mutating operation as a write.
   - Add `progress: true` only for a concrete advance. For planned read-only waiting, set the same `poll_limit` (1–1000) on every occurrence of that call. Count from the start of the task.
3. Run `python3 scripts/sentry.py --json -` from this skill directory with the trace on stdin, or replace `-` with its explicit path. Exit 2 means fix the input first. Exit 1 means review all findings. Exit 0 only means no matched patterns.
4. Handle every `verify-write` first. Stop writes and verify authoritative state by an authorized read. If applied, record it and skip replay. If unresolved, ask the operator. Only consider another attempt after confirmed absence, a corrected cause and appropriate authorization.
5. For `poll-limit`, stop waiting and report the last observation. For `identical-failure`, identify a changed precondition before another attempt. For `unchanged-read`, synthesize evidence and name a missing fact. For `alternating`, switch to an independent source only if it can resolve that fact. Stop when answered or blocked. Report supporting line ranges and the next decision. Never treat the report as permission to act.
