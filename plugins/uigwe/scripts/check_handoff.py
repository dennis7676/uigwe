"""Check an implementer's hand-off (handoff.json, and handoff.md when it is there) against the current contract.

Standard library only, Python 3.9 compatible. No network access, no LLM call. The scope is judged again from the
contract with start_scope.py, so a hand-off that says something the contract does not is found.

Rules:
  HANDOFF_STALE         the hand-off names another contract version or hash than the current contract
  HELD_IN_SCOPE         a step in the scope to build is not "can be built now", or a held task is in scope as a whole
  INDEPENDENT_HELD      a step is left out (or recorded as held) although nothing holds it
  PROPOSAL_AS_DECISION  a proposal or an unchecked hypothesis is recorded as decided or confirmed
  HIDDEN_DECISION       a step has a part the implementer would have to decide: the contract says nothing about it
                        and no question asks it (any step; the step cannot start until it is asked), or the hand-off
                        leaves a part of a step in scope empty ("not decided")
  HANDOFF_HAS_ID        the text of handoff.md names an internal id outside its id table
  HANDOFF_COUNT_MISMATCH the steps the hand-off lists (in scope, left out, outside the service) are not every step
                        of the contract once, its counts do not add up, or handoff.md lists another number of steps

Usage:
  python3 scripts/check_handoff.py HANDOFF.json CONTRACT.json [--md HANDOFF.md] [--json]
Exit 0: no violations. Exit 1: violations, or a file cannot be read.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import start_scope as S  # noqa: E402
import build_handoff as B  # noqa: E402

ID_IN_TEXT = re.compile(r"\b(?:SRC|EX|UT|REQ|CON|DEC|HYP|OPEN|OP|HAND|UC|SCR|DATA|PERM|TIME|REC|TASK|ST|TR|XP|MIS|OBS|"
                        r"LANE|STEP|FLOW|PART|CH|MOVE|LINE|ANS)-\d+\b")
EMPTY = {"", S.NOT_DECIDED["ko"], S.NOT_DECIDED["en"]}


def _add(out, code, item, message, field=None):
    v = {"code": code, "item": item, "message": message}
    if field is not None:
        v["field"] = field
    out.append(v)


def check(handoff, contract, md_text=None):
    """Returns {"status", "exit_code", "violations", "scope"}."""
    out = []
    lang = handoff.get("lang") or S.Q.lang_of(contract)
    cur = S.scope(contract, lang)
    cc, hc = cur["contract"], handoff.get("contract") or {}
    diff = [k for k in ("version", "hash") if hc.get(k) != cc.get(k)]
    if diff:
        _add(out, "HANDOFF_STALE", "contract", "the hand-off was made from contract version %s (%s); the contract is "
             "now version %s (%s). Build the hand-off again" % (hc.get("version"), hc.get("hash"), cc.get("version"),
                                                                cc.get("hash")), ",".join(diff))
    by = {s["id"]: s for s in cur["steps"]}
    tasks = {t["id"]: t for t in cur["tasks"]}
    ix = S.Index(contract)
    cur_detail = {}
    for tk in cur["scope"]:
        for st in tk["steps"]:
            cur_detail[st["step"]] = st
    in_scope = set()
    for tk in handoff.get("scope") or []:
        tid = tk.get("task")
        t = tasks.get(tid)
        if tk.get("whole") and t is not None and (t["held"] or t["steps"] != t["steps_ready"]):
            _add(out, "HELD_IN_SCOPE", tid, "is in scope as a whole, but %s" % (
                "it is held" if t["held"] else "not every step can be built now"), "whole")
        for st in tk.get("steps") or []:
            sid = st.get("step")
            in_scope.add(sid)
            s = by.get(sid)
            if s is None:
                _add(out, "HELD_IN_SCOPE", sid or "?", "is in scope but is not a step of the contract", "step")
                continue
            if s["outside"]:
                _add(out, "HELD_IN_SCOPE", sid, "is in scope but happens outside the service", "verdict")
                continue
            if s["verdict"] not in S.STARTABLE:
                why = ", ".join("%s %s" % (r["kind"], r["id"]) for r in s["reasons"])
                _add(out, "HELD_IN_SCOPE", sid, "is in scope but the contract says \"%s\" (%s)" % (
                    S.WORDS["en"][s["verdict"]], why), "verdict")
                continue
            detail = cur_detail[sid]
            if "proposals" in detail and st.get("proposals") != detail["proposals"]:
                _add(out, "HANDOFF_PROPOSALS_MISMATCH", sid, "proposals, defaults or rework do not match the contract",
                     "proposals")
            hidden(out, ix, sid, st, detail)
    for s in cur["steps"]:
        if s["outside"]:
            continue
        for b in s["blanks"]:
            if b["status"] == "blank":
                _add(out, "HIDDEN_DECISION", s["id"], "%s: the contract does not say it and no question asks it; "
                     "register a question or a proposal" % S._blank_text(ix, b, "en"), b["kind"])
    counts(out, handoff, cur, md_text)
    for e in handoff.get("excluded") or []:
        sid = e.get("step")
        s = by.get(sid)
        if s is None or s["outside"]:
            continue
        if s["verdict"] in S.STARTABLE:
            _add(out, "INDEPENDENT_HELD", sid, "is left out, but no question, proposal or hypothesis is linked to it: "
                 "it can be built now", "verdict")
        elif e.get("held") and not s["held"]:
            _add(out, "INDEPENDENT_HELD", sid, "is recorded as held, but no question that needs planning or blocks the "
                 "build is linked to it (the contract says \"%s\")" % S.WORDS["en"][s["verdict"]], "held")
    for d in handoff.get("decisions") or []:
        did = d.get("decision")
        real = ix.get(did)
        if did and real.get("status") == "proposed":
            _add(out, "PROPOSAL_AS_DECISION", did, "is a proposal in the contract but the hand-off lists it as a decision",
                 "decisions")
    for tk in handoff.get("scope") or []:
        for st in tk.get("steps") or []:
            for d in st.get("rules") or []:
                did = d.get("decision")
                if did and ix.get(did).get("status") == "proposed":
                    _add(out, "PROPOSAL_AS_DECISION", did, "is a proposal in the contract but step %s lists it as a "
                         "rule" % st.get("step"), "rules")
    for p in handoff.get("proposals") or []:
        if p.get("status") not in (None, "proposed") and ix.get(p.get("decision")).get("status") == "proposed":
            _add(out, "PROPOSAL_AS_DECISION", p.get("decision"), "is recorded as %s; the contract still has it as a "
                 "proposal" % p.get("status"), "proposals")
    for h in handoff.get("hypotheses") or []:
        hid = h.get("hypothesis")
        if h.get("status") not in (None, "unverified") and ix.get(hid).get("status") == "unverified":
            _add(out, "PROPOSAL_AS_DECISION", hid, "is recorded as %s; the contract has not checked it" % h.get("status"),
                 "hypotheses")
    if md_text is not None:
        if cc.get("hash") and hc.get("hash") and hc.get("hash") not in md_text:
            _add(out, "HANDOFF_STALE", "markdown", "handoff.md does not name the contract hash of handoff.json", "hash")
        body = md_text.split("\n## ")
        text = "\n## ".join(b for b in body if not b.startswith(("대조표", "Id table")))
        found = sorted(set(ID_IN_TEXT.findall(text)), key=S._id_key)
        if found:
            _add(out, "HANDOFF_HAS_ID", "markdown", "the text names internal ids outside the id table: %s" %
                 ", ".join(found))
    out.sort(key=lambda v: (v["code"], S._id_key(v["item"]), v.get("field", ""), v["message"]))
    return {"status": "fail" if out else "pass", "exit_code": 1 if out else 0, "violations": out,
            "contract": cc, "handoff": {"version": hc.get("version"), "hash": hc.get("hash")}}


def hidden(out, ix, sid, st, cur):
    """A step in scope: every part the contract lists must be settled, and settled in the hand-off too."""
    if cur is None:
        return
    given = {}
    for p in st.get("parts") or []:
        given[(p.get("kind"), p.get("what"))] = p
    for scr in st.get("screens") or []:
        for x in scr.get("states") or []:
            given[("screen_state", "%s/%s" % (scr.get("screen"), x.get("state")))] = x
    want = [(p["kind"], p["what"], p) for p in cur["parts"]]
    for scr in cur["screens"]:
        for x in scr["states"]:
            want.append(("screen_state", "%s/%s" % (scr["screen"], x["state"]), x))
    seen = set()
    for kind, what, p in want:
        if (kind, what) in seen:
            continue
        seen.add((kind, what))
        if p["status"] != "settled":
            continue
        g = given.get((kind, what))
        if g is None or (g.get("text") or "").strip() in EMPTY:
            _add(out, "HIDDEN_DECISION", sid, "%s: the contract settles it but the hand-off leaves it to the "
                 "implementer" % what, kind)
    for (kind, what), g in sorted(given.items(), key=lambda kv: (kv[0][0] or "", kv[0][1] or "")):
        if (kind, what) in seen:
            continue
        if (g.get("text") or "").strip() in EMPTY:
            _add(out, "HIDDEN_DECISION", sid, "%s: the hand-off leaves it to the implementer (\"not decided\") and "
                 "no question asks it" % what, kind)


def counts(out, handoff, cur, md_text):
    """Every step of the contract is listed once: in scope, left out or outside the service; the counts add up; and
    handoff.md lists as many steps as the contract has."""
    every = [s["id"] for s in cur["steps"]]
    listed = [st.get("step") for tk in handoff.get("scope") or [] for st in tk.get("steps") or []]
    listed += [e.get("step") for e in handoff.get("excluded") or []]
    judged_listed = len(listed)
    listed += [o.get("step") for o in handoff.get("outside") or []]
    if sorted(listed, key=S._id_key) != sorted(every, key=S._id_key):
        missing = [x for x in every if x not in listed]
        twice = sorted({x for x in listed if listed.count(x) > 1}, key=S._id_key)
        extra = [x for x in listed if x not in every]
        _add(out, "HANDOFF_COUNT_MISMATCH", "steps", "the contract has %d steps; the hand-off lists %d (missing: %s; "
             "twice: %s; not in the contract: %s)" % (len(every), len(listed), ", ".join(missing) or "none",
                                                     ", ".join(twice) or "none", ", ".join(extra) or "none"), "steps")
    v = handoff.get("verdicts") or {}
    if sum(v.values()) != handoff.get("steps_judged") or handoff.get("steps_judged") != judged_listed:
        _add(out, "HANDOFF_COUNT_MISMATCH", "verdicts", "the verdict counts add up to %d, steps_judged is %s and %d "
             "steps are listed in scope or left out" % (sum(v.values()), handoff.get("steps_judged"), judged_listed),
             "verdicts")
    if handoff.get("steps_total") != len(every):
        _add(out, "HANDOFF_COUNT_MISMATCH", "total", "steps_total is %s; the contract has %d steps" % (
            handoff.get("steps_total"), len(every)), "steps_total")
    if md_text is not None:
        n = md_steps(md_text, handoff.get("lang") or "en")
        if n != len(every):
            _add(out, "HANDOFF_COUNT_MISMATCH", "markdown", "handoff.md lists %d steps; the contract has %d" % (
                n, len(every)), "markdown")


def md_steps(md_text, lang):
    """Steps listed in handoff.md: step headings in the scope section and lines of the left-out section (outside
    steps included)."""
    L = B.T.get(lang) or B.T["en"]
    n = 0
    for part in ("\n" + md_text).split("\n## ")[1:]:
        head, _, body = part.partition("\n")
        if head.strip() == L["scope_h"]:
            n += sum(1 for ln in body.split("\n") if ln.startswith("#### "))
        elif head.strip() == L["excluded_h"]:
            n += sum(1 for ln in body.split("\n") if ln.startswith("- "))
    return n


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a hand-off against the current contract.")
    ap.add_argument("handoff")
    ap.add_argument("contract")
    ap.add_argument("--md", help="handoff.md (default: handoff.md next to the JSON file, when it exists)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)
    try:
        with open(args.handoff, encoding="utf-8") as f:
            handoff = json.load(f)
        with open(args.contract, encoding="utf-8") as f:
            contract = json.load(f)
        md = args.md
        if md is None:
            cand = os.path.join(os.path.dirname(os.path.abspath(args.handoff)), "handoff.md")
            md = cand if os.path.basename(args.handoff) == "handoff.json" and os.path.exists(cand) else None
        md_text = None
        if md:
            with open(md, encoding="utf-8") as f:
                md_text = f.read()
    except (IOError, OSError, ValueError) as exc:
        print("uigwe check handoff: cannot read: %s" % exc, file=sys.stderr)
        return 1
    res = check(handoff, contract, md_text)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        head = "PASS" if res["exit_code"] == 0 else "FAIL (%d violation(s))" % len(res["violations"])
        lines = ["uigwe check handoff: %s %s" % (head, args.handoff)]
        for v in res["violations"]:
            field = " [%s]" % v["field"] if "field" in v else ""
            lines.append("  %s %s%s: %s" % (v["code"], v["item"], field, v["message"]))
        lines.append("  contract: version %s %s" % (res["contract"]["version"], res["contract"]["hash"]))
        print("\n".join(lines))
    return res["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
