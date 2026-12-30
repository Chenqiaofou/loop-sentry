"""Run with python3 /skill/scripts/followshot.py docs/film.py using followshot 0.2.2."""
from pathlib import Path
import subprocess
import sys

from followshot import Film

DOCS = Path(__file__).resolve().parent
SKILL = DOCS.parent / "skills" / "loop-sentry"


def capture(name, trace=False):
    args = ["scripts/sentry.py"] + (["--trace"] if trace else []) + [f"examples/{name}.jsonl"]
    p = subprocess.run([sys.executable, *args], cwd=SKILL, capture_output=True, text=True)
    if p.returncode != (0 if name == "wait" else 1) or p.stderr:
        raise RuntimeError(f"Check {name}: {p.stderr or p.stdout}")
    return "python3 " + " ".join(args), p.stdout.splitlines()


def output(term, rows):
    for i, line in enumerate(rows):
        color = "ink"
        if line.startswith("["):
            color = "amber" if "verify" not in line else "red"
        elif line.startswith("events"):
            color = "green" if line.endswith(" 0") else "blue"
        elif line.startswith("LINE"):
            color = "dim"
        term.print([(line, color)], delay=i * .12)


def make(zh):
    def tr(en, cn):
        return cn if zh else en

    def scene(label, height, size):
        f = Film("Loop Sentry", label, accent=("#146E65", "#3ACAB9"),
                 logo="pause", lang="zh-CN" if zh else "en")
        return f, f.terminal(0, 0, 718, height, "loop-sentry", size=size, prompt="$")

    base = DOCS / "zh-CN" if zh else DOCS
    f, t = scene(tr("From a trace to a recovery plan", "从调用记录到恢复方案"), 440, 17)
    t.print([("$ ", "green"), "cd skills/loop-sentry"])
    cmd, rows = capture("review", True)
    f.page(tr("Review one task.", "查看单次任务记录"))
    f.run(t, cmd, look=False, speed=.042)
    output(t, rows[:6])
    f.wait(2.6)
    f.page(tr("Three reads. Same page.", "三次读取，结果相同"))

    output(t, rows[6:8])
    f.wait(3.3)
    f.page(tr("Did the write land?", "写入是否生效？先核实"))

    output(t, rows[8:])
    f.wait(3.7)
    f.save(base / "demo", alt=tr("Review repeated reads and a timed-out write", "排查重复读取与写入超时"))

    f, t = scene(tr("Three ways a task can stall", "识别三种停滞模式"), 400, 18)
    cmd, rows = capture("patterns")
    t.print([("$ ", "green"), "wc -l examples/patterns.jsonl"])
    n = len((SKILL / "examples/patterns.jsonl").read_bytes().splitlines())
    t.print(f"{n} examples/patterns.jsonl")
    f.page(tr("Check the failed precondition.", "相同错误，先查前提条件"))
    f.run(t, cmd, look=False, speed=.038)
    output(t, rows[:3])
    f.wait(2.3)
    f.page(tr("Summarize unchanged results.", "结果不变，归纳已有证据"))

    output(t, rows[3:5])
    f.wait(2.9)
    f.page(tr("Break the A/B cycle.", "打破交替循环"))

    output(t, rows[5:])
    f.wait(3.2)
    f.save(base / "features/patterns/demo", alt=tr("Locate three patterns by line range", "按行号定位三种停滞模式"))

    f, t = scene(tr("When to pause before retrying", "判断何时暂停重试"), 450, 16)
    cmd, rows = capture("wait", True)
    t.print([("$ ", "green"), cmd])
    output(t, rows[:1])
    for row in rows[1:-1]:
        t.print(row)
    f.page(tr("Three checks fit the limit.", "三次轮询，未超上限"))

    output(t, rows[-1:])
    f.wait(2.6)
    f.page(tr("Stop at the first overrun.", "第四次超限，停止轮询"))
    cmd, rows = capture("over")
    f.run(t, cmd, look=False, speed=.035)
    output(t, rows)
    f.wait(2.3)
    f.page(tr("Verify before any retry.", "写入超时，重试前先核实"))
    cmd, rows = capture("write")
    f.run(t, cmd, look=False, speed=.035)
    output(t, rows)
    f.wait(3.1)
    f.save(base / "features/retry/demo", alt=tr("Check a poll limit and verify a write", "检查轮询上限与写入状态"))


for chinese in (False, True):
    make(chinese)
