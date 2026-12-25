"""Question rounds: what to ask this round, the answer form, and reading a filled form.

Shared by next_questions.py, record_answers.py, check_contract.py and
render_contract.py. Standard library only, Python 3.9 compatible. Nothing here
reads the meaning of an answer: a filled form is split into its fields and
copied word for word.

What can be asked in a round:
- every open question (an open item, or an open mismatch that is its own question),
- every proposal (a decision with status "proposed"): the user confirms it or not.
Unchecked hypotheses carry importance too, but are settled by their check, not by an
answer; they are listed under "checks" and never asked.

Order of a round (the same contract always gives the same list):
1. a question waits while one of its `depends_on` items is not settled;
2. among the others, blocking questions (critical) come first, then the higher
   importance score (failure_impact + reach + change_cost, high 3, medium 2, low 1),
   then failure_impact, reach and change_cost one by one, then contract order;
3. the first `budget` (3 by default) are asked. The rest stay in the ledger.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

BUDGET = 3
LEVEL = {"high": 3, "medium": 2, "low": 1}
IMPORTANCE_KEYS = ("failure_impact", "reach", "change_cost")
HANGUL = re.compile("[\uac00-\ud7a3]")

FORM = {
    "ko": {
        "title": "Uigwe 답안",
        "service": "서비스",
        "version": "계약 버전",
        "round": "회차",
        "how": ("쓰는 법: 고른 안 줄에는 안 번호 하나나 \"맞는 안 없음\"을 적습니다. 의견과 답 줄에는 무엇이든 "
                "적습니다. 비워 둔 줄은 답하지 않은 것으로 남습니다. 줄 이름과 [답할 것 N] 줄은 고치지 않습니다."),
        "how_free": ("쓰는 법: 이번 회차에는 선택지가 없습니다. 답 줄에 서비스가 어떻게 해야 하는지 적습니다. "
                     "비워 둔 줄은 답하지 않은 것으로 남습니다. 줄 이름과 [답할 것 N] 줄은 고치지 않습니다."),
        "how_choice": ("쓰는 법: 고른 안 줄에는 안 번호 하나나 \"맞는 안 없음\"을 적습니다. 의견 줄에는 무엇이든 "
                       "적습니다. 비워 둔 줄은 답하지 않은 것으로 남습니다. 줄 이름과 [답할 것 N] 줄은 고치지 않습니다."),
        "item": "답할 것",
        "option": "{n}안",
        "recommended": "추천",
        "choice": "고른 안",
        "comment": "의견",
        "answer": "답",
        "none_fit": "맞는 안 없음",
        "confirm": "제안대로 정한다",
        "proposal": "제안 확인",
        "page_question": "페이지의 질문 {n}",
        "page_proposal": "페이지의 제안 {n}",
    },
    "en": {
        "title": "Uigwe answers",
        "service": "Service",
        "version": "Contract version",
        "round": "Round",
        "how": ("How to fill in: on the Choice line write one option number or \"none fit\". Write anything on the "
                "Comment and Answer lines. A line left empty stays unanswered. Do not change the line names or the "
                "[Item N] lines."),
        "how_free": ("How to fill in: this round has no choices. Write what the service should do on the Answer line. "
                     "A line left empty stays unanswered. Do not change the line names or the [Item N] lines."),
        "how_choice": ("How to fill in: on the Choice line write one option number or \"none fit\". Write anything on the "
                       "Comment line. A line left empty stays unanswered. Do not change the line names or the [Item N] lines."),
        "item": "Item",
        "option": "Option {n}",
        "recommended": "recommended",
        "choice": "Choice",
        "comment": "Comment",
        "answer": "Answer",
        "none_fit": "none fit",
        "confirm": "Confirm the proposal as written",
        "proposal": "Confirm a proposal",
        "page_question": "question {n} on the page",
        "page_proposal": "proposal {n} on the page",
    },
}

HEADER = re.compile(r"^\[(?:%s|%s) (\d+)\]" % (re.escape(FORM["ko"]["item"]), re.escape(FORM["en"]["item"])))
FIELD_KEYS = {FORM[l][k]: k for l in FORM for k in ("choice", "comment", "answer")}
KEY = re.compile(r"^(%s):" % "|".join(re.escape(k) for k in sorted(FIELD_KEYS, key=len, reverse=True)))
OPTION_LINE = re.compile(r"^(?:\d+안|Option \d+)\b")
META = {FORM[l][k]: k for l in FORM for k in ("version", "round")}
META_LINE = re.compile(r"^(%s):\s*(\d+)\s*$" % "|".join(re.escape(k) for k in META))
NONE_FIT = {FORM["ko"]["none_fit"], FORM["en"]["none_fit"], "none fits"}
CHOICE_NUMBER = re.compile(r"^(?:(\d+)\s*안?|(?:option|Option)\s+(\d+))\.?$")


def lang_of(contract):
    proj = contract.get("project") or {}
    return "ko" if HANGUL.search((proj.get("name") or "") + (proj.get("summary") or "")) else "en"


# ---------------------------------------------------------------------------
# Index and settled state
# ---------------------------------------------------------------------------

def index(contract):
    idx = {}
    for key in ("open_items", "hypotheses", "decisions"):
        for o in contract.get(key) or []:
            idx.setdefault(o.get("id"), o)
    for m in (contract.get("walk") or {}).get("mismatches") or []:
        idx.setdefault(m.get("id"), m)
    return idx


def is_settled(idx, oid):
    """An item is settled when nobody has to answer it any more."""
    o = idx.get(oid)
    if o is None:
        return False
    prefix = oid.split("-", 1)[0]
    if prefix in ("OPEN", "MIS"):
        return o.get("status") != "open"
    if prefix == "DEC":
        return o.get("status") != "proposed"
    if prefix == "HYP":
        return o.get("status") != "unverified"
    return False


def importance_of(obj, severity):
    """(levels dict, recorded?) The fallback reads only the severity."""
    imp = obj.get("importance")
    if imp:
        return {k: imp.get(k, "medium") for k in IMPORTANCE_KEYS}, True
    return {"failure_impact": "high" if severity == "critical" else "medium", "reach": "medium",
            "change_cost": "medium"}, False


def score(imp):
    return sum(LEVEL.get(imp[k], 2) for k in IMPORTANCE_KEYS)


# ---------------------------------------------------------------------------
# Display numbers: the same item keeps its number from round to round
# ---------------------------------------------------------------------------

def _joined_target(m, open_ids, preds):
    """The open item a mismatch is asked through, read without looking at any status (so that the answer does not
    change it): its planning open item, or the one open item its predictions rest on. None when it stands alone."""
    target = ((m.get("handling") or {}).get("planning") or {}).get("open_item")
    if target in open_ids:
        return target
    if m.get("observations"):    # a build finding is asked on its own (check_contract.question_units)
        return None
    cands = []
    for xid in m.get("predictions") or []:
        for h in (preds.get(xid) or {}).get("hypotheses") or []:
            if h in open_ids and h not in cands:
                cands.append(h)
    return cands[0] if len(cands) == 1 else None


def _assign(ledger):
    """ledger: [(id, explicit number or None)] in ledger order. Explicit numbers are kept; the others take the
    lowest numbers no explicit number uses, in ledger order."""
    taken = {n for _, n in ledger if isinstance(n, int)}
    out, nxt = {}, 1
    for oid, n in ledger:
        if isinstance(n, int):
            out[oid] = n
            continue
        while nxt in taken:
            nxt += 1
        out[oid] = nxt
        taken.add(nxt)
    return out


def display_numbers(contract):
    """The numbers the page shows: {"question": {id: n}, "proposal": {id: n}, "hypothesis": {id: n}}.

    A number belongs to an item for good. It is the item's `display_number` when the contract records one;
    otherwise it is computed from the whole ledger, closed items included, in id order:
    - questions: every open item whatever its status, then every mismatch that is a question of its own (one that
      is not asked through an open item, read without statuses);
    - proposals: every decision that is a proposal or was asked as one in a round;
    - hypotheses: every hypothesis that is unverified, has a check or points at an open item.
    A closed item keeps its number, so no number is used twice, and a new item takes the next free number."""
    opens = sorted(contract.get("open_items") or [], key=lambda o: _id_key(o.get("id")))
    open_ids = {o.get("id") for o in opens}
    walk = contract.get("walk") or {}
    preds = {x.get("id"): x for x in walk.get("predictions") or []}
    mis = sorted(walk.get("mismatches") or [], key=lambda m: _id_key(m.get("id")))
    q = [(o["id"], o.get("display_number")) for o in opens]
    q += [(m["id"], m.get("display_number")) for m in mis if _joined_target(m, open_ids, preds) is None
          and not (m.get("observations") and m.get("cause") == "implementation")]
    asked = {a.get("question") for r in contract.get("rounds") or [] for a in r.get("asked") or []}
    decs = sorted(contract.get("decisions") or [], key=lambda d: _id_key(d.get("id")))
    p = [(d["id"], d.get("display_number")) for d in decs if d.get("status") == "proposed" or d.get("id") in asked]
    hyps = sorted(contract.get("hypotheses") or [], key=lambda h: _id_key(h.get("id")))
    h = [(x["id"], x.get("display_number")) for x in hyps
         if x.get("status") == "unverified" or x.get("check") or x.get("open_item")]
    return {"question": _assign(q), "proposal": _assign(p), "hypothesis": _assign(h)}


def unit_number(numbers, unit, contract=None):
    """Display number of a question unit (check_contract.question_units): its own, or, for a mismatch asked on its
    own only because its open item is closed, the number of that open item."""
    qn = numbers["question"]
    if unit["id"] in qn:
        return qn[unit["id"]]
    if contract is not None:
        open_ids = {o.get("id") for o in contract.get("open_items") or []}
        preds = {x.get("id"): x for x in (contract.get("walk") or {}).get("predictions") or []}
        t = _joined_target(unit["primary"], open_ids, preds)
        if t in qn:
            return qn[t]
    return None


def numbering_duplicates(contract):
    """[(space, number, [ids])] where two items of one space show the same number."""
    out = []
    for space, nums in sorted(display_numbers(contract).items()):
        by = {}
        for oid, n in nums.items():
            by.setdefault(n, []).append(oid)
        for n in sorted(by):
            if len(by[n]) > 1:
                out.append((space, n, sorted(by[n], key=_id_key)))
    return out


# ---------------------------------------------------------------------------
# Candidates and the round plan
# ---------------------------------------------------------------------------

def candidates(contract):
    """Everything a person can be asked, in contract order: question units, then proposals."""
    import check_contract  # late import: check_contract imports this module too
    out = []
    for u in check_contract.question_units(contract):
        p = u["primary"]
        imp, rec = importance_of(p, u["severity"])
        if u["id"].startswith("MIS-"):
            question = p.get("question") or _first_sentence(p.get("basis") or "")
        else:
            question = p.get("question") or ""
        out.append({
            "id": u["id"], "kind": u["kind"], "severity": u["severity"], "question": question,
            "core": u["core"],
            "options": list(u["options"]), "effects": list(p.get("option_effects") or []),
            "recommendation": p.get("recommendation"), "situation": p.get("situation_report"),
            "anchor": p.get("anchor"), "members": [m["id"] for m in u["mismatches"] if m is not p],
            "depends_on": list(p.get("depends_on") or []), "importance": imp, "importance_recorded": rec,
        })
    for d in contract.get("decisions") or []:
        if d.get("status") != "proposed":
            continue
        imp, rec = importance_of(d, "minor")
        out.append({
            "id": d["id"], "kind": "proposal", "severity": "minor", "question": d.get("choice", ""),
            "title": d.get("title", ""), "options": [FORM[lang_of(contract)]["confirm"]], "effects": [],
            "recommendation": None, "situation": d.get("rationale"), "anchor": None, "members": [],
            "depends_on": list(d.get("depends_on") or []), "importance": imp, "importance_recorded": rec,
        })
    for n, c in enumerate(out):
        c["order"] = n
    return out


def _first_sentence(text):
    m = re.search(r"[.?!\u3002](?=\s|$)", text or "")
    return text[:m.end()] if m else (text or "")


def current_round(contract):
    rounds = contract.get("rounds") or []
    return max([r.get("number", 0) for r in rounds] + [0]) + 1


def plan(contract, budget=BUDGET):
    """The questions of this round. Deterministic: the same contract gives the same plan."""
    idx = index(contract)
    cands = [c for c in candidates(contract) if "interview_batch" not in idx[c["id"]]]
    core_policy = contract.get("start_policy") == "core_questions"
    if core_policy:
        cands = [c for c in cands if c.get("core")]
    askable, waiting = [], []
    for c in cands:
        on = [d for d in c["depends_on"] if not is_settled(idx, d)
              and not (core_policy and (idx.get(d) or {}).get("status") == "proposed")]
        c["blocking"] = c.get("core", False) if core_policy else c["severity"] == "critical"
        if on:
            c["waiting_on"] = on
            waiting.append(c)
        else:
            askable.append(c)

    def key(c):
        imp = c["importance"]
        return (0 if c["blocking"] else 1, -score(imp), -LEVEL.get(imp["failure_impact"], 2),
                -LEVEL.get(imp["reach"], 2), -LEVEL.get(imp["change_cost"], 2), c["order"])

    askable.sort(key=key)
    ask = askable[:max(budget, 0)]
    for n, c in enumerate(ask, 1):
        c["n"] = n
        c["pictured"] = pictured(contract, [c["id"]] + c["members"], c["anchor"])
    checks = []
    for h in contract.get("hypotheses") or []:
        if h.get("status") == "unverified":
            imp, rec = importance_of(h, h.get("severity"))
            checks.append({"id": h["id"], "statement": h.get("statement", ""), "importance": imp,
                           "importance_recorded": rec})
    version = (contract.get("version") or {}).get("number")
    return {
        "round": current_round(contract), "asked_version": version, "budget": budget,
        "ask": ask, "later": askable[len(ask):], "waiting": waiting,
        "blocking": [c["id"] for c in cands if c["blocking"]], "checks": checks,
    }


# ---------------------------------------------------------------------------
# Picture items that point at a question
# ---------------------------------------------------------------------------

def picture_items(contract):
    """(id, object) of everything the page draws that cites contract ids: flow steps and lines, component
    items, data movements, intent lines and screens."""
    out = []
    pic = contract.get("picture") or {}
    flow = pic.get("service_flow") or {}
    for key in ("steps", "edges"):
        out += [(o.get("id"), o) for o in flow.get(key) or []]
    for part in ("ui", "design", "structure", "backend"):
        out += [(o.get("id"), o) for o in (pic.get("structure") or {}).get(part) or []]
    out += [(o.get("id"), o) for o in pic.get("data_flows") or []]
    out += [(o.get("id"), o) for o in pic.get("relations") or []]
    out += [(o.get("id"), o) for o in pic.get("intent_links") or []]
    comps = (contract.get("walk") or {}).get("components") or {}
    for key in ("frames", "screens"):
        out += [(o.get("id"), o) for o in comps.get(key) or []]
    return out


def item_refs(obj):
    """Every contract id one picture item cites."""
    ids = list(obj.get("refs") or []) + list(obj.get("basis") or []) + list(obj.get("placement_refs") or [])
    for end in ("intent", "rule", "experience", "retention"):
        if isinstance(obj.get(end), dict):
            ids += obj[end].get("refs") or []
    ids += [b["open"] for b in obj.get("blocks") or [] if b.get("open")]
    return ids


def pictured(contract, ids, anchor=None):
    """Picture items that point at any of `ids`, and the step or line the question is placed on."""
    ids = set(ids)
    out = {oid for oid, obj in picture_items(contract) if ids & set(item_refs(obj))}
    if anchor:
        out.add(anchor)
    return sorted(out, key=_id_key)


def _id_key(oid):
    m = re.match(r"^([A-Z]+)-(\d+)$", oid or "")
    return (m.group(1), int(m.group(2))) if m else (oid or "", 0)


# ---------------------------------------------------------------------------
# The answer form
# ---------------------------------------------------------------------------

def page_number(contract, c, numbers=None):
    """The number the page shows for a candidate of the round: ("question" | "proposal", n), or None."""
    numbers = numbers or display_numbers(contract)
    if c["kind"] == "proposal":
        n = numbers["proposal"].get(c["id"])
        return ("proposal", n) if n else None
    n = unit_number(numbers, {"id": c["id"], "primary": index(contract).get(c["id"]) or {}}, contract)
    return ("question", n) if n else None


def form_text(contract, pl, lang=None):
    """Plain text the user copies, fills in and gives back to the agent. Each item line ends with the number the page
    shows for the question ("question 3 on the page"); the form is read by the [Item N] number only."""
    lang = lang or lang_of(contract)
    F = FORM[lang]
    proj = contract.get("project") or {}
    numbers = display_numbers(contract)
    choices = sum(c["kind"] in ("options", "proposal") for c in pl["ask"])
    how = "how" if 0 < choices < len(pl["ask"]) else "how_choice" if choices else "how_free"
    lines = [F["title"], "%s: %s" % (F["service"], proj.get("name", "")),
             "%s: %s" % (F["version"], pl["asked_version"]), "%s: %s" % (F["round"], pl["round"]), F[how], ""]
    for c in pl["ask"]:
        title = c["question"]
        if c["kind"] == "proposal":
            title = "%s: %s" % (F["proposal"], c["question"])
        shown = page_number(contract, c, numbers)
        if shown:
            title = "%s (%s)" % (" ".join(title.split()), F["page_" + shown[0]].format(n=shown[1]))
        lines.append("[%s %d] %s" % (F["item"], c["n"], " ".join(title.split())))
        if c["kind"] in ("options", "proposal"):
            for i, opt in enumerate(c["options"], 1):
                tag = " (%s)" % F["recommended"] if i == 1 else ""
                lines.append("%s%s: %s" % (F["option"].format(n=i), tag, opt))
            lines.append("%s:" % F["choice"])
            lines.append("%s:" % F["comment"])
        else:
            lines.append("%s:" % F["answer"])
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def parse_form(text):
    """Split a filled form into items and fields, word for word.

    Returns {"meta": {"version": int, "round": int}, "items": {n: {"line": header line,
    "fields": {name: {"line", "column", "quote", "value"}}}}, "unknown": [line numbers]}.
    A field is its key line and the lines under it, up to an empty line, the next key, option line or item."""
    lines = text.replace("\r\n", "\n").split("\n")
    meta, items, cur, field = {}, {}, None, None
    for i, raw in enumerate(lines, 1):
        line = raw.rstrip()
        h = HEADER.match(line)
        if h:
            cur = {"line": i, "fields": {}}
            items[int(h.group(1))] = cur
            field = None
            continue
        if cur is None:
            m = META_LINE.match(line)
            if m:
                meta[META[m.group(1)]] = int(m.group(2))
            continue
        k = KEY.match(line)
        if k:
            name = FIELD_KEYS[k.group(1)]
            field = {"line": i, "column": 1, "lines": [raw], "value": [line[k.end():].strip()]}
            cur["fields"][name] = field
            continue
        if field is not None and raw.startswith('  '):
            field['lines'].append(raw)
            field['value'].append(line.strip())
            continue
        if not line.strip() or OPTION_LINE.match(line):
            field = None
            continue
        if field is not None:
            field["lines"].append(raw)
            field["value"].append(line.strip())
    for it in items.values():
        for name, f in it["fields"].items():
            f["quote"] = "\n".join(f.pop("lines")).rstrip()
            f["value"] = "\n".join(v for v in f["value"] if v).strip()
    return {"meta": meta, "items": items}


def choice_value(value):
    """The option a choice line names, read as a format, not as meaning:
    an int, "none_fit", None (empty) or "unparsed" (anything else, kept word for word)."""
    v = (value or "").strip()
    if not v:
        return None
    if v in NONE_FIT or v.lower() in NONE_FIT:
        return "none_fit"
    m = CHOICE_NUMBER.match(v)
    if m:
        return int(m.group(1) or m.group(2))
    return "unparsed"


def field_of_quote(quote):
    """(field name, value) of an answer excerpt, or (None, None) if it is not a field line."""
    first = (quote or "").split("\n", 1)[0]
    k = KEY.match(first)
    if not k:
        return None, None
    rest = quote[k.end():]
    value = "\n".join(x.strip() for x in rest.split("\n") if x.strip()).strip()
    return FIELD_KEYS[k.group(1)], value
