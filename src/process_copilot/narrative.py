"""Deterministic future-state narrative. Used by the offline reference model AND as the fallback when a model's narrative fails checks."""

from process_copilot.models import Analysis, FutureStep, ProcessMap, Redesign

VERDICT_TEXT = {
    "good_candidate": "This is a good candidate for AI assistance.",
    "partial_candidate": "This is a partial candidate: automate the biggest step first and measure.",
    "simple_automation_not_ai": "This is worth fixing, but a script or workflow tool is enough. An LLM would add cost and risk.",
    "fix_process_first": "Fix the process before adding AI: most of the elapsed time is waiting.",
    "not_a_fit": "AI is not the right answer here: the effort sits in regulated or judgment work.",
    "low_value": "Not worth building anything: the process uses too little time.",
    "needs_more_info": "More information is needed before any recommendation is honest.",
}


def deterministic_redesign(p: ProcessMap, a: Analysis) -> Redesign:
    by_id = {s.id: s for s in p.steps}
    steps = []
    for sa in a.steps:
        s = by_id[sa.id]
        how = {"automate": f"Automate with {sa.technique}. Check the output before it is used.",
               "assist": f"{sa.technique}. A person reviews every output.",
               "keep_human": "Keep with the current owner." if sa.technique == "none" else sa.technique,
               "streamline": "Shorten the queue: simplify the approval path, set a time limit and send automatic reminders."}[sa.mode]
        steps.append(FutureStep(step_id=sa.id, mode=sa.mode, how=f"{s.action}: {how}"))
    summary = (f"{VERDICT_TEXT[a.verdict]} {p.name} takes about {a.labor_hours_month:g} labour hours per month. "
               f"Expected saving is {a.saved_hours_expected:g} hours per month (low case {a.saved_hours_low:g}), about ${a.saved_cost_expected:,.0f}, "
               "based on the stated assumptions and interview estimates.")
    risks = ["Durations come from interviews, not measured logs. Validate them first."]
    if any(c.startswith(("PII", "audit")) for sa in a.steps for c in sa.controls):
        risks.append("Steps touching personal or regulated data need access controls and an audit trail.")
    questions = ["Which single step would the team be happiest never to do again?"]
    if a.handoffs >= 3:
        questions.append(f"Can any of the {a.handoffs} handoffs be removed?")
    return Redesign(summary=summary, steps=steps, risks=risks, questions=questions)
