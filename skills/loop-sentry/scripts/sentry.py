#!/usr/bin/env python3
"""Review one sanitized JSONL task history without executing any recorded calls."""

import argparse
import json
import re
import sys
from pathlib import Path


ADVICE = {
    "verify-write": "Verify state before any retry. Never replay blindly.",
    "poll-limit": "Stop polling. Check the deadline or escalate.",
    "identical-failure": "Stop repeating. Check the failed precondition.",
    "unchanged-read": "Summarize the evidence. Name the missing fact.",
    "alternating": "Break the cycle. Choose a different source.",
}
REQUIRED = {"call", "kind", "status", "result"}
LABEL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,47}")


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def parse(raw):
    try:
        obj = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
    except (ValueError, RecursionError):
        raise ValueError("expected UTF-8 JSON with unique fields") from None
    if not isinstance(obj, dict) or not REQUIRED <= obj.keys():
        raise ValueError("expected call, kind, status and result")
    if obj.keys() - REQUIRED - {"progress", "poll_limit"}:
        raise ValueError("unexpected field")
    for field in ("call", "result"):
        if not isinstance(obj[field], str) or not LABEL.fullmatch(obj[field]):
            raise ValueError(f"invalid {field} label")
    if obj["kind"] not in ("read", "write"):
        raise ValueError("kind must be read or write")
    statuses = ("ok", "error", "unknown") if obj["kind"] == "write" else ("ok", "error")
    if obj["status"] not in statuses:
        raise ValueError("invalid status for kind")
    if type(obj.get("progress", False)) is not bool:
        raise ValueError("progress must be boolean")
    if "poll_limit" in obj:
        limit = obj["poll_limit"]
        if obj["kind"] != "read" or type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("poll_limit requires a read and an integer from 1 to 1000")
    return obj


def events(stream):
    # A bounded read prevents a single malformed line consuming arbitrary memory.
    for number in range(1, 10002):
        raw = stream.readline(4097)
        if not raw:
            if number == 1:
                raise ValueError("empty trace")
            break
        if number > 10000:
            raise ValueError("trace exceeds 10000 events")
        if len(raw) > 4096:
            raise ValueError(f"line {number}: exceeds 4096 bytes")
        try:
            yield parse(raw)
        except ValueError as error:
            raise ValueError(f"line {number}: {error}") from None


def analyze(rows):
    findings = []
    budgets = {}
    counts = {}
    prev = older = None
    same = cycle = 0

    def flag(code, start, end):
        findings.append(dict(code=code, start=start, end=end, advice=ADVICE[code]))
        return findings[-1]

    for n, row in enumerate(rows, 1):
        call, kind, status = row["call"], row["kind"], row["status"]
        if kind == "write" and status != "ok":
            flag("verify-write", n, n)

        limit = row.get("poll_limit")
        if kind == "read" and budgets.setdefault(call, limit) != limit:
            raise ValueError(f"line {n}: inconsistent poll_limit for this read")
        if limit is not None:
            counts[call] = counts.get(call, 0) + 1
            if counts[call] == limit + 1:
                flag("poll-limit", n, n)

        # Waiting and explicit advances separate runs, but never clear a budget
        # or a verification warning. A successful write also separates runs.
        if limit is not None or row.get("progress") or (kind == "write" and status != "error"):
            prev = older = None
            same = cycle = 0
            continue

        key = (call, kind, status, row["result"])
        same = same + 1 if key == prev else 1
        if same == 3:
            code = "identical-failure" if status == "error" else "unchanged-read"
            run = flag(code, n - 2, n)
        elif same > 3:
            run["end"] = n

        # Count consecutive matches two steps apart, requiring distinct calls.
        if key == older and key[:2] != prev[:2]:
            cycle += 1
            if cycle == 2:
                pair = flag("alternating", n - 3, n)
            elif cycle > 2:
                pair["end"] = n
        else:
            cycle = 0
        older, prev = prev, key

    return dict(events=len(rows), polls=sum(counts.values()), findings=findings)


def display(report, trace):
    if trace:
        widths = [max(len(key), max(len(row[key]) for row in trace))
                  for key in ("call", "kind", "status", "result")]
        fmt = "{:<4}  " + "  ".join("{:<" + str(w) + "}" for w in widths) + "  {}"
        print(fmt.format("LINE", "CALL", "KIND", "STATUS", "RESULT", "[FLAGS]"))
        for n, row in enumerate(trace, 1):
            flags = []
            if "poll_limit" in row:
                flags.append(f'limit={row["poll_limit"]}')
            if row.get("progress"):
                flags.append("progress")
            print(fmt.format(n, row["call"], row["kind"], row["status"],
                             row["result"], " ".join(flags)).rstrip())
    items = report["findings"]
    print(f'events {report["events"]} | polls {report["polls"]} | findings {len(items)}')
    for item in items:
        span = str(item["start"])
        if item["end"] != item["start"]:
            span += f'-{item["end"]}'
        print(f'[{span}] {item["code"]}')
        print("  " + item["advice"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", help="UTF-8 JSONL file or - for stdin")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--json", action="store_true", help="emit a machine-readable report")
    output.add_argument("--trace", action="store_true", help="also display sanitized event labels")
    args = parser.parse_args()
    try:
        if args.file == "-":
            rows = list(events(sys.stdin.buffer))
        else:
            with Path(args.file).open("rb") as stream:
                rows = list(events(stream))
        report = analyze(rows)
    except (ValueError, OSError) as error:
        reason = "cannot read input" if isinstance(error, OSError) else str(error)
        print(f"error: {reason}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(report))
    else:
        display(report, rows if args.trace else None)
    return int(bool(report["findings"]))


if __name__ == "__main__":
    sys.exit(main())
