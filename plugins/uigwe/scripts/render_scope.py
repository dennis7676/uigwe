"""The section "Where building may start" of the Uigwe page.

Only the drawing lives here. The verdicts come from start_scope.py (judge and step_detail); this module turns them
into HTML and adds nothing. To change the form of the section, change this module only.

Standard library only, Python 3.9 compatible. No JavaScript, no network.
"""
import html
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import start_scope as S  # noqa: E402
import build_handoff as B

SECTION_ID = "scope"

PROPOSALS = {
    "ko": {"title": "제안 묶음", "note": "원문에 없는 항목의 기본값입니다. 바꿀 제안의 번호와 수정할 내용을 알려 주세요.",
           "topics": {"ui": "화면과 안내", "design": "표시 규칙", "structure": "저장 구조", "backend": "서비스 처리", "scope": "서비스 범위"},
           "count": "{n}건", "more": " 외 {n}건", "reason": "제안 근거"},
    "en": {"title": "Proposals by topic", "note": "These are defaults supplied by the agent. Reply with the number and correction for any proposal you want to change.",
           "topics": {"ui": "Screens and messages", "design": "Display rules", "structure": "Storage", "backend": "Processing", "scope": "Service scope"},
           "count": "{n} proposals", "more": " and {n} more", "reason": "Reason"},
}

CORE_KEYS = {
    "ko": ("바로 착수할 수 있음은 착수를 보류하는 항목이 없는 단계입니다.",
           "제안대로 구현은 표시된 기본값으로 착수하며, 구현 뒤 다시 확인합니다.",
           "답을 받아야 착수는 핵심 질문의 답이 필요하거나 등록되지 않은 빈칸이 있는 단계입니다.",
           "앞 단계가 풀리면 착수는 보류된 앞 단계의 산출물이 필요한 단계입니다."),
    "en": ("Can be built now means the step has no hold.",
           "Build with proposals means use the defaults shown and review them after building.",
           "Needs an answer first means a core question is open or a blank awaits registration.",
           "Build after an earlier step means the step needs an output from a held step."),
}

CRITERIA = {"ko": "판정 기준", "en": "Readiness criteria"}

