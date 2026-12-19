"""Offline stand-in for Claude. Parses semi-structured notes and writes the deterministic narrative.

It proves the pipeline, guardrails and evals work. It says nothing about how well a real model reads messy free-form notes;
use `eval --mode claude` and your own interview notes for that.
"""

import json

from process_copilot._kit.llm import Usage
from process_copilot.models import Analysis, ProcessMap, Redesign
from process_copilot.narrative import deterministic_redesign
from process_copilot.parse import parse_notes


class ReferenceLLM:
    def __init__(self):
        self.issues: list[str] = []

    def structured(self, schema, system: str, user: str):
        if schema is ProcessMap:
            pm, self.issues = parse_notes(json.loads(user)["notes"])
            return pm, Usage()
        if schema is Redesign:
            p = json.loads(user)
            return deterministic_redesign(ProcessMap.model_validate(p["process"]), Analysis.model_validate(p["analysis"])), Usage()
        raise TypeError(schema)
