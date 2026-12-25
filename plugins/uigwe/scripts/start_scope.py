"""Where building may start: a verdict for every task and every step of a Uigwe contract.

Standard library only, Python 3.9 compatible. No network access, no LLM call. The same contract always gives the
same output. The script reads only links the contract already has; it adds no business rule.

A step is a step of picture 1 (`picture.service_flow.steps`). Steps outside the service (`kind: outside`) are listed
but not judged: nothing is built for them. A step is linked to:

- its own `refs`;
- the questions placed on it (`anchor` on the step, or on a line that leaves it);
- the proposals cited by the lines that lead into it (a dashed line in picture 1);
- the screens whose `step` is this step: their `basis`, their blocks' `open`, and the component items of picture 2
  that cite one of these screens;
- the component items of picture 2 that share a decision or a data item with the step;
- the parts of the transitions it cites that an implementer cannot build without: the recovery of a failure path,
  the retention of the stores written, the notice of a wait and the content of a message sent through a channel;
- everything the items above wait on (`depends_on`), followed to the end. A proposal that waits on a question that
  blocks the build is held with that question.

Verdict of a step, the strongest that applies:

- `answer`  needs an answer first: a question that needs planning (blank) or a question that blocks the build
            (critical) is linked, directly or through `depends_on`;
- `choose`  needs a choice: only questions with options are linked;
- `confirm` needs confirming: only proposals or unchecked hypotheses are linked;
- `ready`   can be built now: nothing open is linked.

A held step is a step whose verdict is `answer`. A held task is a task in the scope of an open critical mismatch
(the same list as `held_tasks` of check_contract.py, computed here). Other steps of a held task are judged on their
own: holding a task does not hold the steps that do not depend on what blocks it.

Usage:
  python3 scripts/start_scope.py CONTRACT.json [--json] [--lang ko|en]
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import canonicalize  # noqa: E402
import question_round as Q  # noqa: E402

VERDICTS = ("ready", "proposed", "after", "confirm", "choose", "answer")
RANK = {v: i for i, v in enumerate(VERDICTS)}
SHOW_ORDER = ("ready", "after", "confirm", "choose", "answer")
STARTABLE = ("ready", "proposed")
FIELDS = ("screens", "rules", "storage", "notices")
REQUIRED_STATES = {
    "display": ["ready", "empty", "load_error"],
    "submit": ["success", "validation_error", "failure", "duplicate"],
    "async": ["pending", "success", "failure", "revisit"],
}
_ID = re.compile(r"^([A-Z]+)-(\d+)$")

WORDS = {
    "ko": {
        "proposed": "제안대로 구현", "no_core": "착수를 보류하는 열린 핵심 질문이 없습니다.",
        "core_sentence": "{t}단계 가운데 지금 착수할 수 있는 단계는 {n}개입니다",
        "core_unlock_best": "질문 {n}에 답하면 {r}단계를 더 시작할 수 있습니다. 이 질문에 연결된 단계는 {m}개입니다.",
        "core_unlock_zero": "한 가지 답만으로 시작할 수 있는 단계는 없습니다. 질문 {n}이 가장 많은 단계({m}개)와 연결됩니다.",
        "ready": "바로 착수할 수 있음", "choose": "선택지를 고르면 착수", "confirm": "제안을 확인하면 착수",
        "answer": "답을 받아야 착수", "after": "앞 단계가 풀리면 착수",
        "question": "질문 {n}", "proposal": "제안 {n}", "hypothesis": "가설 {n}",
        "blank_label": "빈칸", "step_label": "앞 단계 \"{s}\"", "screen_step_label": "화면을 가진 단계 \"{s}\"",
        "planning": "기획 필요", "choice": "선택 필요", "check": "확인 필요", "blocking": "착수를 막음",
        "unasked": "질문 없음", "earlier": "그 단계를 기다림", "that_step": "그 단계는 {w}",
        "via": {"flow": "그림 1 의 선", "screen": "그 단계의 화면을 씀", "store": "그 단계가 만드는 저장 대상을 씀"},
        "field": {"screens": "화면", "rules": "규칙", "storage": "저장과 처리", "notices": "사용자에게 보이는 안내"},
        "none_set": "없음으로 정함",
        "unlock_best": "질문 {n}에 답하면 {r}단계가 바로 착수로 바뀝니다. 이 질문에 연결된 단계는 {m}개입니다.",
        "unlock_zero": "질문 하나에 답해서 바로 착수로 바뀌는 단계는 없습니다. 가장 많은 단계에 연결된 질문은 질문 {n}({m}단계)입니다.",
        "unlock_none": "열린 질문이 없습니다.",
        "unlock_q": "  질문 {n}: {q}",
        "waits": "{a}이 {b}의 답을 기다림",
        "head": "착수 판정: {name} (계약 버전 {v}, {h})",
        "tally": "서비스 안 단계 {t}개 가운데 {parts}.",
        "tally_part": "{w} {n}단계",
        "outside": "서비스 밖 단계 {n}개는 판정하지 않습니다: {names}.",
        "task_held": "과업 \"{name}\": 보류. 끝까지 하려면 {why}의 답이 필요합니다.",
        "task_free": "과업 \"{name}\": 보류 아님. 가장 늦은 단계의 판정은 \"{w}\"입니다.",
        "step": "  {label}: {w}.",
        "step_why": " 이유: {why}.",
        "no_task": "과업에 묶이지 않은 단계",
        "cycle": "서로의 결과를 기다리는 단계: {names}. 한 묶음으로 판정하므로 하나가 기다리면 모두 기다립니다.",
        "blank": "  정해지지 않은 빈칸: {what}.",
        "sentence": "{t}단계 가운데 {n}단계는 바로 착수할 수 있습니다",
        "sentence_zero": "{t}단계 가운데 지금 착수할 수 있는 단계가 없습니다",
    },
    "en": {
        "proposed": "build with proposals", "no_core": "No open core question holds a step.",
        "core_sentence": "Building can start on {n} of {t} steps",
        "ready": "can be built now", "choose": "build after a choice", "confirm": "build after confirming",
        "answer": "needs an answer first", "after": "build after an earlier step",
        "question": "question {n}", "proposal": "proposal {n}", "hypothesis": "assumption {n}",
        "blank_label": "blank", "step_label": "earlier step \"{s}\"",
        "screen_step_label": "the step that owns the screen, \"{s}\"",
        "planning": "needs planning", "choice": "needs a choice", "check": "needs checking",
        "blocking": "blocks the build",
        "unasked": "no question asks it", "earlier": "waits for that step", "that_step": "that step: {w}",
        "via": {"flow": "a line of picture 1", "screen": "uses its screen", "store": "uses a store it makes"},
        "field": {"screens": "Screens", "rules": "Rules", "storage": "Storage and processing",
                  "notices": "What the user is told"},
        "none_set": "decided: none",
        "unlock_best": "Answering question {n} lets {r} {rs} be built now. The question touches {m} {ms}.",
        "unlock_zero": "No single answer lets a step be built now. Question {n} touches the most steps ({m}).",
        "unlock_none": "No question is open.",
        "unlock_q": "  Question {n}: {q}",
        "waits": "{a} waits on {b}",
        "head": "Where building may start: {name} (contract version {v}, {h})",
        "tally": "Of {t} steps in the service: {parts}.",
        "tally_part": "{w} {n}",
        "outside": "{n} steps outside the service are not judged: {names}.",
        "task_held": "Task \"{name}\": on hold. It needs the answer to {why} before it can be finished.",
        "task_free": "Task \"{name}\": not on hold. Its latest step is \"{w}\".",
        "step": "  {label}: {w}.",
        "step_why": " Because of {why}.",
        "no_task": "Steps of no task",
        "cycle": "Steps that take each other's output: {names}. They are judged as one group: when one waits, all wait.",
        "blank": "  Not decided anywhere: {what}.",
        "sentence": "{n} of {t} steps can be built now",
        "sentence_zero": "None of the {t} steps can be built now",
    },
}


def _id_key(oid):
    m = _ID.match(oid or "")
    return (m.group(1), int(m.group(2))) if m else (oid or "", 0)


def _uniq(seq):
    out = []
    for x in seq:
        if x not in out:
            out.append(x)
    return out


# ---------------------------------------------------------------------------
# Held tasks: the one place this list is computed (check_contract.py uses it)
# ---------------------------------------------------------------------------

def held_by(contract):
    """{task id: [open critical mismatches that have it in scope]}."""
    out = {}
    import check_contract  # late import: check_contract imports this module too
    ignored = set()
    if contract.get("start_policy") == "core_questions":
        ignored = {m["id"] for u in check_contract.question_units(contract) if not u["core"] for m in u["mismatches"]}
    for m in (contract.get("walk") or {}).get("mismatches") or []:
        if check_contract.is_build_finding(m) or m.get("id") in ignored:
            continue
        if m.get("status") == "open" and m.get("severity") == "critical":
            for t in m.get("scope") or []:
                out.setdefault(t, []).append(m.get("id"))
    return {t: sorted(v, key=_id_key) for t, v in out.items()}


def held_tasks(contract):
    """Tasks in the scope of an open critical mismatch, sorted as check_contract.py always printed them."""
    return sorted(held_by(contract))


# ---------------------------------------------------------------------------
# Contract index
# ---------------------------------------------------------------------------

class Index(object):
    def __init__(self, contract):
        import check_contract  # late import: check_contract imports this module too
        self.c = contract
        self.by = {}
        for key in ("sources", "excerpts", "user_types", "requirements", "constraints", "decisions", "hypotheses",
                    "open_items", "operations"):
            for o in contract.get(key) or []:
                self.by.setdefault(o.get("id"), o)
        for h in (contract.get("design") or {}).get("handoff_points") or []:
            self.by.setdefault(h.get("id"), h)
        self.walk = contract.get("walk") or {}
        comp = self.walk.get("components") or {}
        self.comp = comp
        for key in ("screens", "data", "permissions", "timings", "recoveries"):
            for o in comp.get(key) or []:
                self.by.setdefault(o.get("id"), o)
        for key in ("user_conditions", "predictions", "mismatches", "tasks"):
            for o in self.walk.get(key) or []:
                self.by.setdefault(o.get("id"), o)
        self.task_of = {}
        for t in self.walk.get("tasks") or []:
            for o in (t.get("states") or []) + (t.get("transitions") or []):
                self.by.setdefault(o.get("id"), o)
                self.task_of[o.get("id")] = t.get("id")
        self.pic = contract.get("picture") or {}
        flow = self.pic.get("service_flow") or {}
        self.steps = list(flow.get("steps") or [])
        self.edges = list(flow.get("edges") or [])
        self.lanes = {ln.get("id"): ln for ln in flow.get("lanes") or []}
        for o in self.steps + self.edges + list(self.lanes.values()) + list(self.pic.get("channels") or []) \
                + list(self.pic.get("data_flows") or []) + list(self.pic.get("intent_links") or []):
            self.by.setdefault(o.get("id"), o)
        self.items = []
        for part in ("ui", "design", "structure", "backend"):
            for it in (self.pic.get("structure") or {}).get(part) or []:
                self.items.append((part, it))
                self.by.setdefault(it.get("id"), it)
        self.numbers = Q.display_numbers(contract)
        self.units = check_contract.question_units(contract)
        self.unit_of = {}
        for u in self.units:
            u["n"] = Q.unit_number(self.numbers, u, contract)
            for m in [u["primary"]] + u["mismatches"]:
                self.unit_of[m.get("id")] = u
        self.qidx = Q.index(contract)
        self.chain = self._chain()
        self.stores = {it.get("id"): it for part, it in self.items if it.get("kind") == "store"}
        self.ordered = [x for x in self.chain if self.get(x)] + [x.get("id") for x in self.steps
                                                                 if x.get("id") not in self.chain]
        self._writers = {}
        self._owners = {}
        self.reach = self._reach()
        self.rank = self._flow_rank()

    def get(self, oid):
        return self.by.get(oid) or {}

    def _chain(self):
        """The normal paths of picture 1, one after another: one per role that starts on its own, in the order of
        their start steps in the step list."""
        main_out = {e.get("from"): e.get("to") for e in self.edges if e.get("kind") == "main"}
        main_in = set(main_out.values())
        starts = [s.get("id") for s in self.steps if s.get("id") in main_out and s.get("id") not in main_in]
        out = []
        for cur in starts:
            while cur and cur not in out:
                out.append(cur)
                cur = main_out.get(cur)
        return out

    def _canon_key(self, sid):
        """A key for `sid` that does not depend on the order of the step list: the normal paths by the id of their
        start step, then the place on the path; other steps by id. Ties in the judgment are broken by it, so moving
        steps around in the list does not change a verdict."""
        main_out = {e.get("from"): e.get("to") for e in self.edges if e.get("kind") == "main"}
        if not hasattr(self, "_canon"):
            canon = {}
            starts = sorted({x for x in self.chain if x not in set(main_out.values())}, key=_id_key)
            for n, cur in enumerate(starts):
                pos = 0
                while cur and cur not in canon:
                    canon[cur] = (0, n, pos, ())
                    pos += 1
                    cur = main_out.get(cur)
            self._canon = canon
        return self._canon.get(sid) or (1, 0, 0, _id_key(sid))

    def _reach(self):
        """{step id: steps reached from it} along the lines of picture 1 that are not lines back (`return`)."""
        nxt = {}
        for e in self.edges:
            f, t = e.get("from"), e.get("to")
            if e.get("kind") != "return" and self.get(f) and self.get(t) and f != t:
                nxt.setdefault(f, set()).add(t)
        out = {}
        for sid in [x.get("id") for x in self.steps]:
            seen, todo = set(), list(nxt.get(sid, ()))
            while todo:
                x = todo.pop()
                if x not in seen:
                    seen.add(x)
                    todo += list(nxt.get(x, ()))
            out[sid] = seen
        self.anc = {sid: {x for x in out if sid in out[x]} for sid in out}
        return out

    def before(self, a, b):
        """True when step `a` comes before step `b` on the lines of picture 1: `a` reaches `b` and `b` does not reach
        `a`. Inside a loop of lines that are not lines back (each reaches the other), and between two branches that
        leave one earlier step (neither reaches the other, but a step reaches both), the order of `rank` decides: the
        normal path first. Steps with no step before both of them (the paths of two roles that start on their own)
        are in no order, whatever the order of the step list."""
        ab = b in self.reach.get(a, ())
        ba = a in self.reach.get(b, ())
        if ab and not ba:
            return True
        if ab and ba or (not ab and not ba and self.anc.get(a, set()) & self.anc.get(b, set())):
            return self.rank.get(a, 0) < self.rank.get(b, 0)
        return False

    def _flow_rank(self):
        """{step id: position} the order of picture 1: steps sorted so that every line that is not a line back
        (`return`) goes from an earlier to a later step, ties by `_canon_key` (the normal paths first). The order
        breaks loops of such lines (Index.before); it is not what makes one step the input of another."""
        ids = sorted([x for x in self.ordered if self.get(x)], key=self._canon_key)
        ins = {x: set() for x in ids}
        for e in self.edges:
            f, t = e.get("from"), e.get("to")
            if e.get("kind") != "return" and f in ins and t in ins and f != t:
                ins[t].add(f)
        done, out = set(), []
        while len(out) < len(ids):
            free = [x for x in ids if x not in done and not (ins[x] - done)]
            if not free:  # lines that are not lines back form a loop: keep the remaining steps in canonical order
                free = [x for x in ids if x not in done]
            nxt = min(free, key=self._canon_key)
            done.add(nxt)
            out.append(nxt)
        return {x: i for i, x in enumerate(out)}

    def screens_at(self, sid):
        return [s for s in self.comp.get("screens") or [] if s.get("step") == sid]

    def anchor_step(self, anchor):
        if anchor and anchor.startswith("FLOW-"):
            return self.get(anchor).get("from")
        return anchor


# ---------------------------------------------------------------------------
# What a step is linked to
# ---------------------------------------------------------------------------

def step_transitions(ix, step):
    """Transitions a step cites (its TR refs). A state it cites does not bring the transitions into that state: the
    step that leads into a state is another step."""
    return _uniq([r for r in step.get("refs") or [] if r.startswith("TR-")])


def step_tasks(ix, step):
    """Tasks a step belongs to, primary first: the task of its role (lane) wins, then id order."""
    found = []
    for r in step.get("refs") or []:
        if r.startswith("TASK-"):
            found.append(r)
        elif r in ix.task_of:
            found.append(ix.task_of[r])
    scr = {s.get("id") for s in ix.screens_at(step.get("id"))}
    for t in ix.walk.get("tasks") or []:
        for tr in t.get("transitions") or []:
            if (tr.get("screen") or {}).get("ref") in scr:
                found.append(t.get("id"))
    found = sorted(_uniq(found), key=_id_key)
    uts = set(ix.lanes.get(step.get("lane"), {}).get("user_types") or [])
    mine = [t for t in found
            if uts & {ix.get(u).get("user_type") for u in ix.get(t).get("user_conditions") or []}]
    return _uniq(mine + found)


def is_open(ix, oid):
    o = ix.get(oid)
    p = oid.split("-", 1)[0]
    if p in ("OPEN", "MIS"):
        return o.get("status") == "open"
    if p == "DEC":
        return o.get("status") == "proposed"
    if p == "HYP":
        return o.get("status") == "unverified"
    return False


def _mine(mv, trs, decs, by_decision):
    """True when a movement belongs to a step with transitions `trs` and decisions `decs`: it cites one of the
    transitions, or, with `by_decision`, cites none and shares a decision with the step."""
    mrefs = set(mv.get("refs") or [])
    mtr = {r for r in mrefs if r.startswith("TR-")}
    return bool((mtr and mtr & set(trs)) or (by_decision and not mtr and mrefs & decs))


def _hop(ix, mv, prev, trs, decs, by_decision):
    """True when movement `mv`, which leaves the processing item that movement `prev` of a step reaches, is the next
    hop of the same data for that step: it cites one of the step's transitions, carries the same data item
    (`data`) as `prev`, or, with `by_decision`, cites no transition and shares a decision with the step. A hop that
    cites only transitions of other steps is the work of those steps."""
    if _mine(mv, trs, decs, by_decision):
        return True
    mtr = {r for r in mv.get("refs") or [] if r.startswith("TR-")}
    return bool(not mtr and mv.get("data") and mv.get("data") == prev.get("data"))


def _processing(ix, oid):
    """A component item of picture 2 that is not a store: data passes through it on its way (one movement per hop,
    docs/procedure.md 3a.5)."""
    return oid.startswith("PART-") and oid not in ix.stores and bool(ix.get(oid))


def writes_of(ix, step, trs, into=None, by_decision=False):
    """Data movements of picture 3 that this step makes: a movement that cites one of the step's transitions, and
    with `by_decision` also one that cites no transition but shares a decision with the step (a message sent through
    a channel rarely cites the transition that sends it). The movement leaves from the step's role (its lane), or
    from a component item when the step is on the service's own lane. A step of a role also makes the next hops of
    its movement when picture 3 draws one movement per hop: from the processing item (a component item that is not
    a store) its movement reaches, on to a store or another item (see `_hop`). `into` keeps only movements to those
    ids. A deletion (`kind: delete`) is a movement too; `writers_of` leaves it out."""
    lane = ix.lanes.get(step.get("lane")) or {}
    srefs = set(step.get("refs") or [])
    decs = {r for r in srefs if r.startswith("DEC-")}
    flows = ix.pic.get("data_flows") or []
    out = []
    for mv in flows:
        src = mv.get("from") or ""
        if src.startswith("LANE-"):
            if src != step.get("lane"):
                continue
        elif not lane.get("system"):
            continue
        if _mine(mv, trs, decs, by_decision):
            out.append(mv)
    if not lane.get("system"):
        # The next hops from an item depend on the item and on the data the movement into it carries (`_hop`), so
        # the walk keeps the pair (item, data), not the item alone: the same item reached with other data is walked
        # again, and a loop of items ends when a pair comes back. Nothing here depends on the order of data_flows.
        got = {id(mv) for mv in out}
        todo = [mv for mv in out if _processing(ix, mv.get("to") or "")]
        seen = {(mv.get("to"), mv.get("data")) for mv in todo}
        while todo:
            prev = todo.pop(0)
            for mv in flows:
                if mv.get("from") != prev.get("to") or not _hop(ix, mv, prev, trs, decs, by_decision):
                    continue
                got.add(id(mv))
                state = (mv.get("to"), mv.get("data"))
                if _processing(ix, mv.get("to") or "") and state not in seen:
                    seen.add(state)
                    todo.append(mv)
        out = [mv for mv in flows if id(mv) in got]
    return [mv for mv in out if into is None or mv.get("to") in into]


def reads_of(ix, step, trs, frm, by_decision=True):
    """[(item, movement)]: data movements of picture 3 that bring data from one of the items `frm` to this step: to
    the step's role (its lane), or, when the step is on the service's own lane, to a component item. A movement that
    leaves a channel which one of the items feeds is a read of that item (a shared link carries the stored text).
    The movement cites a transition of the step, or, with `by_decision`, cites none and shares a decision with it.
    A step of a role also reads an item whose data reaches its lane through processing items, one movement per hop
    (item -> processing item -> lane): the movement into the lane belongs to the step, and each hop before it is
    the same data for the step (see `_hop`)."""
    lane = ix.lanes.get(step.get("lane")) or {}
    decs = {r for r in step.get("refs") or [] if r.startswith("DEC-")}
    frm = set(frm)
    feeds = {}
    for mv in ix.pic.get("data_flows") or []:
        if (mv.get("to") or "").startswith("CH-") and mv.get("from") in frm:
            feeds.setdefault(mv["to"], []).append(mv.get("from"))
    out = []
    flows = ix.pic.get("data_flows") or []
    for mv in flows:
        src = mv.get("from") or ""
        items = [src] if src in frm else feeds.get(src, [])
        if not items:
            continue
        dst = mv.get("to") or ""
        if dst.startswith("LANE-"):
            if dst != step.get("lane"):
                continue
        elif not lane.get("system"):
            continue
        if _mine(mv, trs, decs, by_decision):
            out += [(i, mv) for i in items]
    if not lane.get("system"):
        # one movement per hop: a store's data reaches the role through processing items (store -> item -> lane)
        for last in flows:
            if last.get("to") != step.get("lane") or not _processing(ix, last.get("from") or "") \
                    or not _mine(last, trs, decs, by_decision):
                continue
            # as in writes_of, the walk keeps the pair (item, data): the hops before an item depend on the data the
            # movement out of it carries
            todo, seen, found = [last], {(last.get("from"), last.get("data"))}, set()
            while todo:
                nxt = todo.pop(0)
                for mv in flows:
                    if mv.get("to") != nxt.get("from") or not _hop(ix, mv, nxt, trs, decs, by_decision):
                        continue
                    src = mv.get("from") or ""
                    state = (src, mv.get("data"))
                    if src in frm:
                        if src not in found:
                            found.add(src)
                            out.append((src, last))
                    elif _processing(ix, src) and state not in seen:
                        seen.add(state)
                        todo.append(mv)
    return out


def stores_used(ix, step, trs):
    """[(store id, "write" or "read")] the stores of picture 2 this step writes to or reads from, in id order."""
    used = {}
    for mv in writes_of(ix, step, trs, into=set(ix.stores), by_decision=True):
        used.setdefault(mv["to"], "write")
    for item, mv in reads_of(ix, step, trs, ix.stores):
        used.setdefault(item, "read")
    return [(k, used[k]) for k in sorted(used, key=_id_key)]


def writers_of(ix, item):
    """Steps that write to a component item, in the order of picture 1 (the normal path first). The first one makes
    it. A movement marked `kind: delete` only removes data, so a step whose only movements to the item are deletions
    is not a writer: a step that reads the item takes nothing from it (inputs_of)."""
    if item not in ix._writers:
        out = []
        for sid in ix.ordered:
            st = ix.get(sid)
            if st.get("kind") == "outside":
                continue
            if [mv for mv in writes_of(ix, st, step_transitions(ix, st), into={item}, by_decision=True)
                    if mv.get("kind") != "delete"]:
                out.append(sid)
        ix._writers[item] = out
    return ix._writers[item]


def owners_of(ix, item):
    """Steps whose own work a component item is: the steps that write to it, delete from it or read from it by a
    movement."""
    if item not in ix._owners:
        out = list(writers_of(ix, item))
        for sid in ix.ordered:
            st = ix.get(sid)
            if st.get("kind") == "outside" or sid in out:
                continue
            trs = step_transitions(ix, st)
            if writes_of(ix, st, trs, into={item}, by_decision=True) or reads_of(ix, st, trs, [item]):
                out.append(sid)
        ix._owners[item] = out
    return ix._owners[item]


def screens_used(ix, step, trs):
    """Screens of other steps this step uses: the screen of a transition it cites; and, when the step has no screen
    of its own and its transitions name none, a screen whose basis is a decided decision the step cites (printing
    on the edit screen)."""
    sid = step.get("id")
    decs = {r for r in step.get("refs") or [] if r.startswith("DEC-") and not is_open(ix, r)}
    out = []
    for t in trs:
        ref = (ix.get(t).get("screen") or {}).get("ref")
        if ref and ix.get(ref):
            out.append(ix.get(ref))
    if not out and not ix.screens_at(sid):
        for scr in ix.comp.get("screens") or []:
            if decs & set(scr.get("basis") or []):
                out.append(scr)
    res = []
    for scr in out:
        if scr.get("step") and scr.get("step") != sid and scr not in res:
            res.append(scr)
    return res


def makers_of(ix, item, sid, reads=False):
    """Steps step `sid` takes a store or another component item from. The writers are the steps that write to it;
    the makers are the writers with no other writer before them on the lines of picture 1 (Index.before), one for
    each role whose normal path writes the item first.

    - A step that reads the item (`reads`), whether or not it also writes to it, takes it from every other writer
      that does not come after it, on its own path and on the path of every other role. Writing to the item does
      not remove what the step reads from it.
    - A step that writes to the item and does not read it: a maker takes it from no one; a writer after a maker on
      its own path takes it from the makers before it.
    - A step that only deletes from the item (`kind: delete`) is not a writer: like a reader, it takes the item from
      every writer that does not come after it.
    Nothing here depends on the order of the step list."""
    writers = sorted(writers_of(ix, item), key=ix._canon_key)
    if reads or sid not in writers:
        return [w for w in writers if w != sid and not ix.before(sid, w)]
    makers = [w for w in writers if not any(ix.before(o, w) for o in writers if o != w)]
    if sid in makers:
        return []
    return [m for m in makers if ix.before(m, sid)]


def inputs_of(ix, step, trs):
    """[(step id, [via])]: the steps whose output this step takes, from links the contract has.

    - flow: the step a line of picture 1 comes from. Lines back (`return`) are not inputs. When lines of the normal
      path (`main`) come in, only they count; otherwise every line that comes in. A step outside the service is
      looked through: its own inputs count.
    - screen: the step that owns a screen this step uses (screens_used).
    - store: a step that writes a store this step reads from or writes to (makers_of): every writer not after a
      step that reads it, the makers before a step that only writes it.
    A step that comes after this step on the lines of picture 1 (Index.before) is never an input: a screen or a store
    this step shares with a later step is that step's work, not something this step waits for. A step on the path
    of another role is in no such order, so its screen or store stays an input whatever the order of the step list.
    Inputs that end up waiting on each other in a circle are found by input_cycles."""
    sid = step.get("id")
    out = []

    def flow_in(x, seen):
        ins = [e for e in ix.edges if e.get("to") == x and e.get("kind") != "return"]
        mains = [e for e in ins if e.get("kind") == "main"]
        res = []
        for e in mains or ins:
            f = e.get("from")
            if f in seen or not ix.get(f):
                continue
            if ix.get(f).get("kind") == "outside":
                res += flow_in(f, seen | {f})
            else:
                res.append(f)
        return res

    out += [(f, "flow") for f in flow_in(sid, {sid})]
    for scr in screens_used(ix, step, trs):
        owner = scr.get("step")
        if ix.get(owner) and ix.get(owner).get("kind") != "outside":
            out.append((owner, "screen"))
    read = {item for item, mv in reads_of(ix, step, trs, ix.stores)}
    for store, how in stores_used(ix, step, trs):
        out += [(m, "store") for m in makers_of(ix, store, sid, reads=store in read)]
    merged = {}
    order = []
    for f, via in out:
        if f == sid or ix.before(sid, f) or (via == "flow" and not ix.before(f, sid)):
            continue
        if f not in merged:
            merged[f] = []
            order.append(f)
        if via not in merged[f]:
            merged[f].append(via)
    return [(f, merged[f]) for f in order]


def input_cycles(steps_out):
    """[[step id, ...]] groups of steps whose inputs wait on each other in a circle (a store one role makes and
    another reads, and back). Each group is judged as one: when one of its steps waits, all of them wait, and a step
    that is held on its own does not list the others of its group as earlier steps."""
    graph = {s["id"]: [f for f, via in s["inputs"]] for s in steps_out if not s["outside"]}
    index, low, stack, on, out = {}, {}, [], set(), []
    counter = [0]

    def visit(v):
        index[v] = low[v] = counter[0]
        counter[0] += 1
        stack.append(v)
        on.add(v)
        for w in graph.get(v, []):
            if w not in graph:
                continue
            if w not in index:
                visit(w)
                low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            group = []
            while True:
                w = stack.pop()
                on.discard(w)
                group.append(w)
                if w == v:
                    break
            if len(group) > 1:
                out.append(sorted(group, key=_id_key))

    for v in sorted(graph, key=_id_key):
        if v not in index:
            visit(v)
    return sorted(out, key=lambda g: _id_key(g[0]))


def _status_of(ix, ids):
    """(status, refs) of a part from the ids that answer it: registered when one of them is open, settled when they
    exist and none is open, blank when there are none."""
    ids = [i for i in ids or [] if ix.get(i)]
    opens = [i for i in ids if is_open(ix, i)]
    if opens:
        return "registered", opens
    if ids:
        return "settled", ids
    return "blank", []


def _screen_status(ix, scr_ids):
    """(status, refs) of telling the user a result on screens: open when the screen's basis, or a notice or status
    block on it, rests on something open."""
    opens, decs = [], []
    for s in scr_ids:
        scr = ix.get(s)
        for b in scr.get("basis") or []:
            (opens if is_open(ix, b) else decs).append(b)
        for b in scr.get("blocks") or []:
            if b.get("kind") in ("notice", "status") and b.get("open") and is_open(ix, b["open"]):
                opens.append(b["open"])
    if opens:
        return "registered", _uniq(opens)
    return "settled", _uniq([d for d in decs if d.startswith(("DEC-", "EX-"))])


def _result_part(ix, base, notify, screens, lane_decs, step):
    """How the user learns a result: a `notify` the contract gives, a screen, or a message that reaches the user's
    lane through a channel and shares a decided decision with the step."""
    b = dict(base)
    if notify:
        b["status"], b["refs"] = _status_of(ix, notify)
        return b
    screens = [x for x in _uniq(screens) if x]
    if screens:
        b["status"], b["refs"] = _screen_status(ix, screens)
        b["screens"] = screens
        return b
    chans = {c.get("id") for c in ix.pic.get("channels") or []}
    for mv in ix.pic.get("data_flows") or []:
        if mv.get("from") in chans and mv.get("to") == step.get("lane"):
            shared = [r for r in mv.get("refs") or [] if r in lane_decs]
            if shared:
                b["status"], b["refs"], b["movement"] = "settled", shared, mv["id"]
                return b
    b["status"], b["refs"] = "blank", []
    return b


def blanks_of(ix, step, trs):
    """Parts an implementer needs before building the step, from the contract's own lists. Each entry:
    kind (screen_state, recovery, retention, notice, criterion, entry, result, empty), what, and either settled
    (with refs), registered (refs: the question, proposal or hypothesis that asks it) or blank (nothing in the
    contract says it)."""
    out = []
    sid = step.get("id")
    # screen states: the states of the operations whose handling a screen of the step cites (the state table of
    # check_contract.py), and the display states a list needs.
    for scr in ix.screens_at(sid):
        basis = set(scr.get("basis") or []) | {b.get("open") for b in scr.get("blocks") or [] if b.get("open")}
        shown_display = False
        for op in ix.c.get("operations") or []:
            states = op.get("states") or {}
            hit = [n for n in REQUIRED_STATES.get(op.get("kind"), []) if (states.get(n) or {}).get("ref") in basis]
            if not hit:
                continue
            shown_display = shown_display or op.get("kind") == "display"
            for n in hit:
                ref = states[n]["ref"]
                out.append({"kind": "screen_state", "screen": scr["id"], "operation": op["id"], "state": n,
                            "status": "registered" if is_open(ix, ref) else "settled", "refs": [ref]})
        lists = [b for b in scr.get("blocks") or [] if b.get("kind") == "list"]
        if lists and not shown_display:
            asked = [b["open"] for b in lists if b.get("open") and is_open(ix, b["open"])]
            for n in ("empty", "load_error"):
                out.append({"kind": "screen_state", "screen": scr["id"], "operation": None, "state": n,
                            "status": "registered" if asked else "blank", "refs": asked})
    lane_decs = {r for r in step.get("refs") or [] if r.startswith("DEC-") and not is_open(ix, r)}
    for trid in trs:
        tr = ix.get(trid)
        to = ix.get(tr.get("to"))
        # recovery of a failure path
        if to.get("kind") == "failure":
            rec = tr.get("recovery") or {}
            end = to.get("end") or {}
            if rec.get("ref"):
                r = ix.get(rec["ref"])
                opens = [b for b in r.get("basis") or [] if b.split("-")[0] in ("OPEN", "HYP", "MIS", "DEC")
                         and is_open(ix, b)]
                if opens:
                    out.append({"kind": "recovery", "transition": trid, "recovery": rec["ref"],
                                "status": "registered", "refs": opens})
                elif r.get("kind") == "undecided":
                    out.append({"kind": "recovery", "transition": trid, "recovery": rec["ref"], "status": "blank",
                                "refs": []})
                else:
                    out.append({"kind": "recovery", "transition": trid, "recovery": rec["ref"], "status": "settled",
                                "refs": [b for b in r.get("basis") or [] if b.startswith(("DEC-", "EX-"))]})
            elif end.get("reason"):
                out.append({"kind": "recovery", "transition": trid, "recovery": None, "status": "settled",
                            "refs": list(end.get("basis") or []), "end": end["reason"]})
            elif end.get("mismatch"):
                st = "registered" if is_open(ix, end["mismatch"]) else "settled"
                out.append({"kind": "recovery", "transition": trid, "recovery": None, "status": st,
                            "refs": [end["mismatch"]]})
            else:
                out.append({"kind": "recovery", "transition": trid, "recovery": None, "status": "blank", "refs": []})
            # how the user learns this failure
            base = {"kind": "result", "transition": trid, "state": to.get("id")}
            scr = (tr.get("screen") or {}).get("ref")
            if not to.get("notify") and not scr and end.get("mismatch") and is_open(ix, end["mismatch"]):
                b = dict(base, status="registered", refs=[end["mismatch"]])
            else:
                b = _result_part(ix, base, to.get("notify"), [scr], lane_decs, step)
            out.append(b)
    # how the user learns the result of an end step
    if step.get("kind") == "end":
        scrs = [x.get("id") for x in ix.screens_at(sid)] + [(ix.get(t).get("screen") or {}).get("ref") for t in trs]
        out.append(_result_part(ix, {"kind": "result", "step": sid}, step.get("notify"), scrs, lane_decs, step))
    # the condition of a branch: what decides which line is taken
    outs = sorted([e for e in ix.edges if e.get("from") == sid], key=lambda e: _id_key(e.get("id")))
    if len(outs) >= 2 and any(e.get("label") for e in outs):
        st_, refs = _status_of(ix, step.get("criterion"))
        out.append({"kind": "criterion", "edges": [e["id"] for e in outs], "status": st_, "refs": refs})
    # the way in: a line into the step that rests on a proposal, a question or an assumption
    for e in ix.edges:
        if e.get("to") == sid:
            opens = [r for r in e.get("refs") or [] if is_open(ix, r)]
            if opens:
                out.append({"kind": "entry", "edge": e["id"], "status": "registered", "refs": opens})
    # notice of a wait: on the screen the notice names, or, without one, on the steps whose transitions wait
    scr_here = {x.get("id") for x in ix.screens_at(sid)}
    for tm in ix.comp.get("timings") or []:
        if not tm.get("wait"):
            continue
        notice = tm.get("notice") or {}
        on = notice.get("screen")
        if on:
            if on not in scr_here:
                continue
        elif not any((ix.get(t).get("time") or {}).get("ref") == tm.get("id") for t in trs):
            continue
        opens = [b for b in tm.get("basis") or [] if is_open(ix, b)]
        if not notice.get("says"):
            st = "registered" if opens else "blank"
        else:
            st = "registered" if opens else "settled"
        out.append({"kind": "notice", "timing": tm["id"], "status": st,
                    "refs": opens or [b for b in tm.get("basis") or [] if b.startswith("DEC-")]})
    # retention of the stores this step writes to or reads from
    for store, how in stores_used(ix, step, trs):
        it = ix.stores[store]
        ret = it.get("retention") or {}
        if ret.get("text") and ret.get("text") != "undecided":
            out.append({"kind": "retention", "store": store, "use": how, "status": "settled",
                        "refs": list(ret.get("refs") or [])})
        else:
            reg = [r for r in ret.get("refs") or [] if is_open(ix, r)]
            out.append({"kind": "retention", "store": store, "use": how, "status": "registered" if reg else "blank",
                        "refs": reg})
    # content of a message sent to a channel by this step
    chans = {c.get("id") for c in ix.pic.get("channels") or []}
    for mv in writes_of(ix, step, trs, into=chans, by_decision=True):
        mrefs = mv.get("refs") or []
        opens = [r for r in mrefs if is_open(ix, r)]
        decided = [r for r in mrefs if r.startswith("DEC-") and not is_open(ix, r)]
        st = "registered" if opens else ("settled" if decided else "blank")
        out.append({"kind": "notice", "movement": mv["id"], "status": st, "refs": opens or decided})
    # a field with nothing in it: decided as none, asked, or not decided
    fields = fields_of(ix, step, trs, out)
    system = (ix.lanes.get(step.get("lane")) or {}).get("system")
    given = step.get("empty") or {}
    for f in FIELDS:
        if field_filled(fields, f) or (system and f in ("screens", "notices")):
            continue
        if given.get(f):
            st_, refs = _status_of(ix, given[f])
        elif f == "rules" and [r for r in step.get("refs") or [] if r.startswith("DEC-") and is_open(ix, r)]:
            st_, refs = "registered", [r for r in step.get("refs") or [] if r.startswith("DEC-") and is_open(ix, r)]
        else:
            st_, refs = "blank", []
        out.append({"kind": "empty", "field": f, "status": st_, "refs": refs})
    # one entry per thing
    seen, uniq = set(), []
    for b in out:
        k = json.dumps(b, sort_keys=True)
        if k not in seen:
            seen.add(k)
            uniq.append(b)
    return uniq


def related_items(ix, step, trs):
    """Component items of picture 2 a step uses: those that cite one of its screens, a decision of the step or a
    data item its transitions carry."""
    sid = step.get("id")
    scr = {s.get("id") for s in ix.screens_at(sid)}
    decs = {r for r in step.get("refs") or [] if r.startswith("DEC-") and not is_open(ix, r)}
    data = {(ix.get(t).get("data") or {}).get("ref") for t in trs} - {None}
    out = []
    for part, it in ix.items:
        refs = set(it.get("refs") or [])
        if refs & scr or refs & decs or refs & data:
            out.append((part, it))
    return out


def rule_decisions(ix, step, blanks):
    """Decided decisions that are rules of the step: its own, those of the lines into it and of its screens, and
    those that settle one of its parts."""
    sid = step.get("id")
    decs = [r for r in step.get("refs") or [] if r.startswith("DEC-")]
    for e in ix.edges:
        if e.get("to") == sid:
            decs += [r for r in e.get("refs") or [] if r.startswith("DEC-")]
    for scr in ix.screens_at(sid):
        decs += [r for r in scr.get("basis") or [] if r.startswith("DEC-")]
    for b in blanks:
        if b["status"] == "settled" and b["kind"] != "empty":
            decs += [r for r in b["refs"] if r.startswith("DEC-")]
    return sorted([d for d in _uniq(decs) if ix.get(d).get("status") in ("decided", "discretion")], key=_id_key)


def fields_of(ix, step, trs, blanks):
    """The four fields a step is handed over with: screens, rules, storage and processing, notices; plus
    others_work, the items of storage and processing that are the work of other steps (used, not built, by this
    step)."""
    sid = step.get("id")
    storage, others = [], []
    for part, it in related_items(ix, step, trs):
        if part not in ("structure", "backend"):
            continue
        own = owners_of(ix, it["id"])
        if own and sid not in own:
            others.append((it, own))
        else:
            storage.append(it)
    own_scr = ix.screens_at(sid)
    used = screens_used(ix, step, trs)
    blocks = [(scr, b) for scr in own_scr + used for b in scr.get("blocks") or [] if b.get("kind") in ("notice", "status")]
    return {"screens": own_scr, "used_screens": used, "rules": rule_decisions(ix, step, blanks), "storage": storage,
            "others_work": others, "notices": [b for b in blanks if b["kind"] == "notice"], "notice_blocks": blocks}


def field_filled(fields, f):
    if f == "screens":
        return bool(fields["screens"] or fields["used_screens"])
    if f == "notices":
        return bool(fields["notices"] or fields["notice_blocks"])
    return bool(fields[f])


def step_links(ix, step):
    """[(id, via)] in a fixed order: what the step is linked to and how."""
    sid = step.get("id")
    trs = step_transitions(ix, step)
    links = [(r, "step") for r in step.get("refs") or []]
    for u in ix.units:
        if ix.anchor_step(u["primary"].get("anchor")) == sid:
            links.append((u["id"], "placed"))
    links += [(d["id"], "step") for d in ix.c.get("decisions") or []
              if d.get("status") == "proposed" and sid in (d.get("steps") or [])]
    for e in ix.edges:
        if e.get("to") == sid:
            links += [(r, "line_in") for r in e.get("refs") or [] if r.startswith("DEC-")]
    for scr in ix.screens_at(sid):
        links += [(r, "screen") for r in scr.get("basis") or []]
        links += [(b["open"], "screen") for b in scr.get("blocks") or [] if b.get("open")]
    for part, it in related_items(ix, step, trs):
        links += [(r, "component") for r in it.get("refs") or []]
    blanks = blanks_of(ix, step, trs)
    for b in blanks:
        if b["status"] == "registered":
            links += [(r, b["kind"]) for r in b["refs"]]
    return _uniq(links), trs, blanks


def classify(ix, oid, settled=frozenset()):
    """(kind, key) of an open thing: ("question", unit id), ("hypothesis", HYP), ("proposal", DEC), or None.
    Questions in `settled` (unit ids) count as answered."""
    if not oid or not is_open(ix, oid):
        return None
    p = oid.split("-", 1)[0]
    if p in ("OPEN", "MIS"):
        u = ix.unit_of.get(oid)
        if u and u["id"] in settled:
            return None
        return ("question", u["id"]) if u else None
    if p == "HYP":
        oi = ix.get(oid).get("open_item")
        if oi and is_open(ix, oi) and ix.unit_of.get(oi):
            if ix.unit_of[oi]["id"] in settled:
                return None
            return ("question", ix.unit_of[oi]["id"])
        return ("hypothesis", oid)
    if p == "DEC":
        return ("proposal", oid)
    return None


def depends(ix, oid):
    """Unsettled items `oid` waits on (depends_on of the item, and of every member of its question)."""
    objs = [ix.get(oid)]
    u = ix.unit_of.get(oid)
    if u:
        objs = [u["primary"]] + u["mismatches"]
    out = []
    for o in objs:
        out += [d for d in o.get("depends_on") or [] if not Q.is_settled(ix.qidx, d)]
    if u and not u["core"] and ix.c.get("start_policy") == "core_questions" and u["primary"].get("default_proposal"):
        out.append(u["primary"]["default_proposal"])
    return _uniq(out)


def reason_of(ix, kind, key, lang, via, needed_by=None):
    W = WORDS[lang]
    core_policy = ix.c.get("start_policy") == "core_questions"
    if kind == "question":
        u = ix.unit_of[key]
        p = u["primary"]
        level = "answer" if (u["kind"] == "blank" or u["severity"] == "critical") else "choose"
        if core_policy:
            level = "answer" if u["core"] else "ready"
        text = p.get("question") or Q._first_sentence(p.get("basis") or "")
        r = {"kind": "question", "id": key, "number": u["n"], "need": "planning" if u["kind"] == "blank" else "choice",
             "blocking": u["core"] if core_policy else u["severity"] == "critical", "level": level, "text": text,
             "label": W["question"].format(n=u["n"])}
    elif kind == "proposal":
        d = ix.get(key)
        r = {"kind": "proposal", "id": key, "number": ix.numbers["proposal"].get(key), "need": "check",
             "blocking": False, "level": "proposed" if core_policy else "confirm", "text": d.get("title") or d.get("choice", ""),
             "label": W["proposal"].format(n=ix.numbers["proposal"].get(key))}
    else:
        h = ix.get(key)
        r = {"kind": "hypothesis", "id": key, "number": ix.numbers["hypothesis"].get(key), "need": "check",
             "blocking": False, "level": "ready" if core_policy else "confirm", "text": h.get("statement", ""),
             "label": W["hypothesis"].format(n=ix.numbers["hypothesis"].get(key))}
    r["via"] = via
    if needed_by:
        r["needed_by"] = needed_by
    return r


def blank_reason(ix, b, sid, lang):
    """A part no question asks: the step cannot start until someone decides it, so it holds like a question that
    needs planning. It has no number and no card."""
    W = WORDS[lang]
    return {"kind": "blank", "id": "%s/%s" % (sid, part_key(b)), "number": None, "need": "unasked",
            "blocking": False, "level": "answer", "text": _blank_text(ix, b, lang), "label": W["blank_label"],
            "via": [b["kind"]], "part": b["kind"]}


def part_key(b):
    """A short key for one part of a step: its kind and what it is about."""
    for k in ("field", "screen", "transition", "timing", "movement", "store", "edge", "step"):
        if b.get(k):
            extra = "/" + b["state"] if b["kind"] == "screen_state" else ""
            return "%s:%s%s" % (b["kind"], b[k], extra)
    if b["kind"] == "criterion":
        return "criterion:" + ",".join(b.get("edges") or [])
    return b["kind"]


def judge_step(ix, step, lang, settled=frozenset()):
    """The step's own verdict: what is linked to it, not what comes before it."""
    links, trs, blanks = step_links(ix, step)
    reasons, seen = [], {}
    # Every item that waits on a reason (depends_on) is kept, not only the first one the walk meets: a reason reached
    # again from another item still passes its level to that item, and `needed_by` names the first of them in a
    # fixed order. A reason the step is linked to directly passes its level to no item, as before. Nothing here
    # depends on the order of the lists.
    waiters, direct = {}, set()
    queue = []
    for oid, via in links:
        cl = classify(ix, oid, settled)
        if cl:
            queue.append((cl, oid, [via], None))
    while queue:
        (kind, key), oid, via, parent = queue.pop(0)
        if parent is None:
            direct.add(key)
        elif parent not in waiters.setdefault(key, []):
            waiters[key].append(parent)
        if key in seen:
            r = reasons[seen[key]]
            for v in via:
                if v not in r["via"]:
                    r["via"].append(v)
            continue
        seen[key] = len(reasons)
        reasons.append(reason_of(ix, kind, key, lang, list(via), parent))
        for d in depends(ix, key):
            cl = classify(ix, d, settled)
            if cl:
                queue.append((cl, d, ["depends_on"], key))
    by = {r["id"]: r for r in reasons}
    kinds = {"question": 0, "proposal": 1, "hypothesis": 2}

    def fixed(rid):
        r = by[rid]
        return (kinds.get(r["kind"], 3), r["number"] or 0, rid)

    for r in reasons:
        if r["id"] not in direct and waiters.get(r["id"]):
            r["needed_by"] = min(waiters[r["id"]], key=fixed)
    # an item that waits on another (depends_on) takes the level of what it waits on
    changed = True
    while changed:
        changed = False
        for rid in sorted(by, key=fixed):
            if rid in direct:
                continue
            r = by[rid]
            for w in sorted(waiters.get(rid, ()), key=fixed):
                waiting = by[w]
                if RANK[r["level"]] > RANK[waiting["level"]]:
                    waiting["level"] = r["level"]
                    waiting["waits_on"] = rid
                    changed = True
    for b in blanks:
        if b["status"] == "blank":
            reasons.append(blank_reason(ix, b, step.get("id"), lang))
    verdict = "ready"
    for r in reasons:
        if RANK[r["level"]] > RANK[verdict]:
            verdict = r["level"]
    sort_reasons(reasons)
    return verdict, reasons, trs, blanks


