<p align="center">
  <img src="docs/banner.svg" alt="Process Mapping Copilot" width="100%"/>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-3.11%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="python"/>
  <img src="https://img.shields.io/badge/Claude-reads%20interview%20notes-D97757?style=for-the-badge" alt="claude"/>
  <img src="https://img.shields.io/badge/numbers-computed%20in%20code-2d6a4f?style=for-the-badge" alt="code"/>
  <img src="https://img.shields.io/badge/says%20%22don't%20use%20AI%22-when%20true-f72585?style=for-the-badge" alt="honest"/>
  <img src="https://img.shields.io/badge/data-100%25%20synthetic-f9c74f?style=for-the-badge&labelColor=555" alt="synthetic"/>
</p>

<h3 align="center">🎙️ Interview notes &nbsp;→&nbsp; 🗺️ Process map &nbsp;→&nbsp; 🎯 AI-fit per step &nbsp;→&nbsp; 💰 Honest savings &nbsp;→&nbsp; 🧭 Future state (or "not AI")</h3>

---

## 🧩 What is this?

Before anyone builds an AI agent, someone has to understand the work. This copilot turns **interview notes** about a business process into
a structured map, scores each step for AI-fit, estimates the time saved, and draws the **current** and **future** process.

Its most useful trait is that it will tell you when **AI is not the answer**: when the effort is regulated judgment work, when the delay is a
queue rather than labour, when the process is too small to matter, or when a plain script beats an LLM.

> 🧪 **All examples are fictional**: seven invented interviews (campaign reporting, credit exceptions, vendor onboarding, price sync…).

<p align="center">
  <img src="docs/report.png" alt="Generated report" width="82%"/>
</p>

## 🧭 How it works

```mermaid
flowchart LR
    N([🎙️ Interview notes]) --> X[🧠 Model extracts<br/>steps · actors · systems · times · traits]
    X --> V{🔍 Verify against the notes<br/>every duration and actor must be traceable}
    V -- invented or implausible --> R[🛑 needs_review<br/>nothing is analysed]
    V -- ok --> A[🧮 Analyse IN CODE<br/>hours · handoffs · AI-fit · savings · verdict]
    A -- too many unknowns --> Q[❓ needs_more_info<br/>list of questions, no guesses]
    A --> W[✍️ Model writes the redesign narrative]
    W --> G{🛡️ Checks<br/>modes unchanged · numbers from analysis · no overclaims}
    G -- fails twice --> D[🧾 Deterministic narrative used instead]
    G -- ok --> O
    D --> O([📄 Markdown + Mermaid + HTML report])
    classDef code fill:#fff3bf,stroke:#f08c00,color:#5c3d00;
    classDef bad fill:#ffe3e3,stroke:#d00000,color:#7f1d1d;
    classDef good fill:#d8f3dc,stroke:#2d6a4f,color:#1b4332;
    class A,V,G code
    class R,Q bad
    class O good
```

## 🎯 How a step is scored

Each step carries traits from the interview. Rules in `analysis.py` turn them into a mode:

| Mode | Meaning | Typical traits |
|---|---|---|
| 🟢 **Automate** | Repetitive, rule-like work | `repetitive` + `rules_based` / `manual_copy` / `text_heavy` |
| 🟡 **AI assists** | Prep work, a person decides | partly repeatable, or `judgment` / `relationship` with repeatable parts |
| ⚪ **Keep human** | Approval, regulated or judgment work | `approval`, `regulated`, `judgment` alone |
| 🟣 **Fix the process** | Waiting, not working | `waiting` (queues, approvals) |

Automate steps with no text work get **"script or workflow tool, no LLM needed"**. Savings use stated, overridable assumptions
(automate 80%, assist 40%, a more cautious low case, 55 USD per hour).

## 🏁 Verdicts you may get

| | Verdict | When |
|---|---|---|
| 🟢 | Good candidate | 10+ hours per month saved and at least 40% of labour is automatable or assistable |
| 🟡 | Partial candidate | Real but modest savings: start with the biggest step |
| 🔧 | Automate, but not with AI | Savings are real, the work is rule-based: use a script |
| 🚧 | Fix the process first | 50%+ of elapsed time is waiting in queues |
| 🛑 | AI is not the right answer | Regulated or judgment work dominates |
| 💤 | Not worth building | Under 4 labour hours per month |
| ❓ | Needs more information | Durations or frequency missing: it asks, it does not guess |

## 🚀 Try it

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

process-mapping-copilot examples                       # list the built-in interviews
process-mapping-copilot analyze weekly_campaign_report # writes out/report.md, report.html, report.json
process-mapping-copilot analyze my_notes.txt --hourly-cost 70
process-mapping-copilot eval
pytest -q
```

Notes format for the offline reference extractor (a real Claude run also accepts free-form notes, see `--mode claude`):

```text
Process: Weekly campaign performance report
Owner: Marketing Operations
Frequency: 8/month
1. Analyst | Salesforce | Export campaign results | 30 min | repetitive, manual_copy
2. Manager | Email | Review and approve the deck | 20 min | approval
```

<details>
<summary>📟 <b>Real output</b> (offline reference model)</summary>

```text
Weekly campaign performance report: good_candidate | 28.67 h/month | saves ~15.2 h (low 9.2)
Credit limit exception review: not_a_fit | 25 h/month | saves ~4.67 h (low 2.67)
Vendor onboarding: fix_process_first | 10 h/month | saves ~8 h (low 5)
Returns exception handling: needs_more_info
  ? Step 1 ('Collect the details'): how long does it take?
  ? Step 2 ('Check the exception rules'): how long does it take?
  ? How often does the whole process run per month?
```
</details>

## 📊 Evals

Expected values in `examples/expected.json` were **worked out by hand** from the interviews, not copied from the program's output.

| Check | Result |
|---|---|
| 🗺️ Step counts, labour hours, handoffs | **7/7, 6/6, 6/6** |
| 🎯 Per-step modes | **6/6** interviews |
| 🏁 Verdicts (including 5 "not a good AI candidate" cases) | **7/7** |
| 💰 Expected savings | **3/3** |
| ❓ Incomplete notes → questions, not guesses | **1/1**, 0 guessed numbers |
| 😈 Model that invents durations | blocked (`needs_review`) |
| 😈 Model that flips a decision, inflates savings and overclaims | narrative replaced by the deterministic one |

> ⚠️ **Honest note:** the offline reference extractor only understands the pipe-separated format, so it will not show how Claude copes
> with messy free-form notes. Try `analyze notes.txt --mode claude` on your own interviews, and expect to correct trait tags. Durations in
> interviews are estimates: validate them against logs before committing to a build. Savings percentages are assumptions, not measurements.

## 🗂️ Project map

```
src/process_copilot/
├── agent.py       🧠 extract → verify → analyse → narrate → verify
├── analysis.py    🧮 hours, handoffs, AI-fit rules, savings, verdict
├── guardrails.py  🛡️ grounding of extraction and narrative
├── parse.py       🧾 reference extractor and unit parsing
├── narrative.py   ✍️ deterministic redesign text (also the fallback)
├── render.py      📄 Markdown + Mermaid + HTML
├── evals.py       ✅ hand-computed expectations + hostile models
└── examples/      🎙️ seven synthetic interviews + expected.json
```

<p align="center">Made with ☕ and 🗺️ · MIT License</p>
