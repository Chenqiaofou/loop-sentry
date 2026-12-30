# Acceptance

Checked offline on 2026-12-30 UTC from the repository root. The implementation, tests, examples and animations are unchanged.

## Test suite

```sh
python3 -B -m unittest discover -s tests -v
```

```text
test_event_cap_and_missing_file (test_sentry.SentryTests.test_event_cap_and_missing_file) ... ok
test_evidence_changed_or_progress_recorded (test_sentry.SentryTests.test_evidence_changed_or_progress_recorded) ... ok
test_failure_requires_same_error_and_call (test_sentry.SentryTests.test_failure_requires_same_error_and_call) ... ok
test_labels_only_appear_on_opt_in (test_sentry.SentryTests.test_labels_only_appear_on_opt_in) ... ok
test_one_short_and_at_threshold (test_sentry.SentryTests.test_one_short_and_at_threshold) ... ok
test_pattern_ranges_are_merged (test_sentry.SentryTests.test_pattern_ranges_are_merged) ... ok
test_poll_boundary (test_sentry.SentryTests.test_poll_boundary) ... ok
test_poll_count_survives_interleaving_and_progress (test_sentry.SentryTests.test_poll_count_survives_interleaving_and_progress) ... ok
test_poll_policy_cannot_be_changed_mid_task (test_sentry.SentryTests.test_poll_policy_cannot_be_changed_mid_task) ... ok
test_reject_bad_input_without_partial_report (test_sentry.SentryTests.test_reject_bad_input_without_partial_report) ... ok
test_repeated_write_errors_preserve_every_warning (test_sentry.SentryTests.test_repeated_write_errors_preserve_every_warning) ... ok
test_uncertain_write_never_needs_repetition (test_sentry.SentryTests.test_uncertain_write_never_needs_repetition) ... ok

----------------------------------------------------------------------
Ran 12 tests in 3.037s

OK
```

Exit status `0`.

## Recovery examples

Exit status `1` means the reviewer found an issue. The JSON reports omit call and result labels.

### A timed-out save remains unresolved after a failed lookup

```sh
python3 skills/loop-sentry/scripts/sentry.py --json skills/loop-sentry/examples/write.jsonl
```

```text
{"events": 2, "polls": 0, "findings": [{"code": "verify-write", "start": 1, "end": 1, "advice": "Verify state before any retry. Never replay blindly."}]}
```

Exit status `1`.

### Three polls fit the declared limit

```sh
python3 skills/loop-sentry/scripts/sentry.py --json skills/loop-sentry/examples/wait.jsonl
```

```text
{"events": 3, "polls": 3, "findings": []}
```

Exit status `0`.

### The fourth poll exceeds the limit

```sh
python3 skills/loop-sentry/scripts/sentry.py --json skills/loop-sentry/examples/over.jsonl
```

```text
{"events": 4, "polls": 4, "findings": [{"code": "poll-limit", "start": 4, "end": 4, "advice": "Stop polling. Check the deadline or escalate."}]}
```

Exit status `1`.

## Documentation checks

- Both READMEs link to both demand issues and three of the four projects listed in `MARKET.json`. The comparison uses the supplied evidence only.
- Both READMEs use the feature headings in `PROJECT.json` and reference separate dark and light SVGs for the overview and each feature.
- All 12 SVGs parsed as XML and contained CSS animation keyframes. The displayed Sentry commands and output matched fresh runs of the five checked-in examples. These checks did not exercise browser playback.