TEXT = {
    "ko": {
        "title": "착수 범위",
        "note": "단계마다 쓰는 화면, 규칙, 저장과 처리, 그 단계에 연결된 정할 일을 놓고, 지금 만들 수 있는지 한 칸으로 판정했습니다.",
        "key": ("\"답을 받아야\": 기획이 필요한 질문이나 착수를 막는 질문이 연결되면(그 질문을 기다리는 제안도), "
                "또는 질문 없이 비어 있는 칸이 있으면.",
                "\"선택지를 고르면\": 선택 질문만 연결되면.",
                "\"제안을 확인하면\": 제안이나 가설만 연결되면.",
                "\"앞 단계가 풀리면\": 그 단계에는 연결된 것이 없는데 그 단계가 쓰는 앞 단계(그림 1 의 선, 쓰는 화면, "
                "읽는 저장 대상을 만드는 단계)가 바로 착수할 수 없으면.",
                "\"바로\": 아무것도 연결되지 않으면."),
        "key_outside": "서비스 밖 단계는 판정하지 않고 만들지 않습니다.",
        "held_tasks": "보류된 과업: {names}.",
        "held_tasks_more": "보류된 과업 안에서도 연결된 정할 일이 없는 단계는 착수할 수 있습니다.",
        "qsum_h": "어느 질문부터 답하면 되는가",
        "qsum_note": "막대 길이는 그 질문에 연결된 단계 수입니다(앞 단계를 기다리는 단계 포함). 질문 하나만 해결한다고 가정한 수치이며 안별 결과는 질문 카드에서 확인합니다.",
        "qsum_line": "연결된 단계 {t}개",
        "qsum_rel": "답하면 {r}단계 바로 착수",
        "qsum_more": "나머지 질문 {n}건",
        "count": {"question": "질문 {n}건", "proposal": "확인할 제안 {n}건", "hypothesis": "확인할 가설 {n}건",
                  "blank": "질문 없는 빈칸 {n}개", "step": "기다리는 앞 단계 {n}개"},
        "count_none": "연결된 정할 일 없음",
        "own_h": "이 단계 자체의 이유",
        "wait_h": "앞 단계 때문에 기다리는 이유",
        "reasons": "이유 보기",
        "no_held": "보류된 과업이 없습니다.",
        "cols": ("단계", "화면", "규칙", "저장과 처리", "이 단계의 정할 일", "착수"),
        "none": "없음", "not_specified": "정해지지 않음", "outside": "서비스 밖, 만들지 않음",
        "outside_v": "판정 안 함",
        "tally": "{n}단계",
        "ovc": "보류 {n}단계",
        "need": {"planning": "기획 필요", "choice": "선택 필요", "check": "확인 필요", "unasked": "질문 없음",
                 "earlier": "그 단계를 기다림"},
        "waits": "{a}의 답을 기다림",
        "status": {"decided": "정해짐", "proposed": "제안", "open": "정해지지 않음", "not_specified": "정해지지 않음"},
        "no_flow": "그림 1 자료가 없어 단계별 판정을 할 수 없습니다.",
    },
    "en": {
        "title": "Where building may start",
        "note": "For each step: the screens, rules, storage and processing it uses and what is open in it, then one "
                "verdict on whether it can be built now.",
        "key": ("\"needs an answer first\": a question that needs planning or blocks the build (or a proposal that "
                "waits on one), or a field left empty with no question.",
                "\"build after a choice\": only questions with options.",
                "\"build after confirming\": only proposals or assumptions.",
                "\"build after an earlier step\": nothing open of its own, and an earlier step (a line of picture 1, "
                "a screen it uses, the step that makes a store it reads) cannot be built now.",
                "\"can be built now\": nothing open."),
        "key_outside": "Steps outside the service are not judged and not built.",
        "held_tasks": "Tasks on hold: {names}.",
        "held_tasks_more": "Steps of a held task that nothing open touches can still be built.",
        "qsum_h": "Which question to answer first",
        "qsum_note": "The bar is the number of steps the question touches (steps that wait for an earlier step included). "
                     "Answering from the top widens the build the most.",
        "qsum_line": "touches {t} steps",
        "qsum_rel": "answering it lets {r} be built now",
        "qsum_more": "{n} more questions",
        "count": {"question": "{n} question(s)", "proposal": "{n} proposal(s) to confirm",
                  "hypothesis": "{n} assumption(s) to check", "blank": "{n} blank(s) no question asks",
                  "step": "waits for {n} earlier step(s)"},
        "count_none": "nothing open",
        "own_h": "Reasons of this step",
        "wait_h": "Waiting for earlier steps",
        "reasons": "Show the reasons",
        "no_held": "No task is on hold.",
        "cols": ("Step", "Screens", "Rules", "Storage and processing", "Open in this step", "Start"),
        "none": "none", "not_specified": "not decided", "outside": "outside the service, not built",
        "outside_v": "not judged",
        "tally": "{n}",
        "ovc": "On hold: {n}",
        "need": {"planning": "needs planning", "choice": "needs a choice", "check": "needs checking",
                 "unasked": "no question asks it", "earlier": "waits for that step"},
        "waits": "waits on {a}",
        "status": {"decided": "decided", "proposed": "proposal", "open": "not decided",
                   "not_specified": "not decided"},
        "no_flow": "Picture 1 has no material, so steps cannot be judged.",
    },
}

