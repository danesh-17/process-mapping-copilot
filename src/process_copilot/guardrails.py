"""Checks on model output. Extraction must be traceable to the notes; the narrative may not change decisions or invent numbers."""

import re

from process_copilot.models import Analysis, Finding, ProcessMap, Redesign

NUM = re.compile(r"\d+(?:,\d{3})*(?:\.\d+)?")
FREQ = ("daily", "weekly", "biweekly", "monthly", "quarterly", "yearly", "annually")
OVERCLAIM = re.compile(r"guarantee|will definitely|zero risk|no risk|100%|eliminate(s|d)? all|replace(s)? (the )?(whole )?team", re.I)


def _nums(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUM.findall(text)}


def check_map(notes: str, p: ProcessMap) -> list[Finding]:
    out: list[Finding] = []
    nums, low = _nums(notes), notes.lower()

    def block(code, detail):
        out.append(Finding(severity="block", code=code, detail=detail))

    if [s.id for s in p.steps] != list(range(1, len(p.steps) + 1)):
        block("step_ids", "steps must be numbered 1..n in order")
    for s in p.steps:
        if s.actor.lower() not in low or s.system.lower() not in low:
            block("invented_actor_or_system", f"step {s.id}: '{s.actor}' / '{s.system}' not found in the notes")
        if s.minutes is None:
            continue
        if not 0 < s.minutes <= 14 * 1440:
            block("implausible_duration", f"step {s.id}: {s.minutes} minutes")
        elif not any(abs(s.minutes / d - n) < 0.01 for d in (1, 60, 480, 1440) for n in nums):
            block("ungrounded_duration", f"step {s.id}: {s.minutes:g} minutes does not match any number in the notes")
        if not 0 < s.per_run <= 5000:
            block("implausible_per_run", f"step {s.id}: x{s.per_run}")
    r = p.runs_per_month
    if r is not None:
        if not 0 < r <= 5000:
            block("implausible_frequency", f"{r} runs per month")
        elif r not in nums and not any(w in low for w in FREQ):
            block("ungrounded_frequency", f"{r} runs per month is not in the notes")
    return out


def _allowed(p: ProcessMap, a: Analysis) -> set[float]:
    vals = {a.labor_hours_month, a.wait_hours_per_run, a.wait_share_of_cycle * 100, a.handoffs, len(a.systems), a.manual_copy_steps, a.saved_hours_expected,
            a.saved_hours_low, a.saved_cost_expected, len(p.steps), p.runs_per_month or 0}
    vals |= {float(s.id) for s in p.steps} | {s.minutes for s in p.steps if s.minutes} | {s.per_run for s in p.steps}
    vals |= {v * 100 if v < 1.5 else v for v in a.assumptions.values() if isinstance(v, int | float)} | {v for v in a.assumptions.values() if isinstance(v, int | float)}
    vals |= {sa.labor_min_month / 60 for sa in a.steps} | {sa.saved_min_month_expected / 60 for sa in a.steps}
    return vals


def check_redesign(r: Redesign, p: ProcessMap, a: Analysis) -> list[Finding]:
    out: list[Finding] = []

    def block(code, detail):
        out.append(Finding(severity="block", code=code, detail=detail))

    want = {sa.id: sa.mode for sa in a.steps}
    got = {s.step_id: s.mode for s in r.steps}
    if set(got) != set(want) or len(got) != len(r.steps):
        block("step_coverage", "the redesign must cover each analysed step exactly once")
    for i, m in got.items():
        if i in want and want[i] != m:
            block("mode_changed", f"step {i}: analysis says {want[i]}, narrative says {m}")
    text = " ".join([r.summary, *[s.how for s in r.steps], *r.risks, *r.questions])
    allowed = _allowed(p, a)
    for n in sorted(_nums(text)):
        if not any(abs(n - v) < 0.06 or round(n) == round(v) and abs(n - v) < 0.51 for v in allowed):
            block("ungrounded_number", f"{n:g} is not a number from the analysis")
    if OVERCLAIM.search(text):
        block("overclaim", f"'{OVERCLAIM.search(text).group(0)}' is not supported by the evidence")
    if a.verdict not in ("good_candidate", "partial_candidate", "simple_automation_not_ai") and re.search(r"good candidate|ready to automate", r.summary, re.I):
        block("verdict_contradicted", f"the verdict is {a.verdict}")
    return out
