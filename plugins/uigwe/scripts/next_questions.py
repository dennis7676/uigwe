"""Print the questions to ask in this round of a Uigwe contract.

Standard library only, Python 3.9 compatible. No network access, no LLM call.
The same contract always gives the same output. Questions outside the budget
are not removed: they stay in the contract and are listed under "later".

Usage:
  python3 scripts/next_questions.py CONTRACT.json [--budget N] [--json] [--form | --interview]

--form prints the answer form the user fills in (the same text as on the page).
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import interview_round as I
import question_round as Q  # noqa: E402

PUBLIC = ("n", "id", "kind", "severity", "blocking", "question", "options", "importance", "importance_recorded",
          "depends_on", "waiting_on", "pictured")


def public(c):
    return {k: c[k] for k in PUBLIC if k in c}


def as_json(pl):
    return {
        "round": pl["round"], "asked_version": pl["asked_version"], "budget": pl["budget"],
        "ask": [public(c) for c in pl["ask"]], "later": [public(c) for c in pl["later"]],
        "waiting": [public(c) for c in pl["waiting"]], "blocking": pl["blocking"], "checks": pl["checks"],
    }


def imp_text(c):
    i = c["importance"]
    return "impact=%s reach=%s change=%s%s" % (i["failure_impact"], i["reach"], i["change_cost"],
                                              "" if c.get("importance_recorded") else " (not recorded)")


def as_text(pl):
    out = ["uigwe next questions: round %d, contract version %s, budget %d"
           % (pl["round"], pl["asked_version"], pl["budget"])]
    for c in pl["ask"]:
        out.append("  ask %d %s %s%s: %s [%s]" % (c["n"], c["id"], c["kind"], " BLOCKING" if c["blocking"] else "",
                                                 c["question"], imp_text(c)))
    for c in pl["later"]:
        out.append("  later %s %s%s: %s [%s]" % (c["id"], c["kind"], " BLOCKING" if c["blocking"] else "",
                                                c["question"], imp_text(c)))
    for c in pl["waiting"]:
        out.append("  waiting %s%s on %s: %s" % (c["id"], " BLOCKING" if c["blocking"] else "",
                                                ",".join(c["waiting_on"]), c["question"]))
    for h in pl["checks"]:
        out.append("  check %s (settled by its check, not asked): %s" % (h["id"], h["statement"]))
    out.append("  blocking: %s" % (",".join(pl["blocking"]) or "-"))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Print the questions to ask in this round.")
    ap.add_argument("contract")
    ap.add_argument("--budget", type=int, default=Q.BUDGET, help="questions shown per round (default 3)")
    ap.add_argument("--json", action="store_true", help="print the plan as JSON")
    modes = ap.add_mutually_exclusive_group()
    modes.add_argument("--interview", action="store_true", help="print one detail interview question")
    modes.add_argument("--form", action="store_true", help="print the answer form")
    args = ap.parse_args(argv)
    try:
        with open(args.contract, encoding="utf-8") as f:
            contract = json.load(f)
    except (IOError, OSError, ValueError) as exc:
        print("uigwe next questions: cannot read contract: %s" % exc, file=sys.stderr)
        return 1
    if args.interview:
        try:
            result = I.plan(contract)
        except I.InterviewError as exc:
            print(f"uigwe next questions: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) if args.json else I.as_text(result))
        return 0
    pl = Q.plan(contract, args.budget)
    if args.form:
        sys.stdout.write(Q.form_text(contract, pl))
    elif args.json:
        print(json.dumps(as_json(pl), ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(as_text(pl))
    return 0


if __name__ == "__main__":
    sys.exit(main())