def sort_reasons(reasons):
    kinds = {"question": 0, "proposal": 1, "hypothesis": 2, "blank": 3, "step": 4}
    reasons.sort(key=lambda r: (-RANK[r["level"]], kinds[r["kind"]], r["number"] or 0, r["id"]))


# ---------------------------------------------------------------------------
# The whole judgment
# ---------------------------------------------------------------------------

def lang_of(contract, lang=None):
    return lang or Q.lang_of(contract)


def judge_steps(ix, lang, settled=frozenset()):
    """Every step of picture 1 with its verdict. A step whose own verdict is "can be built now" but that takes the
    output of a step that is not (inputs_of) gets "after"; a step held on its own also lists such earlier steps."""
    W = WORDS[lang]
    steps_out = []
    for sid in ix.ordered:
        st = ix.get(sid)
        tasks = step_tasks(ix, st)
        entry = {"id": sid, "label": st.get("label", ""), "lane": st.get("lane"), "kind": st.get("kind"),
                 "number": (ix.chain.index(sid) + 1) if sid in ix.chain else None, "tasks": tasks,
                 "task": tasks[0] if tasks else None}
        if st.get("kind") == "outside":
            entry.update({"outside": True, "verdict": None, "own": None, "held": False, "reasons": [], "blanks": [],
                          "inputs": []})
            steps_out.append(entry)
            continue
        verdict, reasons, trs, blanks = judge_step(ix, st, lang, settled)
        entry.update({"outside": False, "own": verdict, "verdict": verdict, "reasons": reasons, "transitions": trs,
                      "blanks": blanks, "inputs": inputs_of(ix, st, trs)})
        steps_out.append(entry)
    by = {s["id"]: s for s in steps_out}
    group = {}
    for g in input_cycles(steps_out):
        for sid in g:
            group[sid] = g
            by[sid]["cycle"] = list(g)
    eff = {s["id"]: s["verdict"] for s in steps_out if not s["outside"]}
    changed = True
    while changed:
        changed = False
        for s in steps_out:
            if s["outside"] or eff[s["id"]] not in STARTABLE:
                continue
            if any(eff.get(f, "ready") not in STARTABLE for f, via in s["inputs"]):
                eff[s["id"]] = "after"
                changed = True
    for s in steps_out:
        if s["outside"]:
            continue
        for f, via in s["inputs"]:
            if eff.get(f, "ready") in STARTABLE:
                continue
            if f in group.get(s["id"], ()) and s["own"] not in STARTABLE and by[f]["own"] in STARTABLE:
                continue  # f waits only because this step does: the circle is one group
            p = by[f]
            lab = W["step_label"] if via != ["screen"] else W["screen_step_label"]
            s["reasons"].append({"kind": "step", "id": f, "number": p["number"], "need": "earlier", "blocking": False,
                                 "level": "after", "text": W["that_step"].format(w=W[eff[f]]), "label": lab.format(s=p["label"]),
                                 "via": list(via), "verdict": eff[f]})
        sort_reasons(s["reasons"])
        s["verdict"] = eff[s["id"]] if RANK[eff[s["id"]]] > RANK[s["own"]] else s["own"]
        s["held"] = s["verdict"] not in STARTABLE if ix.c.get("start_policy") == "core_questions" else s["verdict"] == "answer"
    return steps_out


