import argparse
import json
import sys
from importlib import resources
from pathlib import Path

from process_copilot import render
from process_copilot._kit.llm import ClaudeLLM, load_env
from process_copilot.agent import Copilot
from process_copilot.analysis import DEFAULTS
from process_copilot.reference import ReferenceLLM


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="process-mapping-copilot")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze", help="analyse interview notes (a file path, or the name of a built-in example)")
    a.add_argument("notes")
    a.add_argument("--mode", choices=["reference", "claude"], default="reference")
    a.add_argument("--out", default="out", help="folder for report.md, report.html and report.json")
    a.add_argument("--hourly-cost", type=float, default=DEFAULTS["hourly_cost_usd"])
    a.add_argument("--automate-saving", type=float, default=DEFAULTS["automate_saving"])
    a.add_argument("--assist-saving", type=float, default=DEFAULTS["assist_saving"])
    sub.add_parser("examples", help="list built-in example interviews")
    e = sub.add_parser("eval")
    e.add_argument("--mode", choices=["reference", "claude"], default="reference")
    args = ap.parse_args(argv)
    root = resources.files("process_copilot").joinpath("examples")
    if args.cmd == "examples":
        print("\n".join(sorted(p.name[:-4] for p in root.iterdir() if p.name.endswith(".txt"))))
        return 0
    if args.cmd == "eval":
        from process_copilot.evals import run_evals

        res = run_evals(args.mode)
        print(json.dumps(res["summary"], indent=1))
        return 0 if res["passed"] else 1
    load_env()
    p = Path(args.notes)
    if p.is_file():
        notes = p.read_text()
    elif root.joinpath(f"{args.notes}.txt").is_file():
        notes = root.joinpath(f"{args.notes}.txt").read_text()
    else:
        print(f"no such file or example: {args.notes}", file=sys.stderr)
        return 2
    llm = ClaudeLLM() if args.mode == "claude" else ReferenceLLM()
    rep = Copilot(llm).run(notes, hourly_cost_usd=args.hourly_cost, automate_saving=args.automate_saving, assist_saving=args.assist_saving)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(render.markdown(rep))
    (out / "report.json").write_text(rep.model_dump_json(indent=1))
    if rep.analysis:
        (out / "report.html").write_text(render.html_page(rep))
        a_ = rep.analysis
        print(f"{rep.process.name}: {a_.verdict} | {a_.labor_hours_month:g} h/month | saves ~{a_.saved_hours_expected:g} h (low {a_.saved_hours_low:g})")
    print(f"status: {rep.status}; wrote {out}/report.md")
    for q in rep.open_questions:
        print(f"  ? {q}")
    for f in rep.findings:
        print(f"  [{f.severity}] {f.code}: {f.detail}")
    return 0 if rep.status != "needs_review" else 1


if __name__ == "__main__":
    sys.exit(main())
