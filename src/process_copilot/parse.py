"""Reference extractor for semi-structured interview notes.  (Free-form notes go through the model; see agent.py.)

    Process: Weekly campaign report
    Owner: Marketing Operations
    Frequency: 8/month        (or weekly, daily, monthly, quarterly)
    Pain: numbers are copied by hand
    1. Analyst | Salesforce | Export last week's results | 30 min | repetitive, manual_copy
    2. Analyst | Excel | Review 20 tickets | 5 min x20 | judgment

Missing or unreadable numbers are left as None and become open questions. They are never guessed.
"""

import re

from process_copilot.models import TRAITS, ProcessMap, Step

FREQ_WORDS = {"daily": 21.0, "weekly": 4.3, "biweekly": 2.15, "monthly": 1.0, "quarterly": 1 / 3, "yearly": 1 / 12, "annually": 1 / 12}
UNIT = {"m": 1, "min": 1, "mins": 1, "minute": 1, "minutes": 1, "h": 60, "hr": 60, "hrs": 60, "hour": 60, "hours": 60, "d": None, "day": None, "days": None}


def duration_minutes(text: str, waiting: bool) -> float | None:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(minutes|minute|mins|min|hours|hour|hrs|hr|days|day|h|d|m)\b", text, re.I)
    if not m:
        return None
    v, u = float(m.group(1)), m.group(2).lower()
    mult = UNIT[u] if UNIT[u] is not None else (1440 if waiting else 480)
    return v * mult


def frequency(text: str) -> float | None:
    t = text.lower()
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:x|times)?\s*(?:/|per|a|each)\s*month", t)
    if m:
        return float(m.group(1))
    for w, v in FREQ_WORDS.items():
        if w in t:
            return v
    return None


def parse_notes(notes: str) -> tuple[ProcessMap, list[str]]:
    """Returns the map and a list of parse issues (which become open questions)."""
    name, owner, freq, pains, steps, issues = "Untitled process", "unknown", None, [], [], []
    for raw in notes.splitlines():
        line = raw.strip()
        low = line.lower()
        if low.startswith("process:"):
            name = line.split(":", 1)[1].strip()
        elif low.startswith("owner:"):
            owner = line.split(":", 1)[1].strip()
        elif low.startswith("frequency:"):
            freq = frequency(line.split(":", 1)[1])
        elif low.startswith("pain"):
            pains.append(line.split(":", 1)[1].strip())
        elif (m := re.match(r"^(\d+)[.)]\s*(.+)$", line)) and line.count("|") >= 4:
            parts = [p.strip() for p in m.group(2).split("|")]
            actor, system, action, dur, tags = parts[0], parts[1], parts[2], parts[3], parts[4]
            tl = [t.strip().lower().replace(" ", "_").replace("-", "_") for t in tags.split(",") if t.strip()]
            bad = [t for t in tl if t not in TRAITS]
            if bad:
                issues.append(f"Step {m.group(1)}: unknown tag(s) {bad} were ignored")
            traits = [t for t in tl if t in TRAITS]
            mins = duration_minutes(dur, "waiting" in traits)
            per = re.search(r"\bx\s?(\d+(?:\.\d+)?)\b", dur)
            if mins is None:
                issues.append(f"Step {m.group(1)} ('{action}'): how long does it take?")
            steps.append(Step(id=int(m.group(1)), actor=actor, system=system, action=action, minutes=mins,
                              per_run=float(per.group(1)) if per else 1.0, traits=traits))
    if freq is None:
        issues.append("How often does the whole process run per month?")
    if not steps:
        issues.append("No steps found. Use lines like: 1. Actor | System | Action | 30 min | tags")
    return ProcessMap(name=name, owner=owner, runs_per_month=freq, steps=steps, pain_points=pains), issues