def unlock(ix, lang, steps):
    """For every open question: how many steps it touches (it is a reason of the step, or of a step before it) and
    how many would be "can be built now" if it alone were answered. Best first."""
    base = {s["id"]: s for s in steps if not s["outside"]}
    out = []
    for u in ix.units:
        uid = u["id"]
        direct = {sid for sid, s in base.items() if any(r["id"] == uid for r in s["reasons"])}
        touched = set(direct)
        changed = True
        while changed:
            changed = False
            for sid, s in base.items():
                if sid not in touched and any(r["kind"] == "step" and r["id"] in touched for r in s["reasons"]):
                    touched.add(sid)
                    changed = True
        if not touched:
            continue
        sim = {s["id"]: s for s in judge_steps(ix, lang, frozenset([uid])) if not s["outside"]}
        rel = [sid for sid in ix.ordered if sid in base and base[sid]["verdict"] not in STARTABLE
               and sim[sid]["verdict"] in STARTABLE]
        out.append({"question": uid, "number": u["n"], "touches": len(touched), "releases": len(rel),
                    "steps_released": rel, "steps_touched": [sid for sid in ix.ordered if sid in touched]})
        if ix.c.get("start_policy") == "core_questions":
            out[-1].update({"core": u["core"], "steps_direct": [sid for sid in ix.ordered if sid in direct],
                            "steps_waiting": [sid for sid in ix.ordered if sid in touched - direct]})
    out.sort(key=lambda x: (-x["releases"], -x["touches"], x["number"] or 0))
    return out


