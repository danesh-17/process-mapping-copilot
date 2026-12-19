from typing import Literal

from pydantic import BaseModel

Trait = Literal["repetitive", "rules_based", "text_heavy", "manual_copy", "lookup", "judgment", "approval", "sensitive_data", "regulated",
                "relationship", "waiting"]
TRAITS = ["repetitive", "rules_based", "text_heavy", "manual_copy", "lookup", "judgment", "approval", "sensitive_data", "regulated", "relationship", "waiting"]
Mode = Literal["automate", "assist", "keep_human", "streamline"]


class Step(BaseModel):
    id: int
    actor: str
    system: str
    action: str
    minutes: float | None = None  # per execution; for waiting steps this is elapsed time, not labour
    per_run: float = 1  # executions per process run (e.g. 20 tickets per weekly run)
    traits: list[Trait] = []


class ProcessMap(BaseModel):
    name: str
    owner: str
    runs_per_month: float | None = None
    steps: list[Step]
    pain_points: list[str] = []


class FutureStep(BaseModel):
    step_id: int
    mode: Mode
    how: str


class Redesign(BaseModel):
    summary: str
    steps: list[FutureStep]
    risks: list[str]
    questions: list[str]


class Finding(BaseModel):
    severity: Literal["block", "warn"]
    code: str
    detail: str


class StepAnalysis(BaseModel):
    id: int
    mode: Mode
    technique: str
    why: str
    labor_min_month: float
    saved_min_month_expected: float
    saved_min_month_low: float
    controls: list[str] = []


class Analysis(BaseModel):
    labor_hours_month: float
    wait_hours_per_run: float
    wait_share_of_cycle: float
    handoffs: int
    systems: list[str]
    manual_copy_steps: int
    saved_hours_expected: float
    saved_hours_low: float
    saved_cost_expected: float
    verdict: Literal["good_candidate", "partial_candidate", "simple_automation_not_ai", "fix_process_first", "not_a_fit", "low_value", "needs_more_info"]
    verdict_reason: str
    steps: list[StepAnalysis]
    assumptions: dict


class Report(BaseModel):
    status: Literal["ok", "needs_review", "needs_more_info"]
    process: ProcessMap | None = None
    analysis: Analysis | None = None
    redesign: Redesign | None = None
    findings: list[Finding] = []
    open_questions: list[str] = []
    narrative_source: Literal["model", "deterministic"] = "deterministic"
    cost: dict = {}
