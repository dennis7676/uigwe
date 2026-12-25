"""The section "Build result" of the Uigwe page, and the observation text of picture 4.

Only the drawing lives here. The verdicts come from compare_build.py; this module turns them into HTML and adds
nothing. A contract without observations gets no section, and picture 4 stays as it is.

Standard library only, Python 3.9 compatible. No JavaScript, no network. The body names no internal id.
"""
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import compare_build as C  # noqa: E402

SECTION_ID = "build"
INLINE_IDS = re.compile(r"\s*\((?:[A-Z]+-\d+)(?:\s*,\s*[A-Z]+-\d+)*\)|\b[A-Z]+-\d+\b")

TEXT = {
    "ko": {
        "title": "구현 결과",
        "virtual": "가상 관찰 자료입니다. 실제 구현을 관찰한 기록이 아닙니다.",
        "note": ("과업마다 확인 항목을 두 가지로 따로 판정했습니다. 계약 준수는 계약대로 만들었는가, 목적 달성은 사용자의 "
                 "의도가 이루어졌는가입니다. 가설이나 제안에 기대는 의도 줄은 사용자 관찰 없이 달성이 되지 않습니다. "
                 "시행 횟수는 그 조건에서 확인한 횟수이며 모든 사용자의 경험을 뜻하지 않습니다."),
        "cols": ("과업", "계약 준수", "목적 달성", "관찰", "확인"),
        "frac": "{a} / {n}",
        "obs": "{o}개 항목, 시행 {t}회",
        "done": "확인 끝", "open": "관찰 없는 항목 {n}개",
        "diff_h": "다른 항목",
        "rest": "나머지 항목 {n}개",
        "item": "{check}",
        "verdict": "계약 준수: {c}. 목적 달성: {p}.",
        "contract": {"complies": "준수", "violates": "위반", "unobserved": "관찰 없음"},
        "purpose": {"met": "달성", "not_met": "미달", "unknown": "알 수 없음"},
        "needs_user": "사용자 관찰이 필요한 의도 줄",
        "rejudged": "예측 교정으로 다시 낸 판정",
        "seen": "구현 후 관찰",
        "class_h": "결과 분류와 돌아갈 곳",
        "class_line": "{cls} {n}건",
        "ovc": "위반 {v}, 결함 {d}",
        "impl": "구현자가 정한 것 {n}건, 그 가운데 재량 범위 밖 {o}건.",
        "pred_tag": "구현 전 예측", "obs_tag": "구현 후 관찰",
    },
    "en": {
        "title": "Build result",
        "virtual": "Made-up observation material. Not a record of a real build.",
        "note": ("Each check of a task is judged twice: whether the build follows the contract, and whether the user's "
                 "intent is reached. An intent line that rests on an assumption or a proposal is not reached without a "
                 "user observation. Trials are the times a check was tried in that condition, not the experience of "
                 "every user."),
        "cols": ("Task", "Follows the contract", "Reaches the purpose", "Observed", "Checked"),
        "frac": "{a} of {n}",
        "obs": "{o} checks, {t} trials",
        "done": "checked to the end", "open": "{n} checks not observed",
        "diff_h": "Checks that differ",
        "rest": "{n} other checks",
        "item": "{check}",
        "verdict": "Contract: {c}. Purpose: {p}.",
        "contract": {"complies": "complies", "violates": "violates", "unobserved": "not observed"},
        "purpose": {"met": "met", "not_met": "not met", "unknown": "unknown"},
        "needs_user": "an intent line that needs a user observation",
        "rejudged": "given again after a prediction was corrected",
        "seen": "Seen after building",
        "class_h": "Findings and where they go back to",
        "class_line": "{cls}: {n}",
        "ovc": "Violations {v}, gaps {d}",
        "impl": "The implementer decided {n} thing(s), {o} of them outside what is left to them.",
        "pred_tag": "Before building: prediction", "obs_tag": "After building: observed",
    },
}

CSS = """
@media (min-width:801px){nav.ov li a{padding:0}nav.ov li a,nav.ov li a span{line-height:1.25}}
.bd-tbl{border-collapse:collapse;width:100%;font-size:14px;margin:8px 0;table-layout:fixed}
.bd-tbl th,.bd-tbl td{border-bottom:1px solid var(--guide);padding:5px 6px;text-align:left;vertical-align:top}
.bd-tbl th{color:var(--muted);font-weight:600;border-bottom:1px solid var(--line)}
.bd-tbl td.n{font-weight:600}
.bd-tbl td.bad{color:var(--risk)}
.bd-items{list-style:none;margin:4px 0;padding:0}
.bd-items li{border-left:3px solid var(--guide);padding:2px 0 2px 8px;margin:0 0 6px;font-size:14px}
.bd-items li.bad{border-left-color:var(--risk)}
.bd-items li.warn{border-left-color:var(--warn)}
.bd-items .vd{font-weight:600}
.bd-items .sn{color:var(--muted)}
.bd-cls{list-style:none;margin:4px 0;padding:0;font-size:14px}
.bd-cls li{margin:0 0 6px}
.bd-cls b{display:inline-block;min-width:9em}
.bd-cls .back{color:var(--muted)}
.bd-cls ul{margin:2px 0 0 1em;padding:0}
@media (max-width:800px){.bd-tbl,.bd-tbl thead,.bd-tbl tbody,.bd-tbl tr,.bd-tbl td{display:block;width:100%}
 .bd-tbl thead{display:none}.bd-tbl tr{border:1px solid var(--guide);border-radius:3px;padding:6px 8px;margin:0 0 8px}
 .bd-tbl td{border:0;padding:2px 0}
 .bd-tbl td[data-h]::before{content:attr(data-h);display:block;font-size:13px;color:var(--muted);font-weight:600}}
"""