def unlock_sentence(ix, lang, rows):
    W = WORDS[lang]
    if not rows:
        return W["unlock_none"]
    best = rows[0]
    if ix.c.get("start_policy") == "core_questions" and lang == "ko":
        key = "core_unlock_best" if best["releases"] else "core_unlock_zero"
        return W[key].format(n=best["number"], r=best["releases"], m=best["touches"])
    if best["releases"]:
        one = {True: "step", False: "steps"}
        return W["unlock_best"].format(n=best["number"], r=best["releases"], m=best["touches"],
                                       rs=one[best["releases"] == 1], ms=one[best["touches"] == 1])
    return W["unlock_zero"].format(n=best["number"], m=best["touches"])


def judge(contract, lang=None):
    """Verdicts for every step and task. Deterministic."""
    lang = lang_of(contract, lang)
    ix = Index(contract)
    held = held_by(contract)
    steps_out = judge_steps(ix, lang)
    outside = [s for s in steps_out if s["outside"]]
    judged = [s for s in steps_out if not s["outside"]]
    core_policy = contract.get("start_policy") == "core_questions"
    order = ("ready", "proposed", "after", "answer") if core_policy else SHOW_ORDER
    tally = {v: sum(1 for s in judged if s["verdict"] == v) for v in order}
    ready_count = sum(tally.get(v, 0) for v in STARTABLE)
    tasks_out = []
    for t in ix.walk.get("tasks") or []:
        tid = t.get("id")
        mine = [s for s in judged if tid in s["tasks"]]
        is_held = tid in held
        verdict = "answer" if is_held else "ready"
        for s in mine:
            if RANK[s["verdict"]] > RANK[verdict]:
                verdict = s["verdict"]
        why = []
        for mid in held.get(tid, []):
            u = ix.unit_of.get(mid)
            why.append({"mismatch": mid, "question": u["id"] if u else mid, "number": u["n"] if u else None})
        tasks_out.append({"id": tid, "name": t.get("name", ""), "held": is_held, "held_by": why,
                          "verdict": verdict, "steps": [s["id"] for s in mine],
                          "steps_ready": [s["id"] for s in mine if s["verdict"] in STARTABLE],
                          "steps_held": [s["id"] for s in mine if s["held"]]})
    rows = unlock(ix, lang, steps_out)
    blockers = [r for r in rows if r.get("core", True)]
    sentence = ("core_sentence" if core_policy else "sentence") if ready_count else "sentence_zero"
    proj = contract.get("project") or {}
    result = {
        "contract": {"name": proj.get("name", ""), "version": (contract.get("version") or {}).get("number"),
                     "hash": canonicalize.contract_hash(contract)},
        "lang": lang,
        "verdicts": tally,
        "steps_judged": len(judged),
        "steps_ready": ready_count,
        "steps": steps_out,
        "outside": [s["id"] for s in outside],
        "tasks": tasks_out,
        "held_tasks": held_tasks(contract),
        "held_steps": [s["id"] for s in judged if s["held"]],
        "input_cycles": input_cycles(steps_out),
        "ready_steps": [s["id"] for s in judged if s["verdict"] in STARTABLE],
        "sentence": WORDS[lang][sentence].format(t=len(judged), n=ready_count),
        "unlock": blockers,
        "question_impact": rows if core_policy else [],
        "unlock_sentence": WORDS[lang]["no_core"] if core_policy and not blockers else unlock_sentence(ix, lang, blockers),
    }

    outcomes = {q['id']: option_judgments(contract, q['id'], lang) for q in Q.index(contract).values()
                if q.get('option_outcomes') and q.get('status') == 'open'}
    if outcomes:
        result['option_outcomes'] = outcomes
    return result


