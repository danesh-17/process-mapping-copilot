import json

import pytest

from process_copilot import guardrails as g
from process_copilot import render
from process_copilot._kit.llm import LLMError
from process_copilot.agent import Copilot
from process_copilot.analysis import analyze, classify
from process_copilot.evals import BadNarrative, InventsDurations, fixtures, run_evals
from process_copilot.models import ProcessMap, Step
from process_copilot.narrative import deterministic_redesign
from process_copilot.parse import duration_minutes, frequency, parse_notes
from process_copilot.reference import ReferenceLLM


def step(i=1, mins=10.0, traits=(), actor="A", per=1.0):
    return Step(id=i, actor=actor, system="Sys", action="Do it", minutes=mins, per_run=per, traits=list(traits))


def pm(steps, runs=10.0):
    return ProcessMap(name="P", owner="O", runs_per_month=runs, steps=steps)


@pytest.mark.parametrize("t,w,m", [("45 min", False, 45), ("1.5 hours", False, 90), ("2h", False, 120), ("2 days", True, 2880), ("1 day", False, 480), ("30m", False, 30)])
def test_duration_parsing(t, w, m):
    assert duration_minutes(t, w) == m


@pytest.mark.parametrize("t,v", [("8/month", 8), ("weekly", 4.3), ("daily", 21), ("20 per month", 20), ("monthly", 1)])
def test_frequency_parsing(t, v):
    assert frequency(t) == v


def test_missing_numbers_stay_none_and_raise_questions():
    p, issues = parse_notes("Process: X\n1. A | S | do | ? | repetitive\n2. A | S | do2 | 5 min | text_heavy")
    assert p.steps[0].minutes is None and p.steps[1].minutes == 5 and p.runs_per_month is None
    assert any("Step 1" in i for i in issues) and any("per month" in i for i in issues)


@pytest.mark.parametrize("traits,mode", [
    (["repetitive", "rules_based"], "automate"), (["repetitive"], "assist"), (["judgment"], "keep_human"), (["judgment", "text_heavy"], "assist"),
    (["approval", "repetitive", "rules_based"], "keep_human"), (["regulated", "repetitive", "rules_based", "text_heavy"], "keep_human"), (["waiting"], "streamline"),
    ([], "keep_human"), (["text_heavy", "repetitive", "relationship"], "assist")])
def test_fit_rules(traits, mode):
    assert classify(step(traits=traits))[0] == mode


def test_rule_only_automation_does_not_need_an_llm():
    assert "no LLM" in classify(step(traits=["repetitive", "rules_based"]))[1]
    assert "LLM" in classify(step(traits=["repetitive", "text_heavy"]))[1]


def test_hours_and_savings_arithmetic():
    a = analyze(pm([step(1, 60, ["repetitive", "rules_based"]), step(2, 30, ["judgment"])], runs=10))
    assert a.labor_hours_month == 15.0 and a.saved_hours_expected == 8.0 and a.saved_hours_low == 5.0 and a.saved_cost_expected == 440.0


def test_waiting_is_not_labour_and_per_run_multiplies():
    a = analyze(pm([step(1, 5, ["text_heavy", "repetitive"], per=20), step(2, 2880, ["waiting"])], runs=4))
    assert a.labor_hours_month == pytest.approx(5 * 20 * 4 / 60, abs=0.01) and a.wait_hours_per_run == 48


def test_assumptions_can_be_overridden():
    base = pm([step(1, 60, ["repetitive", "rules_based", "text_heavy"])], runs=20)
    assert analyze(base, automate_saving=0.5).saved_hours_expected == 10.0


def test_incomplete_notes_never_get_a_recommendation():
    r = Copilot(ReferenceLLM()).run(fixtures()["incomplete_interview"][0])
    assert r.status == "needs_more_info" and r.open_questions and "Step 1" in r.open_questions[0]


