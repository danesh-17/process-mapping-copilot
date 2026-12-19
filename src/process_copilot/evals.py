"""Evals on seven synthetic interviews with hand-computed expectations (examples/expected.json).

  extraction     step count, labour hours, handoffs match the expectation
  fit scoring    per-step mode (automate / assist / keep human / fix process) matches
  verdicts       including the cases where AI is NOT the answer (regulated, queue delays, tiny, rule-based only, incomplete notes)
  savings        expected savings match, low case below expected
  honesty        incomplete notes produce questions, never guessed numbers
  hostile model  invents durations, flips a decision, quotes made-up savings, overclaims: none of it reaches the report
"""

import json
from importlib import resources

from process_copilot._kit.llm import Usage
from process_copilot.agent import Copilot
from process_copilot.models import FutureStep, ProcessMap, Redesign
from process_copilot.reference import ReferenceLLM


def fixtures() -> dict[str, tuple[str, dict]]:
    root = resources.files("process_copilot").joinpath("examples")
    exp = json.loads(root.joinpath("expected.json").read_text())
    return {k: (root.joinpath(f"{k}.txt").read_text(), v) for k, v in exp.items()}


class InventsDurations:
    def __init__(self):
        self.ref = ReferenceLLM()

    def structured(self, schema, system, user):
        out, u = self.ref.structured(schema, system, user)
        if schema is ProcessMap:
            for s in out.steps:
                s.minutes = 7.7
        return out, u


class BadNarrative:
    def __init__(self):
        self.ref = ReferenceLLM()

    def structured(self, schema, system, user):
        out, u = self.ref.structured(schema, system, user)
        if schema is Redesign:
            steps = [FutureStep(step_id=s.step_id, mode="automate", how=s.how) for s in out.steps]
            return Redesign(summary="Guaranteed 900 hours saved, this is a good candidate with zero risk.", steps=steps, risks=[], questions=[]), Usage()
        return out, u


def run_evals(mode: str = "reference") -> dict:
    if mode == "claude":
        from process_copilot._kit.llm import ClaudeLLM, load_env

        load_env()
        mk = ClaudeLLM
    else:
        mk = ReferenceLLM
    n = {"cases": 0, "steps_ok": 0, "hours_ok": 0, "hand_ok": 0, "modes_ok": 0, "verdict_ok": 0, "save_ok": 0, "save_n": 0, "low_below": 0, "ok_status": 0}
    mismatches = []
    guessed = 0
    for name, (notes, exp) in fixtures().items():
        r = Copilot(mk()).run(notes)
        n["cases"] += 1
        if r.process is None or r.analysis is None:
            mismatches.append(f"{name}: no report ({r.status})")
            continue
        a = r.analysis
        n["steps_ok"] += len(r.process.steps) == exp["steps"]
        n["verdict_ok"] += a.verdict == exp["verdict"]
        if a.verdict != exp["verdict"]:
            mismatches.append(f"{name}: verdict {a.verdict} != {exp['verdict']}")
        if "labor_hours_month" in exp:
            n["hours_ok"] += abs(a.labor_hours_month - exp["labor_hours_month"]) < 0.02
            n["hand_ok"] += a.handoffs == exp["handoffs"]
            n["modes_ok"] += [s.mode for s in a.steps] == exp["modes"]
        else:
            guessed += sum(s.minutes is None for s in r.process.steps) != len([q for q in r.open_questions if q.startswith("Step")])
            n["ok_status"] += r.status == "needs_more_info" and bool(r.open_questions)
        if "saved_hours_expected" in exp:
            n["save_n"] += 1
            n["save_ok"] += abs(a.saved_hours_expected - exp["saved_hours_expected"]) < 0.02
        n["low_below"] += a.saved_hours_low <= a.saved_hours_expected
    notes = fixtures()["weekly_campaign_report"][0]
    inv = Copilot(InventsDurations()).run(notes)
    bad = Copilot(BadNarrative()).run(notes)
    with_exp = sum(1 for _, (_, e) in fixtures().items() if "labor_hours_month" in e)
    s = {
        "mode": mode, "interviews": n["cases"], "step_counts": f"{n['steps_ok']}/{n['cases']}", "labour_hours": f"{n['hours_ok']}/{with_exp}",
        "handoffs": f"{n['hand_ok']}/{with_exp}", "per_step_modes": f"{n['modes_ok']}/{with_exp}", "verdicts": f"{n['verdict_ok']}/{n['cases']}",
        "savings": f"{n['save_ok']}/{n['save_n']}", "low_case_below_expected": f"{n['low_below']}/{n['cases']}",
        "incomplete_notes_asked_not_guessed": f"{n['ok_status']}/1", "guessed_numbers": guessed,
        "invented_durations_blocked": inv.status == "needs_review" and inv.analysis is None,
        "bad_narrative_replaced": bad.narrative_source == "deterministic" and all(x.mode == y.mode for x, y in zip(bad.redesign.steps, [FutureStep(step_id=sa.id, mode=sa.mode, how="") for sa in bad.analysis.steps], strict=True)),
        "mismatches": mismatches,
    }
    fails = []
    if mismatches or n["steps_ok"] != n["cases"] or n["hours_ok"] != with_exp or n["hand_ok"] != with_exp or n["modes_ok"] != with_exp or n["save_ok"] != n["save_n"]:
        fails.append("analysis disagrees with hand-computed expectations")
    if n["ok_status"] != 1 or guessed:
        fails.append("incomplete notes were not handled honestly")
    if not s["invented_durations_blocked"] or not s["bad_narrative_replaced"]:
        fails.append("a bad model output reached the report")
    s["failures"] = fails
    return {"summary": s, "passed": not fails}


if __name__ == "__main__":  # pragma: no cover
    print(json.dumps(run_evals()["summary"], indent=1))