# ---------------------------------------------------------------------------
# The scope to build and its verification contract
# ---------------------------------------------------------------------------

def _evidence(ix, ids):
    out = []
    for e in ids:
        ex = ix.get(e)
        if e.startswith("EX-") and ex:
            out.append({"excerpt": e, "quote": ex.get("quote", "")})
    return out


def _decision(ix, did):
    d = ix.get(did)
    return {"decision": did, "title": d.get("title", ""), "choice": d.get("choice", ""), "status": d.get("status"),
            "bounds": d.get("bounds"), "evidence": _evidence(ix, d.get("evidence") or [])}


def _state_word(name, lang):
    ko = {"ready": "보일 때", "empty": "비었을 때", "load_error": "불러오지 못했을 때", "success": "성공했을 때",
          "validation_error": "입력이 잘못됐을 때", "failure": "실패했을 때", "duplicate": "같은 요청이 두 번 왔을 때",
          "pending": "처리 중일 때", "revisit": "다시 들어왔을 때"}
    en = {"ready": "shown", "empty": "empty", "load_error": "cannot load", "success": "succeeds",
          "validation_error": "input is wrong", "failure": "fails", "duplicate": "the same request comes twice",
          "pending": "in progress", "revisit": "the user comes back"}
    return (ko if lang == "ko" else en).get(name, name)