CSS = """
.sc-tally{display:flex;flex-wrap:wrap;gap:6px 18px;margin:6px 0;font-size:15px}
.sc-key{color:var(--muted)}
.sc-keys{margin:2px 0 4px;padding-left:1.4em}
.sc-keys li{margin:0 0 2px}
.sc-tally span{display:inline-flex;align-items:center;gap:6px}
.v{display:inline-block;font-size:14px;font-weight:600;padding:0 7px;border-radius:2px;border:1px solid;white-space:nowrap}
.v.ready{color:var(--fg);border-color:var(--line)}
.v.confirm{color:var(--warn);border-color:var(--warn);border-style:dashed}
.v.choose{color:var(--warn);border-color:var(--warn)}
.v.answer{color:var(--bg);background:var(--warn);border-color:var(--warn)}
.v.after{color:var(--warn);border-color:var(--warn);border-style:dotted}
.sc-unlock{font-weight:600}
.qs-sum{margin:8px 0 10px}
.qs-sum h3{font-size:15px;margin:0 0 2px}
.qs-sum ol{list-style:none;margin:4px 0;padding:0}
.qs-sum li{display:grid;grid-template-columns:minmax(0,26em) minmax(0,1fr);gap:2px 10px;align-items:center;margin:0 0 4px;font-size:14px}
.qs-sum .qt{overflow-wrap:anywhere}
.qs-sum .qb{display:flex;align-items:center;gap:8px;min-width:0}
.qs-sum .bar{display:inline-block;height:10px;background:var(--warn);flex:none}
.qs-sum .bar.choice{background:none;border:1px solid var(--warn);height:8px}
.qs-sum .qn{color:var(--muted);flex:1 1 7em;min-width:0;overflow-wrap:anywhere}
.sc-one{font-weight:600}
table.sc details{margin:3px 0 0}
table.sc details summary{font-size:13px;color:var(--muted)}
table.sc h4{font-size:13px;margin:4px 0 2px;color:var(--muted)}
@media (max-width:800px){.qs-sum li{grid-template-columns:1fr}}
.tag.tagb{border:1px solid var(--warn);color:var(--warn);background:none}
.tag.tags{border:1px dotted var(--warn);color:var(--warn);background:none}
.v.out{color:var(--muted);border-color:var(--guide)}
table.sc{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0;table-layout:fixed}
table.sc th,table.sc td{border-bottom:1px solid var(--guide);padding:5px 6px;text-align:left;vertical-align:top}
table.sc th{color:var(--muted);font-weight:600;border-bottom:1px solid var(--line)}
table.sc th:nth-child(1){width:14%}table.sc th:nth-child(5){width:26%}table.sc th:nth-child(6){width:15%}
table.sc td .v{white-space:normal}
table.sc td .tag{white-space:normal;overflow-wrap:anywhere}
table.sc td.st{font-weight:600;font-size:15px}
table.sc td.st small{display:block;font-weight:400;font-size:14px;color:var(--muted)}
table.sc ul{margin:0;padding:0;list-style:none}
table.sc li{margin:0 0 3px}
table.sc li.d::before,table.sc li.p::before,table.sc li.o::before{content:"";display:inline-block;width:8px;
 height:8px;margin-right:6px}
table.sc li.d::before{background:var(--line)}
table.sc li.p::before{border:1px dashed var(--warn)}
table.sc li.o::before{border:1px solid var(--warn)}
table.sc .none{color:var(--muted)}
table.sc tr.outside td{color:var(--muted)}
@media (max-width:800px){table.sc,table.sc thead,table.sc tbody,table.sc tr,table.sc td{display:block;width:100%}
 table.sc thead{display:none}table.sc tr{border:1px solid var(--guide);border-radius:3px;padding:6px 8px;margin:0 0 8px}
 table.sc td{border:0;padding:2px 0}
 table.sc td[data-h]::before{content:attr(data-h);display:block;font-size:13px;color:var(--muted);font-weight:600}}
"""


