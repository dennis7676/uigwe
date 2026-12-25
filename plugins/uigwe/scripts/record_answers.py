"""Save a filled answer form as a new source file and cut it into excerpts.

Standard library only, Python 3.9 compatible. No network access, no LLM call.
The script does not read the meaning of an answer. It copies the filled form
word for word into answers-round-N.md next to the contract (or in --out-dir),
and writes answers-round-N.json with one entry per question of the round:
its fields (choice, comment, answer) with file, line, column and the quote as
written, including negations, conditions and empty lines. The agent then turns
the answers into decisions (SKILL.md, "Question rounds").

The questions of the round are computed from the contract the form was made
from (next_questions.py), so the form must carry the same contract version and
round. The same contract and the same form give the same two files.

Usage:
  python3 scripts/record_answers.py CONTRACT.json FILLED.txt [--out-dir DIR] [--budget N]
  python3 scripts/record_answers.py CONTRACT.json REPLY.txt --single OPEN-N [--bulk-accept]

Exit codes: 0 saved (or already saved with the same text), 1 error.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import interview_round as I
import question_round as Q  # noqa: E402

FIELD_ORDER = ("choice", "answer", "comment")


class FormError(ValueError):
    pass


def record(contract, text, source_path, budget=Q.BUDGET):
    """The answer record (a dict) for a filled form. Raises FormError when the form does not belong to the contract."""
    text = text.replace("\r\n", "\n")
    pl = Q.plan(contract, budget)
    form = Q.parse_form(text)
    meta = form["meta"]
    if meta.get("version") != pl["asked_version"]:
        raise FormError("the form is for contract version %s, the contract is version %s"
                        % (meta.get("version"), pl["asked_version"]))
    if meta.get("round") != pl["round"]:
        raise FormError("the form is for round %s, the contract is at round %s" % (meta.get("round"), pl["round"]))
    asked = {c["n"]: c for c in pl["ask"]}
    extra = sorted(set(form["items"]) - set(asked))
    if extra:
        raise FormError("the form has item(s) %s that this round does not ask" % ", ".join(map(str, extra)))
    answers = []
    for n in sorted(asked):
        c = asked[n]
        item = form["items"].get(n)
        fields = []
        if item:
            for name in FIELD_ORDER:
                f = item["fields"].get(name)
                if f:
                    fields.append({"field": name, "line": f["line"], "column": f["column"], "quote": f["quote"],
                                   "value": f["value"]})
        values = {f["field"]: f["value"] for f in fields}
        entry = {"number": n, "question": c["id"], "question_kind": c["kind"],
                 "answered": any(v for v in values.values()), "fields": fields}
        if c["kind"] in ("options", "proposal"):
            entry["choice"] = Q.choice_value(values.get("choice"))
        answers.append(entry)
    return {
        "format": "uigwe-answers/1",
        "round": pl["round"], "asked_version": pl["asked_version"],
        "source": {"path": source_path, "kind": "answers",
                   "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()},
        "asked": [{"question": c["id"], "pictured": c["pictured"]} for c in pl["ask"]],
        "answers": answers,
    }


def save(contract_path, filled_path, out_dir=None, budget=Q.BUDGET):
    """Write answers-round-N.md and answers-round-N.json. Returns (md path, json path)."""
    with open(contract_path, encoding="utf-8") as f:
        contract = json.load(f)
    with open(filled_path, encoding="utf-8") as f:
        text = f.read().replace("\r\n", "\n")
    out_dir = out_dir or os.path.dirname(os.path.abspath(contract_path))
    rnd = Q.plan(contract, budget)["round"]
    name = "answers-round-%d" % rnd
    md = os.path.join(out_dir, name + ".md")
    js = os.path.join(out_dir, name + ".json")
    # The saved file is registered by its name; keep it next to the contract (the default out-dir).
    rec = record(contract, text, os.path.basename(md), budget)
    if os.path.exists(md):
        with open(md, encoding="utf-8") as f:
            if f.read() != text:
                raise FormError("%s already exists with other text; a saved answer file is not overwritten" % md)
    else:
        with open(md, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    with open(js, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(rec, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    return md, js


def save_single(contract_path: Path, filled_path: Path, args: argparse.Namespace) -> Path:
    """Record the reply for the one question currently ready in the interview."""
    with contract_path.open(encoding="utf-8") as f:
        contract = json.load(f)
    result = I.plan(contract)
    asked = result["ask"]
    if not asked or asked[0]["id"] != args.single:
        raise I.InterviewError(f"{args.single} is not the next interview question")
    active = I.active_round(contract)
    prior_questions = tuple(a["question"] for a in active["asked"]) if active else ()
    out_dir = Path(args.out_dir) if args.out_dir else contract_path.parent
    path = out_dir / f"interview-{result['round']}.md"
    position = I.ReplyPosition(args.single, result["asked_version"], prior_questions,
                               "bulk_accept" if args.bulk_accept else "free")
    I.append_reply(path, position, filled_path.read_bytes())
    return path


def main(argv=None):
    ap = argparse.ArgumentParser(description="Save a filled answer form and cut it into excerpts.")
    ap.add_argument("contract", help="the contract the form was made from")
    ap.add_argument("filled", help="the filled answer form (plain text)")
    ap.add_argument("--out-dir", help="where to write answers-round-N.md and .json (default: the contract directory)")
    ap.add_argument("--budget", type=int, default=Q.BUDGET, help="the budget the form was made with (default 3)")
    ap.add_argument("--single", metavar="QUESTION", help="append the raw interview reply for one question")
    ap.add_argument("--bulk-accept", action="store_true", help="mark an explicit acceptance of remaining recommendations")
    args = ap.parse_args(argv)
    if args.bulk_accept and not args.single:
        ap.error("--bulk-accept requires --single")
    try:
        paths = ((save_single(Path(args.contract), Path(args.filled), args),) if args.single
                 else save(args.contract, args.filled, args.out_dir, args.budget))
    except (IOError, OSError, ValueError) as exc:
        print("uigwe record answers: %s" % exc, file=sys.stderr)
        return 1
    for path in paths:
        with open(path, "rb") as f:
            print("%s sha256:%s" % (path, hashlib.sha256(f.read()).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