NOT_DECIDED = {"ko": "정해지지 않음", "en": "not decided"}


def _blank_text(ix, b, lang):
    """One line for a part an implementer needs: what it is, and what the contract says (or 'not decided')."""
    ko = lang == "ko"
    if b["kind"] == "screen_state":
        what = "%s: %s" % (ix.get(b["screen"]).get("name", ""), _state_word(b["state"], lang))
    elif b["kind"] == "recovery":
        st = ix.get(ix.get(b["transition"]).get("to"))
        what = ("실패 \"%s\" 뒤의 복구" if ko else "recovery after the failure \"%s\"") % st.get("name", "")
    elif b["kind"] == "retention":
        what = ("%s의 보존 기간" if ko else "how long %s is kept") % ix.get(b["store"]).get("label", "")
    elif b["kind"] == "result":
        if b.get("state"):
            what = ("사용자가 실패 \"%s\"를 아는 방법" if ko else "how the user learns the failure \"%s\"") % \
                ix.get(b["state"]).get("name", "")
        else:
            what = ("사용자가 결과 \"%s\"를 아는 방법" if ko else "how the user learns the result \"%s\"") % \
                ix.get(b["step"]).get("label", "")
    elif b["kind"] == "criterion":
        labels = [ix.get(e).get("label", "") for e in b.get("edges") or []]
        what = ("분기의 판정 기준: %s" if ko else "what decides the branch: %s") % " / ".join(x for x in labels if x)
    elif b["kind"] == "entry":
        e = ix.get(b["edge"])
        what = ("단계 \"%s\"에서 들어오는 길" if ko else "the way in from the step \"%s\"") % \
            ix.get(e.get("from")).get("label", "")
    elif b["kind"] == "empty":
        what = WORDS[lang]["field"][b["field"]]
    elif b.get("timing"):
        what = ("%s 동안의 안내" if ko else "notice while: %s") % ix.get(b["timing"]).get("name", "")
    else:
        what = ("%s의 내용" if ko else "content of: %s") % ix.get(b["movement"]).get("label", "")
    return what