CORE_CSS = """
.v.proposed{color:var(--warn);border-color:var(--warn);border-style:dashed}
.proposal-groups{margin:16px 0 20px}
.proposal-groups h3{margin:0 0 4px}
.proposal-group{border:1px dashed var(--guide);padding:6px 10px;margin:7px 0;overflow-wrap:anywhere}
.proposal-group summary{cursor:pointer;line-height:1.5}
.proposal-group summary span{display:block;color:var(--muted);font-size:14px}
.proposal-group ul{list-style:none;padding:0;margin:10px 0 0}
.proposal-group li{padding:8px 0;border-top:1px solid var(--guide)}
.proposal-group li p{margin:2px 0;font-size:14px}
.round-impact{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:8px;align-items:center;margin:10px 0}
.round-impact div,.q .option-effects li{border:1px solid var(--guide);border-radius:5px;padding:8px 10px;overflow-wrap:anywhere}
.round-impact div:first-child{border-color:var(--warn)}
.round-impact ul{display:flex;flex-wrap:wrap;gap:4px;margin:4px 0 0;padding:0;list-style:none}
.round-impact div span,.round-impact li{font-size:14px;color:var(--muted);display:block}
.round-impact li{border:1px solid var(--guide);border-radius:3px;padding:0 5px}
.q.compare-options{grid-column:1/-1}
.q .option-effects{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,13em),1fr));list-style:none;padding:0;gap:8px}
.q .option-effects li{margin:0}
@media (max-width:520px){.round-impact{grid-template-columns:1fr;gap:4px}.round-impact>span{justify-self:center;transform:rotate(90deg)}}
@media (max-width:800px){.core-readiness .sc tbody tr{display:flex;flex-direction:column}
 .core-readiness .sc td.st{order:-2}.core-readiness .sc td:last-child{order:-1;margin-bottom:6px}}
"""


def esc(t):
    return html.escape(t or "", quote=False)


def attr(t):
    return html.escape(t or "", quote=True)


def href_of(r):
    return "#%s%d" % ({"question": "q", "proposal": "p", "hypothesis": "h"}[r["kind"]], r["number"] or 0)


def tag(r, lang):
    """The orange tag of a question, proposal or assumption, in the page's own form. A blank no question asks and
    an earlier step have no card: their tag is not a link."""
    X = TEXT[lang]
    if r["kind"] in ("blank", "step"):
        cls = "tag tagb" if r["kind"] == "blank" else "tag tags"
        return '<span class="%s">%s, %s</span>' % (cls, esc(r["label"]), esc(X["need"][r["need"]]))
    cls = {"planning": "tag tagf", "choice": "tag tago", "check": "tag tagd"}[r["need"]]
    return '<a class="%s" href="%s">%s, %s</a>' % (cls, href_of(r), esc(r["label"]), esc(X["need"][r["need"]]))


def tally(j, lang):
    W = S.WORDS[lang]
    X = TEXT[lang]
    return '<p class="sc-tally">%s</p>' % "".join(
        '<span><span class="v %s">%s</span>%s</span>' % (v, esc(W[v]), esc(X["tally"].format(n=j["verdicts"][v])))
        for v in ("answer", "choose", "confirm", "after", "proposed", "ready") if j["verdicts"].get(v))


def proposal_groups(contract, lang, anchor=""):
    X = PROPOSALS[lang]
    numbers = S.Q.display_numbers(contract)["proposal"]
    groups = {}
    for d in sorted(contract.get("decisions") or [], key=lambda d: numbers.get(d["id"], 0)):
        if d["status"] == "proposed":
            groups.setdefault(d["component"], []).append(d)
    if not groups:
        return ""
    id_attr = ' id="%s"' % attr(anchor) if anchor else ""
    out = ['<div class="proposal-groups"%s><h3>%s</h3><p class="agg sc-key">%s</p>' % (
        id_attr, esc(X["title"]), esc(X["note"]))]
    for topic, label in X["topics"].items():
        items = groups.get(topic)
        if not items:
            continue
        count = X["count"].format(n=len(items))
        brief = " / ".join(B.clean(d["title"]) for d in items[:2])
        if len(items) > 2:
            brief += X["more"].format(n=len(items) - 2)
        out.append('<details class="proposal-group"><summary><b>%s (%s)</b><span>%s</span></summary><ul>' % (
            esc(label), esc(count), esc(brief)))
        for d in items:
            n = numbers[d["id"]]
            link = S.WORDS[lang]["proposal"].format(n=n)
            out.append('<li><a class="tag tagd" href="#p%d">%s</a> <b>%s</b><p>%s</p><p>%s: %s</p><p>%s: %s</p></li>' % (
                n, esc(link[:1].upper() + link[1:]), esc(B.clean(d["title"])), esc(B.clean(d["choice"])),
                esc(X["reason"]), esc(B.clean(d.get("rationale"))), esc(B.PROPOSAL_WORDS[lang]["rework"]),
                esc(B.clean(d.get("rework")))))
        out.append('</ul></details>')
    out.append('</div>')
    return "".join(out)


