"""Markdown (with Mermaid, renders on GitHub) and a self-contained HTML view of a report."""

import html
import re

from process_copilot.models import Report

COLOR = {"automate": "#2ec4b6", "assist": "#ffd166", "keep_human": "#ced4da", "streamline": "#f72585"}
LABEL = {"automate": "Automate", "assist": "AI assists", "keep_human": "Keep human", "streamline": "Fix the process"}
VERDICT = {"good_candidate": ("🟢", "Good candidate"), "partial_candidate": ("🟡", "Partial candidate"), "simple_automation_not_ai": ("🔧", "Automate, but not with AI"),
           "fix_process_first": ("🚧", "Fix the process first"), "not_a_fit": ("🛑", "AI is not the right answer"), "low_value": ("💤", "Not worth building"),
           "needs_more_info": ("❓", "Needs more information")}


def _t(s: str, n: int = 38) -> str:
    s = re.sub(r"[^A-Za-z0-9 ,.'/%&-]", "", s).strip()
    return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + " ..."


def _dur(m) -> str:
    if m is None:
        return "?"
    return f"{m / 1440:g}d wait" if m >= 1440 else f"{m / 60:g}h" if m >= 120 else f"{m:g}m"


def mermaid_current(r: Report) -> str:
    lines = ["flowchart LR"]
    for s in r.process.steps:
        lines.append(f'    S{s.id}["{s.id}. {_t(s.action)}<br/>{_t(s.actor, 20)} · {_t(s.system, 20)} · {_dur(s.minutes)}"]')
    lines.append("    " + " --> ".join(f"S{s.id}" for s in r.process.steps))
    return "\n".join(lines)


def mermaid_future(r: Report) -> str:
    lines = ["flowchart LR"]
    modes = {sa.id: sa for sa in r.analysis.steps}
    for s in r.process.steps:
        sa = modes.get(s.id)
        lab = LABEL[sa.mode] if sa else "unknown"
        lines.append(f'    S{s.id}["{s.id}. {_t(s.action, 30)}<br/><b>{lab}</b>"]')
    lines.append("    " + " --> ".join(f"S{s.id}" for s in r.process.steps))
    for mode, col in COLOR.items():
        ids = [f"S{sid}" for sid, sa in modes.items() if sa.mode == mode]
        if ids:
            lines.append(f"    style {','.join(ids)} fill:{col},stroke:#333,color:#111")
    return "\n".join(lines)


def markdown(r: Report) -> str:
    if r.process is None or r.analysis is None:
        qs = "\n".join(f"- {q}" for q in r.open_questions)
        fs = "\n".join(f"- `{f.code}`: {f.detail}" for f in r.findings)
        return f"# Needs review\n\nThe extraction could not be verified against the notes.\n\n{fs}\n\n## Open questions\n{qs}\n"
    a, p, rd = r.analysis, r.process, r.redesign
    icon, word = VERDICT[a.verdict]
    rows = []
    by = {s.id: s for s in p.steps}
    for sa in a.steps:
        s = by[sa.id]
        rows.append(f"| {s.id} | {s.action} | {s.actor} | {_dur(s.minutes)} | {LABEL[sa.mode]} | {sa.technique} | {sa.why} |")
    out = [f"# {icon} {p.name}: {word}", "", f"_{a.verdict_reason}_", "",
           f"**Owner:** {p.owner} · **Runs:** {p.runs_per_month or '?'} per month · **Labour:** {a.labor_hours_month:g} h/month · **Handoffs:** {a.handoffs} · "
           f"**Systems:** {len(a.systems)} · **Manual copy steps:** {a.manual_copy_steps}", "",
           f"**Expected saving:** {a.saved_hours_expected:g} h/month (low case {a.saved_hours_low:g} h) ≈ ${a.saved_cost_expected:,.0f}/month", ""]
    if rd:
        out += [rd.summary, ""]
    out += ["## Current state", "", "```mermaid", mermaid_current(r), "```", "", "## Future state", "", "```mermaid", mermaid_future(r), "```", "",
            "## Step by step", "", "| # | Step | Who | Time | Mode | Technique | Why |", "|---|---|---|---|---|---|---|", *rows, ""]
    if rd:
        out += ["## How each step changes", "", *[f"- **{s.step_id}.** {s.how}" for s in rd.steps], "", "## Risks", "", *[f"- {x}" for x in rd.risks], ""]
    if r.open_questions:
        out += ["## Open questions", "", *[f"- {q}" for q in r.open_questions], ""]
    out += ["## Assumptions", "", *[f"- `{k}` = {v}" for k, v in a.assumptions.items()], "",
            "_Durations are interview estimates. Savings are estimates, not promises._"]
    return "\n".join(out)