def esc(t):
    return html.escape(t or "", quote=False)


def attr(t):
    return html.escape(t or "", quote=True)


def no_ids(t):
    return INLINE_IDS.sub("", t or "").strip()


def line_observations(r):
    """{line id: [observation note]} for the experience lines of picture 4, from the comparison (valid observations
    only, in record order)."""
    out = {}
    notes = {}
    for it in r["items"]:
        if it["kind"] == "experience":
            out.setdefault(it["ref"], []).extend(it["observations"])
    return out


def _item_html(it, X):
    bad = it["contract"] == "violates" or it["purpose"] == "not_met"
    cls = "bad" if bad else ("warn" if it["rejudged"] else "")
    extra = []
    if it["needs_user"]:
        extra.append(X["needs_user"])
    if it["rejudged"]:
        extra.append(X["rejudged"])
    seen = "".join('<br><span class="sn">%s: %s</span>' % (esc(X["seen"]), esc(no_ids(n))) for n in it["notes"])
    return '<li class="%s">%s<br><span class="vd">%s</span>%s%s</li>' % (
        cls, esc(no_ids(it["check"])),
        esc(X["verdict"].format(c=X["contract"][it["contract"]], p=X["purpose"][it["purpose"]])),
        (" (%s)" % esc(", ".join(extra))) if extra else "", seen)


def render(contract, lang):
    """(html of the section, summary sentence, overview count), or (None, None, None) without observations."""
    if not C.has_observations(contract):
        return None, None, None
    X = TEXT[lang]
    r = C.compare(contract, lang)
    W = C.WORDS[lang]
    notes = {o["id"]: o.get("note", "") for o in (contract.get("walk") or {}).get("observations") or []}
    for it in r["items"]:
        it["notes"] = [notes[o] for o in it["observations"]]
    out = ['<section class="figsec" id="%s"><h2>%s</h2>' % (SECTION_ID, esc(X["title"]))]
    summary = r["glance"].partition(": ")[2]     # the section title already says "build result"
    out.append('<p class="sum">%s</p>' % esc(summary))
    if r["virtual"]:
        out.append('<p class="agg"><b>%s</b></p>' % esc(X["virtual"]))
    out.append('<p class="agg sc-key">%s</p>' % esc(X["note"]))
    if r["proposal_review"]:
        title, note, *proposals = C.proposal_review_text(r)
        out.append('<div class="bd-proposals"><h3>%s</h3><p>%s</p><ul>%s</ul></div>' % (
            esc(title), esc(note), "".join("<li>%s</li>" % esc(item[2:]) for item in proposals)))
    rows = []
    for t in r["tasks"]:
        cells = ['<td class="n">%s</td>' % esc(t["name"])]
        cells.append('<td data-h="%s" class="%s">%s</td>' % (attr(X["cols"][1]), "bad" if t["violates"] else "",
                                                              esc(X["frac"].format(a=t["complies"], n=t["items"]))))
        cells.append('<td data-h="%s" class="%s">%s</td>' % (attr(X["cols"][2]), "bad" if t["not_met"] else "",
                                                              esc(X["frac"].format(a=t["met"], n=t["items"]))))
        trials = sum(it["trials"] for it in r["items"] if it["task"] == t["task"])
        cells.append('<td data-h="%s">%s</td>' % (attr(X["cols"][3]), esc(X["obs"].format(o=t["observed"], t=trials))))
        cells.append('<td data-h="%s">%s</td>' % (attr(X["cols"][4]), esc(
            X["done"] if t["checked"] else X["open"].format(n=t["items"] - t["observed"]))))
        rows.append("<tr>%s</tr>" % "".join(cells))
        its = [it for it in r["items"] if it["task"] == t["task"]]
        diff = [it for it in its if it["contract"] == "violates" or it["purpose"] == "not_met" or it["rejudged"]]
        rest = [it for it in its if it not in diff]
        body = ""
        if diff:
            body += '<p class="agg"><b>%s</b></p><ul class="bd-items">%s</ul>' % (
                esc(X["diff_h"]), "".join(_item_html(it, X) for it in diff))
        if rest:
            body += '<details><summary>%s</summary><ul class="bd-items">%s</ul></details>' % (
                esc(X["rest"].format(n=len(rest))), "".join(_item_html(it, X) for it in rest))
        rows.append('<tr><td colspan="5">%s</td></tr>' % body)
    head = "".join("<th>%s</th>" % esc(h) for h in X["cols"])
    out.append('<table class="bd-tbl"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>' % (head, "".join(rows)))
    out.append('<h3 class="agg">%s</h3><ul class="bd-cls">' % esc(X["class_h"]))
    for cls in C.CLASSES:
        fs = r["findings"][cls]
        sub = ""
        if fs:
            sub = "<ul>%s</ul>" % "".join("<li>%s</li>" % esc(no_ids(f.get("what") or "")) for f in fs)
        out.append('<li><b>%s</b> <span class="back">%s</span>%s</li>' % (
            esc(X["class_line"].format(cls=W["class"][cls], n=len(fs))), esc(W["back"][cls]), sub))
    out.append("</ul>")
    d = r["implementer_decisions"]
    if d["total"]:
        out.append('<p class="agg">%s</p>' % esc(X["impl"].format(n=d["total"], o=d["outside"])))
    out.append("</section>")
    ovc = X["ovc"].format(v=r["counts"]["violation"], d=r["counts"]["design"])
    return "\n".join(out), summary.split(". ")[0].rstrip(".") + ".", ovc