def summary(j):
    """The first sentence of the section, also shown in the overview at the top."""
    return j["sentence"] + "."


def ov_count(j, lang):
    return TEXT[lang]["ovc"].format(n=len(j["held_steps"]))


def _list(items, lang):
    X = TEXT[lang]
    if not items:
        return '<span class="none">%s</span>' % esc(X["none"])
    return "<ul>%s</ul>" % "".join('<li class="%s">%s</li>' % (c, t) for c, t in items)


def step_line(s, lang):
    """One line for a step, counted from its reasons: "질문 3건, 확인할 제안 1건, 기다리는 앞 단계 2개"."""
    X = TEXT[lang]
    n = {}
    for r in s["reasons"]:
        n[r["kind"]] = n.get(r["kind"], 0) + 1
    parts = [X["count"][k].format(n=n[k]) for k in ("question", "proposal", "hypothesis", "blank", "step") if n.get(k)]
    return ", ".join(parts) if parts else X["count_none"]


QSUM_SHOWN = 3


def question_summary(contract, j, lang):
    """The questions that touch steps, most released and touched first (start_scope.unlock), each with a bar as
    long as the number of steps it touches."""
    X = TEXT[lang]
    rows = [u for u in j.get("unlock") or [] if u["touches"]]
    if not rows:
        return ""
    meta = {}
    for st in j["steps"]:
        for r in st["reasons"]:
            if r["kind"] == "question":
                meta.setdefault(r["id"], r)
    total = max(1, j["steps_judged"])

    def li(u, compact=True):
        r = meta.get(u["question"])
        number = S.WORDS[lang]["question"].format(n=u["number"])
        text = r["text"] if r else S.question_text(contract, u["question"])
        title = '<a href="#q%d" title="%s">%s</a>' % (u["number"], attr(text), esc(number))
        full_title = tag(r, lang) + " " + esc(text) if r else title + " " + esc(text)
        cls = "bar choice" if r and r["need"] == "choice" else "bar"
        num = X["qsum_line"].format(t=u["touches"])
        if u["releases"]:
            rel = "답하면 {r}단계 더 착수" if u.get("core") and lang == "ko" else X["qsum_rel"]
            num += ", " + rel.format(r=u["releases"])
        return ('<li><span class="qt">%s</span><span class="qb"><span class="%s" style="width:%.1f%%"></span>'
                '<span class="qn">%s</span></span></li>' % (title if compact else full_title, cls, 55.0 * u["touches"] / total, esc(num)))
    head = rows[:QSUM_SHOWN]
    rest = rows[QSUM_SHOWN:]
    out = ['<div class="qs-sum"><h3>%s</h3><ol>%s</ol>' % (esc(X["qsum_h"]), "".join(li(u) for u in head))]
    ordering = ("질문 해결 가정: 더 착수할 단계 수, 연결 단계 수 순입니다. 이번 회차는 중요도 순입니다. 찬 막대는 기획 필요, 빈 막대는 선택 필요입니다." if lang == 'ko' else
                "Assuming each question is resolved: ordered by additional startable steps, then affected steps. The round uses importance order. Filled bars mean planning; empty bars mean a choice.")
    out.append('<p class="agg sc-key">%s</p>' % esc(ordering))
    guide = '<p class="agg sc-key">%s</p>' % esc(X["qsum_note"])
    if rest:
        guide += "<ol>%s</ol>" % "".join(li(u, compact=False) for u in rest)
    label = (X["qsum_more"].format(n=len(rest)) if rest else
             ("막대 읽는 법" if lang == "ko" else "How to read the bars"))
    out.append('<details><summary>%s</summary>%s</details></div>' % (esc(label), guide))
    return "".join(out)