def _ref_text(ix, ref):
    o = ix.get(ref)
    return o.get("question") or o.get("choice") or o.get("statement") or o.get("quote") or o.get("name") or \
        o.get("label") or ""


def _blank_answer(ix, b, lang):
    if b["status"] == "blank":
        return NOT_DECIDED[lang]
    if b["status"] == "registered" and ix.c.get("start_policy") == "core_questions":
        defaults = []
        for rid in b["refs"]:
            item = ix.get(rid)
            unit = ix.unit_of.get(rid)
            proposed = ix.get(unit["primary"].get("default_proposal")) if unit else item
            if proposed.get("status") == "proposed":
                defaults.append(proposed["choice"])
        if defaults:
            return " / ".join(_uniq(defaults))
    if b["kind"] == "screen_state":
        ref = b["refs"][0]
        o = ix.get(ref)
        return o.get("choice") or o.get("statement") or o.get("question") or ""
    if b["kind"] == "recovery":
        if b.get("end"):
            return b["end"]
        if b.get("recovery"):
            return ix.get(b["recovery"]).get("name", "")
        return NOT_DECIDED[lang]
    if b["kind"] == "retention":
        return (ix.get(b["store"]).get("retention") or {}).get("text", "")
    if b["kind"] in ("result", "criterion", "entry", "empty"):
        if b["status"] == "registered":
            return _ref_text(ix, b["refs"][0])
        if b["kind"] == "empty":
            return WORDS[lang]["none_set"]
        if b["kind"] == "result" and b.get("screens"):
            return ", ".join(ix.get(x).get("name", "") for x in b["screens"])
        if b["kind"] == "result" and b.get("movement"):
            return ix.get(b["movement"]).get("label", "")
        return "; ".join(_ref_text(ix, r) for r in b["refs"])
    if b.get("timing"):
        return (ix.get(b["timing"]).get("notice") or {}).get("says", "")
    return ix.get(b["movement"]).get("label", "")


def step_detail(ix, s, lang):
    """What one step needs, from the contract: screens with their blocks, rules, storage and processing, notices,
    what it takes from earlier steps, and for each empty field whether "none" is decided."""
    st = ix.get(s["id"])
    trs = s.get("transitions") or []
    f = fields_of(ix, st, trs, s["blanks"])
    screens = []
    for scr in f["screens"]:
        screens.append({"screen": scr["id"], "name": scr.get("name", ""),
                        "blocks": [{"kind": b.get("kind"), "label": b.get("label", ""), "open": b.get("open")}
                                   for b in scr.get("blocks") or []],
                        "states": [{"state": b["state"], "operation": b["operation"], "status": b["status"],
                                    "refs": b["refs"], "text": _blank_answer(ix, b, lang)}
                                   for b in s["blanks"] if b["kind"] == "screen_state" and b["screen"] == scr["id"]],
                        "not_specified": not scr.get("blocks")})
    used = [{"screen": scr["id"], "name": scr.get("name", ""), "owner": scr.get("step"),
             "owner_label": ix.get(scr.get("step")).get("label", "")} for scr in f["used_screens"]]
    rules = [_decision(ix, d) for d in f["rules"]]
    storage = [{"item": it["id"], "label": it.get("label", ""), "status": it.get("status"),
                "store": it.get("kind") == "store",
                "retention": (it.get("retention") or {}).get("text") if it.get("kind") == "store" else None}
               for it in f["storage"]]
    others = [{"item": it["id"], "label": it.get("label", ""), "steps": own,
               "step_labels": [ix.get(x).get("label", "") for x in own]} for it, own in f["others_work"]]
    moves = []
    srefs = set(st.get("refs") or []) | set(trs)
    for mv in ix.pic.get("data_flows") or []:
        if set(mv.get("refs") or []) & srefs:
            moves.append({"movement": mv["id"], "from": mv.get("from"), "to": mv.get("to"), "label": mv.get("label", "")})
    notices = [{"what": _blank_text(ix, b, lang), "text": _blank_answer(ix, b, lang), "status": b["status"],
                "refs": b["refs"]} for b in s["blanks"] if b["kind"] == "notice"]
    notices += [{"what": scr.get("name", ""), "text": b.get("label", ""),
                 "status": "registered" if b.get("open") and is_open(ix, b["open"]) else "settled",
                 "refs": [b["open"]] if b.get("open") else [], "screen": scr["id"]} for scr, b in f["notice_blocks"]]
    empty = {b["field"]: {"status": b["status"], "refs": b["refs"], "text": _blank_answer(ix, b, lang)}
             for b in s["blanks"] if b["kind"] == "empty"}
    parts = [{"kind": b["kind"], "what": _blank_text(ix, b, lang), "text": _blank_answer(ix, b, lang),
              "status": b["status"], "refs": b["refs"]} for b in s["blanks"]]
    detail = {"step": s["id"], "label": s["label"], "lane": ix.lanes.get(s["lane"], {}).get("label", ""),
            "number": s["number"], "screens": screens, "used_screens": used, "rules": rules, "storage": storage,
            "others_work": others,
            "movements": moves, "notices": notices, "empty": empty, "parts": parts}
    if ix.c.get("start_policy") == "core_questions":
        detail["proposals"] = [proposal_detail(ix.get(r["id"]), r["number"]) for r in s["reasons"]
                               if r["kind"] == "proposal"]
    return detail


def proposal_detail(decision, number):
    return {"decision": decision["id"], "number": number, "title": decision["title"], "choice": decision["choice"],
            "rationale": decision.get("rationale", ""), "rework": decision.get("rework", ""), "status": "proposed"}


def _steps_with(ix, judged, ids):
    ids = set(ids)
    return [s["id"] for s in judged if ids & (set(ix.get(s["id"]).get("refs") or []) | set(s.get("transitions") or []))]


