"""CLI integration tests using only synthetic event data."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1] / "skills" / "loop-sentry"
SCRIPT = ROOT / "scripts" / "sentry.py"
A = dict(call="read.a", kind="read", status="ok", result="v1")
B = dict(A, call="read.b", result="v2")


def cli(*args, data=b""):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          cwd=ROOT, input=data, capture_output=True, timeout=5)


def encode(rows):
    return b"".join(json.dumps(row).encode() + b"\n" for row in rows)


class SentryTests(unittest.TestCase):
    def report(self, rows, code):
        proc = cli("--json", "-", data=encode(rows))
        self.assertEqual(proc.returncode, code, proc.stderr)
        self.assertEqual(proc.stderr, b"")
        return json.loads(proc.stdout)["findings"]

    def invalid(self, data):
        proc = cli("--json", "-", data=data)
        self.assertEqual(proc.returncode, 2)
        self.assertEqual(proc.stdout, b"")
        self.assertIn(b"error:", proc.stderr)
        self.assertNotIn(b"PRIVATE", proc.stderr)
        self.assertNotIn(b"Traceback", proc.stderr)
        return proc.stderr

    def test_pattern_ranges_are_merged(self):
        proc = cli("--json", "examples/patterns.jsonl")
        self.assertEqual(proc.returncode, 1)
        report = json.loads(proc.stdout)
        self.assertEqual(report["events"], 13)
        self.assertEqual([(f["code"], f["start"], f["end"]) for f in report["findings"]],
                         [("identical-failure", 1, 3), ("unchanged-read", 4, 7),
                          ("alternating", 8, 13)])

    def test_one_short_and_at_threshold(self):
        self.assertEqual(self.report([A, A], 0), [])
        self.assertEqual(self.report([A] * 3, 1)[0]["code"], "unchanged-read")
        self.assertEqual(self.report([A, B, A], 0), [])
        self.assertEqual(self.report([A, B] * 2, 1)[0]["code"], "alternating")

    def test_evidence_changed_or_progress_recorded(self):
        self.report([A, A, dict(A, result="new"), A], 0)
        self.report([A, B, A, dict(B, result="new")], 0)
        self.report([A, B, dict(A, progress=True), B, A, B], 0)
        self.report([A, A, dict(A, progress=True), A, A], 0)
        self.report([A, dict(A, result="new")] * 3, 0)
        self.report([A, A, dict(A, kind="write"), A, A], 0)

    def test_failure_requires_same_error_and_call(self):
        bad = dict(A, status="error")
        self.report([bad, bad, dict(bad, result="other"), bad, dict(bad, call="b")], 0)
        self.assertEqual(self.report([bad] * 5, 1)[0]["end"], 5)

    def test_poll_boundary(self):
        for name, code, count in [("wait", 0, 3), ("over", 1, 4)]:
            proc = cli("--json", f"examples/{name}.jsonl")
            self.assertEqual(proc.returncode, code)
            obj = json.loads(proc.stdout)
            self.assertEqual(obj["polls"], count)
            self.assertEqual([(x["code"], x["start"]) for x in obj["findings"]],
                             [] if not code else [("poll-limit", 4)])

    def test_poll_count_survives_interleaving_and_progress(self):
        a = dict(A, poll_limit=2)
        b = dict(B, poll_limit=3)
        rows = [a, b, dict(a, progress=True), b, a, b, a]
        findings = self.report(rows, 1)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["start"], 5)
        self.report([a, b, a, b], 0)

    def test_poll_policy_cannot_be_changed_mid_task(self):
        for limit in (True, 0, 1001, 2.5, None):
            self.invalid(encode([dict(A, poll_limit=limit)]))
        self.invalid(encode([dict(A, kind="write", poll_limit=2)]))
        self.invalid(encode([dict(A, poll_limit=1), dict(A, poll_limit=2)]))
        self.invalid(encode([dict(A, poll_limit=1), A]))
        self.report([dict(A, poll_limit=1000)], 0)

    def test_uncertain_write_never_needs_repetition(self):
        for status in ("error", "unknown"):
            write = dict(A, kind="write", status=status, progress=True)
            findings = self.report([write, B], 1)
            self.assertEqual([f["code"] for f in findings], ["verify-write"])
            self.assertIn("Verify state before any retry", findings[0]["advice"])
        self.report([dict(A, kind="write")] * 3, 0)

    def test_repeated_write_errors_preserve_every_warning(self):
        findings = self.report([dict(A, kind="write", status="error")] * 3, 1)
        self.assertEqual([f["code"] for f in findings],
                         ["verify-write"] * 3 + ["identical-failure"])

    def test_labels_only_appear_on_opt_in(self):
        data = encode([dict(A, call="PRIVATE")] * 3)
        for flags in ([], ["--json"]):
            proc = cli(*flags, "-", data=data)
            self.assertEqual(proc.returncode, 1)
            self.assertNotIn(b"PRIVATE", proc.stdout)
        self.assertIn(b"PRIVATE", cli("--trace", "-", data=data).stdout)

    def test_reject_bad_input_without_partial_report(self):
        for raw in (b"", b"\n", b"\xff", b"[]", b'{"PRIVATE":1,"PRIVATE":2}',
                    b" "*4097, encode([dict(A, progress=1)]), encode([dict(A, result="")]),
                    encode([dict(A, text="PRIVATE")]), encode([dict(A, status="unknown")]),
                    encode([dict(A, call="PRIVATE\n")]), encode([dict(A, kind="poll")])):
            self.invalid(raw)
        self.assertIn(b"line 4", self.invalid(encode([A]*3) + b"PRIVATE"))

    def test_event_cap_and_missing_file(self):
        self.assertEqual(self.report([dict(A, progress=True)] * 10000, 0), [])
        self.invalid(encode([A] * 10001))
        proc = cli("examples/absent.jsonl")
        self.assertEqual(proc.returncode, 2)
        self.assertIn(b"cannot read input", proc.stderr)


if __name__ == "__main__":
    unittest.main()