def row(s, d, lang, by_label, defaults=None):
    X = TEXT[lang]
    W = S.WORDS[lang]
    num = '<span class="nb">%d</span>' % s["number"] if s["number"] else ""
    who = esc(d["lane"]) if d else ""
    if s["outside"]:
        who = "%s, %s" % (who, esc(X["outside"])) if who else esc(X["outside"])
    cells = ['<td class="st">%s%s<small>%s</small></td>' % (num, esc(s["label"]), who)]
    if s["outside"] or d is None:
        for h in X["cols"][1:5]:
            cells.append('<td data-h="%s"><span class="none">%s</span></td>' % (attr(h), esc(X["none"])))
        cells.append('<td data-h="%s"><span class="v out">%s</span></td>' % (attr(X["cols"][5]), esc(X["outside_v"])))
        return '<tr data-step="%s" class="outside">%s</tr>' % (attr(s["id"]), "".join(cells))
    scr = [("d", '<a href="#%s">%s</a>' % (attr(x["screen"]), esc(x["name"])) +
            (" (%s)" % esc(X["not_specified"]) if x["not_specified"] else ""))
           for x in d["screens"]]
    scr.extend(("d", '<a href="#%s">%s</a>' % (attr(x["screen"]), esc(x["name"]))) for x in d["used_screens"])
    rules = [("d", esc(r["title"])) for r in d["rules"]]
    store = [({"decided": "d", "proposed": "p"}.get(it["status"], "o"),
              esc(it["label"]) + ("" if it["status"] == "decided" else " (%s)" % esc(X["status"][it["status"]])))
             for it in d["storage"]]
    store.extend(("", esc(mv["label"])) for mv in d["movements"])
    own, wait = [], []
    for r in s["reasons"]:
        line = tag(r, lang) + " " + esc(r["text"])
        default, label = (defaults or {}).get(r['id'], (None, None))
        if default:
            text = ('기본값: %s 적용 중' if lang == 'ko' else 'Default: %s in use') % label
            line += " (%s)" % esc(text)
        if r.get('waits_on') and r['waits_on'] != default:
            line += " (%s)" % esc(X['waits'].format(a=by_label.get(r['waits_on'], '')))
        (wait if r["kind"] == "step" else own).append(line)
    if s["reasons"]:
        parts = []
        for h, lst in ((X["own_h"], own), (X["wait_h"], wait)):
            if lst:
                parts.append("<h4>%s</h4><ul>%s</ul>" % (esc(h), "".join("<li>%s</li>" % x for x in lst)))
        open_cell = '<span class="sc-one">%s</span><details><summary>%s</summary>%s</details>' % (
            esc(step_line(s, lang)), esc(X["reasons"]), "".join(parts))
    else:
        open_cell = '<span class="none">%s</span>' % esc(X["count_none"])
    for h, body in zip(X["cols"][1:5], (_list(scr, lang), _list(rules, lang), _list(store, lang), open_cell)):
        cells.append('<td data-h="%s">%s</td>' % (attr(h), body))
    cells.append('<td data-h="%s"><span class="v %s">%s</span></td>' % (attr(X["cols"][5]), s["verdict"],
                                                                       esc(W[s["verdict"]])))
    return '<tr data-step="%s">%s</tr>' % (attr(s["id"]), "".join(cells))