def html_page(r: Report) -> str:
    if r.process is None or r.analysis is None:
        return "<html><body><h1>Needs review</h1></body></html>"
    a, p, rd = r.analysis, r.process, r.redesign
    icon, word = VERDICT[a.verdict]
    by = {s.id: s for s in p.steps}
    cards = "".join(
        f'<div class="step" style="border-top:6px solid {COLOR[sa.mode]}"><div class="n">{sa.id}</div><b>{html.escape(by[sa.id].action)}</b>'
        f'<div class="m">{html.escape(by[sa.id].actor)} · {html.escape(by[sa.id].system)} · {_dur(by[sa.id].minutes)}</div>'
        f'<span class="tag" style="background:{COLOR[sa.mode]}">{LABEL[sa.mode]}</span><p>{html.escape(sa.technique)}</p></div>' for sa in a.steps)
    risks = "".join(f"<li>{html.escape(x)}</li>" for x in (rd.risks if rd else []))
    qs = "".join(f"<li>{html.escape(x)}</li>" for x in r.open_questions)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(p.name)}</title><style>
body{{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;margin:0;background:#fff8f0;color:#1f2937}}
header{{background:linear-gradient(120deg,#ff9f1c,#f72585,#7209b7);color:#fff;padding:26px 34px}} h1{{margin:0;font-size:26px}} header p{{margin:6px 0 0;opacity:.95}}
main{{max-width:1050px;margin:0 auto;padding:22px}} .tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px}}
.tile{{background:#fff;border-radius:16px;padding:16px;box-shadow:0 2px 10px rgba(114,9,183,.12)}} .v{{font-size:27px;font-weight:800}} .l{{color:#6b7280;font-size:13px}}
.steps{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px;margin-top:18px}} .step{{background:#fff;border-radius:14px;padding:14px;box-shadow:0 2px 10px rgba(114,9,183,.12);position:relative}}
.n{{position:absolute;right:12px;top:10px;color:#cbd5e1;font-weight:800;font-size:22px}} .m{{color:#6b7280;font-size:12px;margin:6px 0}} .tag{{font-size:12px;font-weight:700;padding:3px 9px;border-radius:99px;color:#111}} .step b{{display:block;padding-right:26px}} .step p{{font-size:13px;color:#475569;margin:8px 0 0}}
.box{{background:#fff;border-radius:16px;padding:18px;margin-top:18px;box-shadow:0 2px 10px rgba(114,9,183,.12)}} footer{{text-align:center;color:#6b7280;font-size:12px;padding:20px}}</style></head><body>
<header><h1>{icon} {html.escape(p.name)}: {word}</h1><p>{html.escape(a.verdict_reason)}</p></header><main>
<div class="tiles"><div class="tile"><div class="l">Labour per month</div><div class="v">{a.labor_hours_month:g} h</div></div>
<div class="tile"><div class="l">Expected saving</div><div class="v">{a.saved_hours_expected:g} h</div></div>
<div class="tile"><div class="l">Low case</div><div class="v">{a.saved_hours_low:g} h</div></div>
<div class="tile"><div class="l">Handoffs</div><div class="v">{a.handoffs}</div></div>
<div class="tile"><div class="l">≈ per month</div><div class="v">${a.saved_cost_expected:,.0f}</div></div></div>
<div class="steps">{cards}</div>
<div class="box"><b>Summary</b><p>{html.escape(rd.summary if rd else "")}</p></div>
<div class="box"><b>Risks</b><ul>{risks}</ul>{"<b>Open questions</b><ul>" + qs + "</ul>" if qs else ""}</div></main>
<footer>Interview estimates, not measured data. Synthetic example for a fictional company.</footer></body></html>"""