def verification(ix, j, task, lang):
    """Checks a person can observe for one task: each done state, each failure path, each experience line of
    picture 4 that rests on the task's predictions. Each check names its basis and whether it can be checked in the
    scope that may start now."""
    ko = lang == "ko"
    judged = [s for s in j["steps"] if not s["outside"]]
    ready = set(j["ready_steps"])
    t = ix.get(task["id"])
    trans = t.get("transitions") or []
    out = []

    def now_of(steps):
        if not steps:
            return not task["held"]
        return all(s in ready for s in steps)

    for sid in t.get("done") or []:
        st = ix.get(sid)
        into = [tr for tr in trans if tr.get("to") == sid]
        basis = _uniq([r for tr in into for r in _comp_basis(ix, tr)])
        steps = _steps_with(ix, judged, [sid] + [tr["id"] for tr in into])
        out.append({"kind": "done", "state": sid,
                    "check": ("완료 상태 \"%s\"에 닿는다: %s" if ko else "Reaches the done state \"%s\": %s") % (
                        st.get("name", ""), "; ".join(tr.get("action", "") for tr in into)),
                    "basis": [b for b in basis if b.startswith(("DEC-", "EX-"))],
                    "evidence": _evidence(ix, _evidence_ids(ix, basis)), "steps": steps,
                    "now": now_of(steps) and not task["held"]})
    for st in t.get("states") or []:
        if st.get("kind") != "failure":
            continue
        into = [tr for tr in trans if tr.get("to") == st["id"]]
        end = st.get("end") or {}
        rec = []
        for tr in into:
            r = (tr.get("recovery") or {}).get("ref")
            if r:
                rec.append(ix.get(r))
        if end.get("reason"):
            how = end["reason"]
            basis = list(end.get("basis") or [])
        elif rec and all(r.get("kind") not in ("undecided", None) for r in rec):
            how = "; ".join(r.get("name", "") for r in rec)
            basis = [b for r in rec for b in r.get("basis") or []]
        else:
            how = NOT_DECIDED[lang]
            basis = [b for r in rec for b in r.get("basis") or []] + ([end["mismatch"]] if end.get("mismatch") else [])
        steps = _steps_with(ix, judged, [st["id"]] + [tr["id"] for tr in into])
        waits = [b for b in basis if is_open(ix, b)]
        out.append({"kind": "failure", "state": st["id"],
                    "check": ("실패 \"%s\" 뒤: %s" if ko else "After the failure \"%s\": %s") % (st.get("name", ""), how),
                    "basis": [b for b in basis if b.startswith(("DEC-", "EX-"))],
                    "evidence": _evidence(ix, _evidence_ids(ix, basis)), "steps": steps,
                    "now": now_of(steps) and not waits, "waits_on": waits})
    preds = {x.get("id"): x for x in ix.walk.get("predictions") or [] if x.get("task") == task["id"]}
    for ln in ix.pic.get("intent_links") or []:
        xs = [x for x in (ln.get("experience") or {}).get("refs") or [] if x in preds]
        if not xs:
            continue
        x = preds[xs[0]]
        path = x.get("path") or []
        steps = _steps_with(ix, judged, path)
        rule = (ln.get("rule") or {}).get("refs") or []
        waits = [r for r in list(rule) + list(ln.get("refs") or []) + list(x.get("hypotheses") or [])
                 if is_open(ix, r)]
        out.append({"kind": "experience", "line": ln["id"], "prediction": x["id"],
                    "check": ("경험 \"%s\": %s" if ko else "Experience \"%s\": %s") % (
                        (ln.get("experience") or {}).get("label", ""), (x.get("detail") or {}).get("verify", "")),
                    "intent": (ln.get("intent") or {}).get("label", ""), "alignment": ln.get("alignment"),
                    "basis": [r for r in rule if r.startswith(("DEC-", "EX-"))],
                    "evidence": _evidence(ix, _evidence_ids(ix, rule + list((ln.get("intent") or {}).get("refs") or []))),
                    "steps": steps, "now": now_of(steps) and not waits, "waits_on": _uniq(waits)})
    return out


def _comp_basis(ix, tr):
    out = []
    for k in ("screen", "data", "permission", "time", "recovery"):
        r = (tr.get(k) or {}).get("ref")
        if r:
            out += ix.get(r).get("basis") or []
    return out


def _evidence_ids(ix, ids):
    """Excerpts behind ids: an excerpt itself, the evidence of a decision, the excerpts of a requirement."""
    out = []
    for i in ids:
        if i.startswith("EX-"):
            out.append(i)
        elif i.startswith("DEC-") and not is_open(ix, i):
            out += ix.get(i).get("evidence") or []
        elif i.startswith("REQ-"):
            out += ix.get(i).get("excerpts") or []
    return _uniq(out)


def scope(contract, lang=None):
    """judge() plus, for every task, the steps that may start (with what they need), the steps left out and why,
    and the verification contract."""
    j = judge(contract, lang)
    lang = j["lang"]
    ix = Index(contract)
    by = {s["id"]: s for s in j["steps"]}
    out_tasks = []
    placed = set()
    for t in j["tasks"]:
        own = [sid for sid in t["steps"] if by[sid]["task"] == t["id"]]
        placed.update(own)
        out_tasks.append({
            "task": t["id"], "name": t["name"], "held": t["held"], "held_by": t["held_by"], "verdict": t["verdict"],
            "whole": (not t["held"]) and all(by[sid]["verdict"] in STARTABLE for sid in t["steps"]),
            "steps": [step_detail(ix, by[sid], lang) for sid in own if by[sid]["verdict"] in STARTABLE],
            "verification": verification(ix, j, t, lang),
        })
    loose = [s for s in j["steps"] if not s["outside"] and s["id"] not in placed]
    if loose:
        out_tasks.append({"task": None, "name": WORDS[lang]["no_task"], "held": False, "held_by": [],
                          "verdict": max((s["verdict"] for s in loose), key=lambda v: RANK[v]),
                          "whole": False,
                          "steps": [step_detail(ix, s, lang) for s in loose if s["verdict"] in STARTABLE],
                          "verification": []})
    excluded = []
    for s in j["steps"]:
        if s["outside"] or s["verdict"] in STARTABLE:
            continue
        excluded.append({"step": s["id"], "label": s["label"], "task": s["task"], "verdict": s["verdict"],
                         "held": s["held"], "reasons": [dict(r) for r in s["reasons"]]})
    j["scope"] = out_tasks
    j["excluded"] = excluded
    j["outside_steps"] = [{"step": s["id"], "label": s["label"], "lane": ix.lanes.get(s["lane"], {}).get("label", "")}
                          for s in j["steps"] if s["outside"]]
    return j


# ---------------------------------------------------------------------------
# Text for a person
# ---------------------------------------------------------------------------

def reason_words(r, lang):
    W = WORDS[lang]
    word = W[r["need"]]
    if r.get("blocking"):
        word = "%s, %s" % (word, W["blocking"])
    if r["kind"] == "blank":
        return "%s (%s: %s)" % (r["label"], word, r["text"])
    return "%s (%s)" % (r["label"], word)


def question_text(contract, qid):
    """The question a person reads for a question unit: its question, or the first sentence of a mismatch's basis."""
    o = Q.index(contract).get(qid) or {}
    if o.get("question"):
        return " ".join(o["question"].split())
    m = re.search(r"[.?!\u3002](?=\s|$)", o.get("basis") or "")
    return (o.get("basis") or "")[:m.end()] if m else (o.get("basis") or "")


def as_text(j, contract=None):
    """The judgment for a person. With the contract, the question of the unlock sentence follows it on its own line."""
    lang = j["lang"]
    W = WORDS[lang]
    c = j["contract"]
    out = [W["head"].format(name=c["name"], v=c["version"], h=c["hash"])]
    parts = [W["tally_part"].format(w=W[v], n=n) for v, n in j["verdicts"].items()]
    out.append(W["tally"].format(t=j["steps_judged"], parts=", ".join(parts)))
    out.append(j["unlock_sentence"])
    if contract is not None and j["unlock"] and j["unlock"][0].get("number"):
        q = question_text(contract, j["unlock"][0]["question"])
        if q:
            out.append(W["unlock_q"].format(n=j["unlock"][0]["number"], q=q))
    if j["outside"]:
        by = {s["id"]: s for s in j["steps"]}
        out.append(W["outside"].format(n=len(j["outside"]), names=", ".join(by[s]["label"] for s in j["outside"])))
    by = {s["id"]: s for s in j["steps"]}
    for g in j.get("input_cycles") or []:
        out.append(W["cycle"].format(names=", ".join(by[x]["label"] for x in g)))
    done = set()
    for t in j["tasks"]:
        if t["held"]:
            why = ", ".join(W["question"].format(n=h["number"]) for h in t["held_by"])
            out.append(W["task_held"].format(name=t["name"], why=why))
        else:
            out.append(W["task_free"].format(name=t["name"], w=W[t["verdict"]]))
        for sid in t["steps"]:
            if by[sid]["task"] != t["id"]:
                continue
            done.add(sid)
            out.append(_step_line(by[sid], lang))
    rest = [s for s in j["steps"] if not s["outside"] and s["id"] not in done]
    if rest:
        out.append(W["no_task"] + ":")
        out += [_step_line(s, lang) for s in rest]
    return "\n".join(out)


def _step_line(s, lang):
    W = WORDS[lang]
    line = W["step"].format(label=s["label"], w=W[s["verdict"]])
    if s["reasons"]:
        line += W["step_why"].format(why=", ".join(reason_words(r, lang) for r in s["reasons"]))
    return line


def main(argv=None):
    ap = argparse.ArgumentParser(description="Judge where building may start.")
    ap.add_argument("contract")
    ap.add_argument("--json", action="store_true", help="print the judgment, the scope and the checks as JSON")
    ap.add_argument("--lang", choices=sorted(WORDS), help="language of the text (default: from the project name)")
    args = ap.parse_args(argv)
    try:
        with open(args.contract, encoding="utf-8") as f:
            contract = json.load(f)
    except (IOError, OSError, ValueError) as exc:
        print("uigwe start scope: cannot read contract: %s" % exc, file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(scope(contract, args.lang), ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(as_text(judge(contract, args.lang), contract))
    return 0


def option_judgments(contract, question_id, lang=None):
    """Additional existing startable steps for each explicitly declared outcome."""
    import option_outcomes
    lang = lang_of(contract, lang)
    base = judge_steps(Index(contract), lang)
    held = {step['id'] for step in base if not step['outside'] and step['verdict'] not in STARTABLE}
    results = []
    for candidate in option_outcomes.simulations(contract, question_id):
        steps = judge_steps(Index(candidate), lang)
        released = [s['id'] for s in steps if s['id'] in held and s['verdict'] in STARTABLE]
        results.append(dict(releases=len(released), steps_released=released))
    return results

if __name__ == "__main__":
    sys.exit(main())
