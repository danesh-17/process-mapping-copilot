"""All numbers and the verdict come from here. Plain arithmetic and rules, fully inspectable, never from the model."""

from process_copilot.models import Analysis, ProcessMap, Step, StepAnalysis

POS = {"repetitive": 2, "rules_based": 2, "text_heavy": 2, "manual_copy": 2, "lookup": 1}
DEFAULTS = {"automate_saving": 0.8, "assist_saving": 0.4, "low_automate_saving": 0.5, "low_assist_saving": 0.2, "hourly_cost_usd": 55.0,
            "low_value_hours": 4.0, "good_saved_hours": 10.0, "min_share": 0.4, "wait_share_fix": 0.5, "not_fit_share": 0.7, "regulated_share": 0.5,
            "max_unknown_share": 0.25}


def classify(s: Step) -> tuple[str, str, str, list[str]]:
    """-> (mode, technique, why, controls)"""
    t = set(s.traits)
    pos = sum(POS.get(x, 0) for x in t)
    controls = ["PII handling and access controls"] if "sensitive_data" in t else []
    if "waiting" in t:
        return "streamline", "process change", "waiting time is a queue or approval delay; AI does not shorten it", controls
    if "regulated" in t or "approval" in t:
        return "keep_human", "none", "approval or regulated decision stays with a person (AI may prepare evidence only)", controls + ["audit trail"]
    if ("judgment" in t or "relationship" in t) and pos < 2:
        return "keep_human", "none", "needs human judgment and nothing here is repetitive or rules-based", controls
    if "judgment" in t or "relationship" in t:
        return "assist", "LLM drafts, human decides", "repeatable prep work, but a person owns the judgment or customer relationship", controls + ["human review"]
    if pos >= 4:
        tech = "LLM with validation" if "text_heavy" in t else "script or workflow tool (no LLM needed)"
        return "automate", tech, f"repetitive and rule-like (score {pos})", controls + ["output checks"]
    if pos >= 1:
        return "assist", "LLM or tool assists, human confirms", f"partly repeatable (score {pos})", controls + ["human review"]
    return "keep_human", "none", "no repeatable pattern", controls


def analyze(p: ProcessMap, **over) -> Analysis:
    a = {**DEFAULTS, **over}
    runs = p.runs_per_month or 0.0
    known = [s for s in p.steps if s.minutes is not None]
    steps_out, labor_run, wait_run, saved, saved_low = [], 0.0, 0.0, 0.0, 0.0
    labor_by_mode: dict[str, float] = {}
    regulated_min = 0.0
    for s in known:
        mode, tech, why, controls = classify(s)
        total = s.minutes * s.per_run
        if "waiting" in s.traits:
            wait_run += total
            lab = 0.0
        else:
            lab = total
            labor_run += lab
            labor_by_mode[mode] = labor_by_mode.get(mode, 0) + lab
            if "regulated" in s.traits:
                regulated_min += lab
        sv = lab * (a["automate_saving"] if mode == "automate" else a["assist_saving"] if mode == "assist" else 0)
        sl = lab * (a["low_automate_saving"] if mode == "automate" else a["low_assist_saving"] if mode == "assist" else 0)
        saved += sv * runs
        saved_low += sl * runs
        steps_out.append(StepAnalysis(id=s.id, mode=mode, technique=tech, why=why, labor_min_month=round(lab * runs, 1),
                                      saved_min_month_expected=round(sv * runs, 1), saved_min_month_low=round(sl * runs, 1), controls=controls))
    hours = labor_run * runs / 60
    handoffs = sum(1 for x, y in zip(p.steps, p.steps[1:], strict=False) if x.actor.lower() != y.actor.lower())
    cycle = labor_run + wait_run
    wait_share = wait_run / cycle if cycle else 0.0
    saved_h, saved_low_h = saved / 60, saved_low / 60
    share = lambda m: (labor_by_mode.get(m, 0) / labor_run) if labor_run else 0.0  # noqa: E731
    helped = share("automate") + share("assist")
    unknown_share = (len(p.steps) - len(known)) / len(p.steps) if p.steps else 1.0
    llm_useful = any(sa.mode in ("automate", "assist") and "text_heavy" in next(x for x in known if x.id == sa.id).traits for sa in steps_out)
    if not p.steps or not runs or unknown_share > a["max_unknown_share"]:
        verdict, why = "needs_more_info", "durations or frequency are missing for too many steps to estimate anything honestly"
    elif hours < a["low_value_hours"]:
        verdict, why = "low_value", f"only {hours:.1f} labour hours per month; not worth building or governing anything"
    elif regulated_min / labor_run >= a["regulated_share"] or share("keep_human") >= a["not_fit_share"]:
        verdict, why = "not_a_fit", "most of the effort is regulated or judgment work that should stay with people"
    elif wait_share >= a["wait_share_fix"]:
        verdict, why = "fix_process_first", f"{wait_share * 100:.0f}% of elapsed time is waiting in queues; simplify approvals and handoffs before adding AI"
    elif saved_h >= a["low_value_hours"] and not llm_useful and helped >= a["min_share"]:
        verdict, why = "simple_automation_not_ai", "the savings are real but the work is rule-based; a script or workflow tool is cheaper and safer than an LLM"
    elif saved_h >= a["good_saved_hours"] and helped >= a["min_share"]:
        verdict, why = "good_candidate", f"about {saved_h:.0f} hours per month could be saved, mostly from repeatable steps"
    else:
        verdict, why = "partial_candidate", "some steps are worth automating, but the total saving is modest; start with the single biggest step"
    return Analysis(
        labor_hours_month=round(hours, 2), wait_hours_per_run=round(wait_run / 60, 2), wait_share_of_cycle=round(wait_share, 3), handoffs=handoffs,
        systems=sorted({s.system for s in p.steps}), manual_copy_steps=sum("manual_copy" in s.traits for s in p.steps),
        saved_hours_expected=round(saved_h, 2), saved_hours_low=round(saved_low_h, 2), saved_cost_expected=round(saved_h * a["hourly_cost_usd"], 2),
        verdict=verdict, verdict_reason=why, steps=steps_out, assumptions=a)