@pytest.mark.parametrize("name", sorted(fixtures()))
def test_every_example_matches_hand_computed_expectations(name):
    notes, exp = fixtures()[name]
    a = Copilot(ReferenceLLM()).run(notes).analysis
    assert a.verdict == exp["verdict"]
    if "modes" in exp:
        assert [s.mode for s in a.steps] == exp["modes"] and a.handoffs == exp["handoffs"]


def test_invented_duration_blocks_extraction():
    r = Copilot(InventsDurations()).run(fixtures()["weekly_campaign_report"][0])
    assert r.status == "needs_review" and r.analysis is None and any(f.code == "ungrounded_duration" for f in r.findings)


def test_invented_actor_blocked():
    notes = fixtures()["weekly_campaign_report"][0]
    p, _ = parse_notes(notes)
    p.steps[0].actor = "Robot Overlord"
    assert any(f.code == "invented_actor_or_system" for f in g.check_map(notes, p))


def test_bad_narrative_is_replaced_by_deterministic_one():
    r = Copilot(BadNarrative()).run(fixtures()["weekly_campaign_report"][0])
    assert r.narrative_source == "deterministic" and any(f.code == "narrative_replaced" for f in r.findings)
    assert [s.mode for s in r.redesign.steps] == [s.mode for s in r.analysis.steps]


def test_narrative_checks_catch_each_problem():
    notes, _ = fixtures()["credit_exception_review"]
    r = Copilot(ReferenceLLM()).run(notes)
    rd = r.redesign
    ok = rd.model_copy(deep=True)
    assert not g.check_redesign(ok, r.process, r.analysis)
    flipped = rd.model_copy(deep=True)
    flipped.steps[1].mode = "automate"
    assert any(f.code == "mode_changed" for f in g.check_redesign(flipped, r.process, r.analysis))
    inflated = rd.model_copy(update={"summary": "We will save 777 hours."})
    assert any(f.code == "ungrounded_number" for f in g.check_redesign(inflated, r.process, r.analysis))
    cheery = rd.model_copy(update={"summary": "This is a good candidate, guaranteed."})
    assert {"overclaim", "verdict_contradicted"} <= {f.code for f in g.check_redesign(cheery, r.process, r.analysis)}
    short = rd.model_copy(update={"steps": rd.steps[:-1]})
    assert any(f.code == "step_coverage" for f in g.check_redesign(short, r.process, r.analysis))


def test_llm_outage_returns_needs_review_not_a_guess():
    class Down:
        def structured(self, *a):
            raise LLMError("down")

    assert Copilot(Down()).run("anything").status == "needs_review"


def test_pii_in_notes_is_scrubbed_before_the_model():
    seen = []

    class Spy(ReferenceLLM):
        def structured(self, schema, system, user):
            seen.append(user)
            return super().structured(schema, system, user)

    Copilot(Spy()).run("Process: X\nOwner: jane@mail.example call 203-555-0187\n1. A | S | do | 5 min | repetitive")
    blob = " ".join(seen)
    assert "jane@mail.example" not in blob and "0187" not in blob


def test_report_renders_markdown_mermaid_and_html():
    r = Copilot(ReferenceLLM()).run(fixtures()["complaint_triage"][0])
    md, page = render.markdown(r), render.html_page(r)
    assert "```mermaid" in md and "flowchart LR" in md and "style S1" in md and "Open questions" not in md
    assert "<script" not in page and "http://" not in page and "Customer complaint handling" in page


def test_deterministic_redesign_is_self_consistent():
    notes, _ = fixtures()["price_sync_check"]
    r = Copilot(ReferenceLLM()).run(notes)
    assert not g.check_redesign(deterministic_redesign(r.process, r.analysis), r.process, r.analysis)


def test_report_json_roundtrips():
    r = Copilot(ReferenceLLM()).run(fixtures()["vendor_onboarding"][0])
    assert json.loads(r.model_dump_json())["analysis"]["verdict"] == "fix_process_first"


def test_eval_gate_passes():
    res = run_evals()
    assert res["passed"], res["summary"]