def step_details(index, steps, lang):
    return {step["id"]: S.step_detail(index, step, lang) for step in steps if not step["outside"]}


def proposal_defaults(contract, lang):
    numbers = S.Q.display_numbers(contract)['proposal']
    index = S.Q.index(contract)
    return {question['id']: (question['default_proposal'], S.WORDS[lang]['proposal'].format(
                n=numbers[question['default_proposal']]))
            for question in contract.get('open_items', [])
            if question.get('default_proposal') in numbers
            and index[question['default_proposal']].get('status') == 'proposed'}


def step_table(steps, details, lang, *, defaults=None):
    head = "".join("<th>%s</th>" % esc(h) for h in TEXT[lang]["cols"])
    rows = []
    for step in steps:
        labels = {r["id"]: r["label"] for r in step["reasons"]}
        rows.append(row(step, details.get(step["id"]), lang, labels, defaults))
    return '<table class="sc"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (head, "".join(rows))


def render(contract, lang, *, judgment=None):
    """(html of the section, summary sentence, overview count). The section starts with its summary."""
    X = TEXT[lang]
    j = judgment if judgment is not None else S.judge(contract, lang)
    core_policy = contract.get("start_policy") == "core_questions"
    out = ['<section class="figsec%s" id="%s"><h2>%s</h2>' % (
        " core-readiness" if core_policy else "", SECTION_ID, esc(X["title"]))]
    if not j["steps"]:
        out.append('<p class="m">%s</p></section>' % esc(X["no_flow"]))
        return "\n".join(out), None, None
    held = [t for t in j["tasks"] if t["held"]]
    names = ", ".join('"%s"' % t["name"] for t in held)
    held_text = X["no_held"]
    if held:
        held_text = X["held_tasks"].format(names=names)
        if j["steps_ready"] and not core_policy:
            held_text += " " + X["held_tasks_more"]
    keys = CORE_KEYS[lang] if core_policy else X["key"]
    criteria = '<ul class="sc-keys">%s</ul>%s' % ("".join("<li>%s</li>" % esc(k) for k in keys), esc(X["key_outside"]))
    out.append('<p class="sum">%s</p>' % esc(summary(j)))
    pending = sum(len(r.get('pending_followups', [])) + len(r.get('pending_work', [])) for r in contract.get('rounds', []))
    if pending:
        out.append('<p class="w">%s</p>' % esc(('후속 질문과 추가 작업 %d건은 미판정입니다. 아래 수치는 기존 단계만 계산합니다.' if lang == 'ko' else
                                               '%d follow-up questions and work items remain unassessed. Counts below cover existing steps only.') % pending))
    out.append(question_summary(contract, j, lang))
    table_label = ("{n}단계 상세 판정표" if lang == "ko" else "Detailed assessment for {n} steps")
    out.append('<details class="scope-details"><summary>%s</summary>' % esc(table_label.format(n=j["steps_judged"])))
    if j['outside']:
        out.append('<p class="m">%s</p>' % esc(('서비스 밖 %d단계는 별도 표시하며 착수 단계 수에서 제외합니다.' if lang == 'ko' else
                                               '%d outside steps are listed separately and excluded from build counts.') % len(j['outside'])))
    out.append(tally(j, lang))
    out.append('<p class="sc-unlock">%s</p>' % esc(j["unlock_sentence"]))
    out.append('<p class="agg sc-key">%s</p>' % esc(held_text))
    if not core_policy:
        out.append('<p class="agg sc-key">%s</p>' % esc(X["note"]))
    out.append('<h3>%s</h3>%s' % (esc(CRITERIA[lang]), criteria))
    steps = j["steps"]
    out.append(step_table(steps, step_details(S.Index(contract), steps, lang), lang,
                          defaults=proposal_defaults(contract, lang)))
    if core_policy:
        out.append(proposal_groups(contract, lang, "scope-proposals"))
    out.append("</details></section>")
    return "\n".join(out), summary(j), ov_count(j, lang)
