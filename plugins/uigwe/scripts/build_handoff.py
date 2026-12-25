"""Build the implementer's hand-off from a Uigwe contract: handoff.json and handoff.md.

Standard library only, Python 3.9 compatible. No network access, no LLM call. The same contract always gives the
same files. Everything comes from the contract through start_scope.py; nothing is added. What the contract does not
say is written as "not decided".

The Markdown body names no internal id. Ids are kept in handoff.json and in the id table at the end of handoff.md.

Usage:
  python3 scripts/build_handoff.py CONTRACT.json [-o DIR] [--lang ko|en]
  (writes DIR/handoff.json and DIR/handoff.md; DIR defaults to the contract's directory)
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
import check_contract
import probe_record

FORMAT = "uigwe-handoff/0.1"
INLINE_IDS = re.compile(r"\s*\((?:[A-Z]+-\d+)(?:\s*,\s*[A-Z]+-\d+)*\)|\b[A-Z]+-\d+\b")

PROPOSAL_WORDS = {
    "ko": {"apply": "제안대로 구현, 변경 가능", "rework": "바뀌면 다시 구현할 범위",
           "rule": "착수 단계에 표시된 제안의 기본값으로 구현합니다. 바뀌면 표시된 범위를 다시 구현합니다.",
           "note": "에이전트가 원문에 없는 내용을 기본값으로 제안합니다. 착수 단계의 제안은 구현하며, 대조 단계에서 다시 확인합니다.",
           "draft": "구현자 시험용 초안. 실제 착수에 쓰기 전에 해당 계약의 시험 결과를 등록해야 합니다."},
    "en": {"apply": "Build with the proposal, subject to change", "rework": "What to implement again if it changes",
           "rule": "Use the defaults shown on steps in scope. Implement the stated area again if a proposal changes.",
           "note": "These defaults come from the agent. Apply the proposals listed on steps in scope and review them after the build.",
           "draft": "Implementer probe draft. Register the probe results for this contract before starting a real build."},
}

T = {
    "ko": {
        "title": "구현 전달 문서: {name}",
        "meta": "계약 버전 {v}, 계약 해시 `{h}`. 이 문서는 그 버전의 계약에서 만들었습니다. 계약이 바뀌면 다시 만듭니다.",
        "rules_h": "구현자 규칙",
        "rules": [
            "\"범위에서 뺀 것\"에 있는 단계는 구현하지 않습니다. 그 단계는 답을 받거나 확인을 마친 뒤에 다시 전달합니다.",
            "\"제안\"에 있는 내용은 확정된 결정이 아닙니다. 확정된 결정처럼 구현하지 않습니다.",
            "이 문서에 없는 결정이 필요하면 스스로 정하지 않습니다. 문서 끝의 양식으로 질문을 보내고, 그 단계는 멈춥니다.",
            "\"정해지지 않음\"이라고 적힌 칸은 빈칸입니다. 빈칸을 채워 구현하지 않고 같은 양식으로 질문을 보냅니다.",
        ],
        "glance_h": "한눈에 보기",
        "glance": "{sentence}. 판정별로는 바로 착수할 수 있음 {ready}단계, 앞 단계가 풀리면 착수 {after}단계, 선택지를 고르면 착수 {choose}단계, 제안을 확인하면 착수 {confirm}단계, 답을 받아야 착수 {answer}단계입니다.",
        "glance_outside": "서비스 밖 단계 {n}개({names})는 만들지 않습니다.",
        "glance_total": "본문에는 서비스 안 {t}단계{outside} 모두 {all}단계를 적었습니다.",
        "glance_total_out": "와 서비스 밖 {n}단계,",
        "may_h": "구현자가 정해도 되는 것",
        "may": "사용자가 보거나 겪는 결과가 달라지지 않는 기술 수단은 구현자가 정합니다. 라이브러리, 저장 방식의 내부 구조, 통신 방식(예: 완료를 주기 조회로 알지 서버 알림으로 알지, 문자를 어느 발송 서비스로 보낼지), 파일 배치가 여기에 듭니다. 정한 것은 문서 끝의 \"구현자가 정한 것\" 양식에 목록으로 적어 돌려줍니다.",
        "may_not_h": "구현자가 정하면 안 되는 것은 아래와 같습니다. 이런 결정이 필요하면 숨은 결정 요청 양식으로 보내고 그 단계는 멈춥니다.",
        "may_not": ["사용자가 읽는 글과 그 순서", "기다리는 시간과 그동안 보이는 것", "실패 뒤 처리", "저장 기간",
                    "누가 무엇을 볼 수 있는지"],
        "may_decisions": "계약이 방법을 맡긴 결정:",
        "held_task": "\"{name}\" 과업은 보류입니다. 끝까지 하려면 {why}의 답이 필요합니다. 아래 단계만 먼저 만듭니다.",
        "whole_task": "\"{name}\" 과업은 모든 단계를 지금 만들 수 있습니다.",
        "part_task": "\"{name}\" 과업은 보류가 아닙니다. 아래 단계만 지금 만들고, 나머지 단계는 \"범위에서 뺀 것\"을 봅니다.",
        "scope_h": "착수 범위",
        "scope_none": "지금 착수할 수 있는 단계가 없습니다.",
        "step_h": "단계 \"{label}\" ({lane})",
        "screens": "화면", "blocks": "담을 것", "states": "화면 상태", "rules_word": "규칙", "storage": "저장과 처리",
        "moves": "오가는 정보", "notices": "사용자에게 보이는 안내", "parts": "구현에 필요한 것",
        "none": "없음", "not_specified": "정해지지 않음", "system_none": "없음 (서비스가 혼자 하는 단계)",
        "used_screen": "{name} (단계 \"{owner}\"의 화면을 씀)",
        "inputs": "다른 단계의 일",
        "input_line": "{label} (단계 {steps}의 일. 이 단계에서 만들지 않음)",
        "outside_line": "단계 \"{label}\": 서비스 밖, 만들지 않음.",
        "evidence": "근거 원문",
        "kept": "보존",
        "excluded_h": "범위에서 뺀 것",
        "excluded_none": "뺀 단계가 없습니다.",
        "excluded_draft": "착수 범위의 단계에서 아래 단계로 가는 선(버튼, 이동)은 그 단계를 전달할 때 함께 만듭니다. 그 선에 대한 발견에는 선이 닿는 단계의 이름을 적습니다.",
        "excluded_line": "단계 \"{label}\": {w}. {why}",
        "why_q": "{label}({need}): {text}",
        "why_wait": "{label}({need}): {text}, {wait}의 답을 기다림",
        "decisions_h": "확정된 결정과 근거 원문",
        "discretion": "구현 방법은 맡김. 지킬 것: {b}",
        "proposals_h": "제안 (확정이 아님)",
        "proposals_note": "아래는 원문에 없어 에이전트가 채운 것입니다. 사용자가 확인하기 전까지 구현하지 않습니다.",
        "proposal_line": "제안 {n}. {title}: {choice} (확인 필요)",
        "why_proposed": "제안 이유",
        "hyps_h": "확인할 가설",
        "hyp_line": "가설 {n}. {text} (확인 필요)",
        "verify_h": "검증 계약",
        "verify_note": "디자인 값 일치 검사는 과업의 목적 검사를 대신하지 않습니다. 아래 항목은 사람이 화면과 결과를 보고 확인합니다.",
        "verify_task": "과업 \"{name}\"",
        "now": "지금 확인", "later": "보류가 풀린 뒤 확인",
        "design_h": "디자인 스튜디오에 맡기는 범위",
        "design_asset": "디자인 자산: {a}",
        "design_default": "디자인 자산이 정해지지 않았습니다. 표시 규칙은 \"제안\"에 있고 확정이 아닙니다.",
        "design_point": "{d} 화면: {s}.",
        "return_h": "숨은 결정 요청 양식",
        "return_note": "문서에 없는 결정이 필요하면 아래 양식을 채워 보냅니다.",
        "return_form": ["[숨은 결정 요청]", "계약 버전: {v}", "단계:", "정해야 하는 것:", "문서에서 찾아본 곳:",
                        "그동안 한 일: 그 단계는 구현하지 않고 멈춤"],
        "chosen_h": "구현자가 정한 것",
        "chosen_note": "\"구현자가 정해도 되는 것\"에 따라 정한 것을 한 줄에 하나씩 적어 돌려줍니다.",
        "chosen_form": ["[구현자가 정한 것]", "계약 버전: {v}", "단계:", "정한 것:",
                        "사용자가 보거나 겪는 결과가 달라지지 않는 이유:"],
        "ids_h": "대조표",
        "ids_note": "본문의 이름과 계약의 id 입니다. 본문에는 id를 쓰지 않았습니다.",
        "kind_word": {"done": "완료", "failure": "실패 경로", "experience": "경험"},
    },
    "en": {
        "title": "Implementation hand-off: {name}",
        "meta": "Contract version {v}, contract hash `{h}`. This document was made from that version of the contract. "
                "When the contract changes, make it again.",
        "rules_h": "Rules for the implementer",
        "rules": [
            "Do not build the steps listed under \"Left out\". They are handed over again once they are answered or "
            "confirmed.",
            "What is listed under \"Proposals\" is not decided. Do not build it as a decision.",
            "If you need a decision that this document does not give, do not make it yourself. Send the question back "
            "with the form at the end and stop that step.",
            "A field that says \"not decided\" is a blank. Do not fill it in to build; send it back with the same "
            "form.",
        ],
        "glance_h": "At a glance",
        "glance": "{sentence}. By verdict: {ready} can be built now, {after} build after an earlier step, {choose} "
                  "build after a choice, {confirm} after confirming and {answer} need an answer first.",
        "glance_outside": "{n} steps outside the service ({names}) are not built.",
        "glance_total": "The text lists {t} steps in the service{outside}, {all} steps in all.",
        "glance_total_out": " and {n} outside it",
        "may_h": "What the implementer may decide",
        "may": "The implementer decides the technical means that do not change what the user sees or goes through: "
               "libraries, the inner structure of storage, how parts talk to each other (for example whether the "
               "page asks for the result again and again or the server tells it, which sending service a text "
               "message goes through) and where files live. List what you decided on the form \"Decided by the "
               "implementer\" at the end and send it back.",
        "may_not_h": "The implementer does not decide the following. When one of these is needed, send it back with "
                     "the hidden decision form and stop that step.",
        "may_not": ["the words the user reads and their order", "how long the user waits and what they see meanwhile",
                    "what happens after a failure", "how long anything is kept", "who can see what"],
        "may_decisions": "Decisions whose means the contract leaves to the implementer:",
        "held_task": "Task \"{name}\" is on hold. It needs the answer to {why} before it can be finished. Build only "
                     "the steps below for now.",
        "whole_task": "Every step of task \"{name}\" can be built now.",
        "part_task": "Task \"{name}\" is not on hold. Build the steps below now; for the others see \"Left out\".",
        "scope_h": "Scope to build now",
        "scope_none": "No step can be built now.",
        "step_h": "Step \"{label}\" ({lane})",
        "screens": "Screens", "blocks": "Contains", "states": "Screen states", "rules_word": "Rules",
        "storage": "Storage and processing", "moves": "Information passed", "notices": "What the user is told",
        "parts": "What building it needs",
        "none": "none", "not_specified": "not decided", "system_none": "none (the service does this step by itself)",
        "used_screen": "{name} (uses the screen of the step \"{owner}\")",
        "inputs": "Work of other steps",
        "input_line": "{label} (the work of the step {steps}; not built in this step)",
        "outside_line": "Step \"{label}\": outside the service, not built.",
        "evidence": "Source",
        "kept": "kept",
        "excluded_h": "Left out",
        "excluded_none": "No step is left out.",
        "excluded_draft": "A line (a button, a move) from a step in the scope to a step below is built when that step is handed over. A finding about such a line names the step it leads to.",
        "excluded_line": "Step \"{label}\": {w}. {why}",
        "why_q": "{label} ({need}): {text}",
        "why_wait": "{label} ({need}): {text}, waits on {wait}",
        "decisions_h": "Decisions and their sources",
        "discretion": "How is left to the implementer. Keep to: {b}",
        "proposals_h": "Proposals (not decided)",
        "proposals_note": "No source says these; the agent filled them in. Do not build them until the user confirms.",
        "proposal_line": "Proposal {n}. {title}: {choice} (needs checking)",
        "why_proposed": "Why proposed",
        "hyps_h": "Assumptions to check",
        "hyp_line": "Assumption {n}. {text} (needs checking)",
        "verify_h": "Verification contract",
        "verify_note": "Matching design values does not replace checking the purpose of a task. A person checks each "
                       "item below on the screen and in the result.",
        "verify_task": "Task \"{name}\"",
        "now": "check now", "later": "check once the hold is lifted",
        "design_h": "What the design studio does",
        "design_asset": "Design assets: {a}",
        "design_default": "No design assets are named. The display rules are listed under \"Proposals\" and are "
                          "not decided.",
        "design_point": "{d} Screens: {s}.",
        "return_h": "Form to send back a hidden decision",
        "return_note": "When you need a decision this document does not give, fill in this form and send it back.",
        "return_form": ["[Hidden decision]", "Contract version: {v}", "Step:", "What has to be decided:",
                        "Where I looked in this document:", "Meanwhile: that step is not built"],
        "chosen_h": "Decided by the implementer",
        "chosen_note": "List what you decided under \"What the implementer may decide\", one line each.",
        "chosen_form": ["[Decided by the implementer]", "Contract version: {v}", "Step:", "Decided:",
                        "Why the user sees and goes through the same:"],
        "ids_h": "Id table",
        "ids_note": "Names used in the text and the contract ids. The text itself uses no ids.",
        "kind_word": {"done": "done", "failure": "failure path", "experience": "experience"},
    },
}


def clean(text):
    """Text from the contract without internal ids."""
    return re.sub(r"\s{2,}", " ", INLINE_IDS.sub("", text or "")).strip()


def build(contract, lang=None, *, draft=False):
    """The hand-off as a dict (handoff.json)."""
    j = S.scope(contract, lang)
    lang = j["lang"]
    ix = S.Index(contract)
    decisions = []
    for d in sorted(contract.get("decisions") or [], key=lambda d: S._id_key(d.get("id"))):
        if d.get("status") in ("decided", "discretion"):
            decisions.append(S._decision(ix, d["id"]))
    nums = ix.numbers
    core_policy = contract.get("start_policy") == "core_questions"
    proposals = [{"decision": d["id"], "number": nums["proposal"].get(d["id"]), "title": d.get("title", ""),
                  "choice": d.get("choice", ""), "rationale": d.get("rationale", ""), "status": "proposed"}
                 for d in sorted(contract.get("decisions") or [], key=lambda d: nums["proposal"].get(d.get("id"), 0))
                 if d.get("status") == "proposed"]
    if core_policy:
        proposals = [S.proposal_detail(ix.get(p["decision"]), p["number"]) for p in proposals]
    hyps = [{"hypothesis": h["id"], "number": nums["hypothesis"].get(h["id"]), "statement": h.get("statement", ""),
             "status": "unverified"}
            for h in sorted(contract.get("hypotheses") or [], key=lambda h: nums["hypothesis"].get(h.get("id"), 0))
            if h.get("status") == "unverified"]
    design = contract.get("design") or {}
    points = []
    for hp in design.get("handoff_points") or []:
        points.append({"id": hp.get("id"), "description": hp.get("description", ""),
                       "screens": [{"screen": s, "name": ix.get(s).get("name", "")} for s in hp.get("screens") or []],
                       "decisions": list(hp.get("decisions") or [])})
    L = T[lang]
    rules = list(L["rules"])
    if core_policy:
        rules[1] = PROPOSAL_WORDS[lang]["rule"]
    discretion = {"may": L["may"], "may_not": list(L["may_not"]),
                  "decisions": [{"decision": d["decision"], "title": d["title"], "bounds": d.get("bounds")}
                                for d in decisions if d.get("status") == "discretion"],
                  "form": [x.format(v=j["contract"]["version"]) for x in L["chosen_form"]]}
    if core_policy and lang == "ko":
        discretion["may"] = discretion["may"].replace("적어 돌려줍니다", "적어 전달합니다")
    result = {
        "format": FORMAT,
        "contract": j["contract"],
        "lang": lang,
        "rules": rules,
        "verdicts": j["verdicts"],
        "steps_judged": j["steps_judged"],
        "sentence": j["sentence"],
        "unlock": j["unlock"],
        "unlock_sentence": j["unlock_sentence"],
        "steps_total": len(j["steps"]),
        "outside": j["outside_steps"],
        "discretion": discretion,
        "held_tasks": j["held_tasks"],
        "scope": j["scope"],
        "excluded": j["excluded"],
        "decisions": decisions,
        "proposals": proposals,
        "hypotheses": hyps,
        "design_studio": {"asset_source": design.get("asset_source"), "handoff_points": points},
        "verification_note": L["verify_note"],
        "return_form": [x.format(v=j["contract"]["version"]) for x in L["return_form"]],
        "ids": id_table(ix, j, decisions, proposals, hyps),
    }
    if draft:
        result["draft"] = True
    return result


def id_table(ix, j, decisions, proposals, hyps):
    """(id, name) of everything the text names."""
    out = {}
    for t in j["tasks"]:
        out[t["id"]] = t["name"]
    for s in j["steps"]:
        out[s["id"]] = s["label"]
    for tk in j["scope"]:
        for st in tk["steps"]:
            for scr in st["screens"]:
                out[scr["screen"]] = scr["name"]
    for d in decisions:
        out[d["decision"]] = d["title"]
    for p in proposals:
        out[p["decision"]] = (T[j["lang"]]["proposal_line"].split(".")[0]).format(n=p["number"])
    for h in hyps:
        out[h["hypothesis"]] = (T[j["lang"]]["hyp_line"].split(".")[0]).format(n=h["number"])
    for e in j["excluded"]:
        for r in e["reasons"]:
            if r["kind"] != "blank":
                out.setdefault(r["id"], r["label"])
    return [{"id": k, "name": clean(out[k])} for k in sorted(out, key=S._id_key)]


# ---------------------------------------------------------------------------
# Markdown
# ---------------------------------------------------------------------------

def _quote(q):
    return " ".join((q or "").split())


def reason_text(r, lang, labels):
    L = T[lang]
    need = S.WORDS[lang][r["need"]]
    if r.get("blocking"):
        need = "%s, %s" % (need, S.WORDS[lang]["blocking"])
    text = clean(r["text"]).rstrip(".?")
    if r.get("waits_on"):
        return L["why_wait"].format(label=r["label"], need=need, text=text, wait=labels.get(r["waits_on"], ""))
    return L["why_q"].format(label=r["label"], need=need, text=text)


def to_markdown(h):
    lang = h["lang"]
    L = T[lang]
    W = S.WORDS[lang]
    c = h["contract"]
    P = PROPOSAL_WORDS[lang]
    out = ["# " + L["title"].format(name=clean(c["name"])), "", L["meta"].format(v=c["version"], h=c["hash"]), ""]
    if h.get("draft"):
        out += ["> " + P["draft"], ""]
    out += ["## " + L["rules_h"], ""] + ["%d. %s" % (i, r) for i, r in enumerate(h["rules"], 1)] + [""]
    dz = h["discretion"]
    out += ["## " + L["may_h"], "", dz["may"], "", L["may_not_h"], ""] + ["- " + x for x in dz["may_not"]] + [""]
    if dz["decisions"]:
        out += [L["may_decisions"], ""]
        out += ["- %s: %s" % (clean(d["title"]), clean(d["bounds"] or "")) for d in dz["decisions"]]
        out.append("")
    v = h["verdicts"]
    core_policy = "proposed" in v
    if core_policy:
        glance = [h["sentence"] + ". " + ", ".join(W["tally_part"].format(w=W[k], n=n) for k, n in v.items()) + "."]
    else:
        glance = [L["glance"].format(sentence=h["sentence"], ready=v["ready"], after=v["after"], choose=v["choose"],
                                     confirm=v["confirm"], answer=v["answer"])]
    if h["outside"]:
        glance.append(L["glance_outside"].format(n=len(h["outside"]),
                                                 names=", ".join(clean(o["label"]) for o in h["outside"])))
    glance.append(L["glance_total"].format(
        t=h["steps_judged"], all=h["steps_total"],
        outside=L["glance_total_out"].format(n=len(h["outside"])) if h["outside"] else ""))
    out += ["## " + L["glance_h"], "", " ".join(glance), "", h["unlock_sentence"], ""]
    out += ["## " + L["scope_h"], ""]
    any_step = False
    for tk in h["scope"]:
        if not tk["steps"]:
            continue
        any_step = True
        out.append("### " + clean(tk["name"]))
        out.append("")
        if tk["held"]:
            why = ", ".join(W["question"].format(n=x["number"]) for x in tk["held_by"])
            out.append(L["held_task"].format(name=clean(tk["name"]), why=why))
        elif tk["whole"]:
            out.append(L["whole_task"].format(name=clean(tk["name"])))
        elif tk["task"]:
            out.append(L["part_task"].format(name=clean(tk["name"])))
        out.append("")
        for st in tk["steps"]:
            out += step_md(st, lang)
    if not any_step:
        out += [L["scope_none"], "", h["unlock_sentence"], ""]
    out += ["## " + L["excluded_h"], ""]
    if not h["excluded"] and not h["outside"]:
        out += [L["excluded_none"], ""]
    if h.get("draft") and any_step and h["excluded"]:
        out += [L["excluded_draft"], ""]
    for e in h["excluded"]:
        labels = {r["id"]: r["label"] for r in e["reasons"]}
        why = " ".join("%s." % reason_text(r, lang, labels) for r in e["reasons"])
        out.append("- " + L["excluded_line"].format(label=clean(e["label"]), w=W[e["verdict"]], why=why))
    for o in h["outside"]:
        out.append("- " + L["outside_line"].format(label=clean(o["label"])))
    out.append("")
    out += ["## " + L["decisions_h"], ""]
    for d in h["decisions"]:
        out.append("- **%s**: %s" % (clean(d["title"]), clean(d["choice"])))
        if d.get("status") == "discretion" and d.get("bounds"):
            out.append("  - " + L["discretion"].format(b=clean(d["bounds"])))
        for ev in d["evidence"]:
            out.append("  - %s: \"%s\"" % (L["evidence"], _quote(ev["quote"])))
    out.append("")
    out += ["## " + L["proposals_h"], "", P["note"] if core_policy else L["proposals_note"], ""]
    for p in h["proposals"]:
        out.append("- " + L["proposal_line"].format(n=p["number"], title=clean(p["title"]), choice=clean(p["choice"])))
        if p.get("rationale"):
            out.append("  - %s: %s" % (L["why_proposed"], clean(p["rationale"])))
        if p.get("rework"):
            out.append("  - %s: %s" % (P["rework"], clean(p["rework"])))
    out.append("")
    if h["hypotheses"]:
        out += ["## " + L["hyps_h"], ""]
        out += ["- " + L["hyp_line"].format(n=x["number"], text=clean(x["statement"])) for x in h["hypotheses"]]
        out.append("")
    out += ["## " + L["verify_h"], "", h["verification_note"], ""]
    for tk in h["scope"]:
        if not tk["verification"]:
            continue
        out.append("### " + L["verify_task"].format(name=clean(tk["name"])))
        out.append("")
        for chk in tk["verification"]:
            mark = L["now"] if chk["now"] else L["later"]
            out.append("- [%s] %s" % (mark, clean(chk["check"])))
            for ev in chk["evidence"]:
                out.append("  - %s: \"%s\"" % (L["evidence"], _quote(ev["quote"])))
        out.append("")
    out += ["## " + L["design_h"], ""]
    asset = (h["design_studio"].get("asset_source") or {})
    if asset.get("bundle"):
        out.append(L["design_asset"].format(a="%s %s" % (asset["bundle"], asset.get("version") or "")))
    else:
        out.append(L["design_default"])
    for p in h["design_studio"]["handoff_points"]:
        out.append("- " + L["design_point"].format(d=clean(p["description"]),
                                                    s=", ".join(clean(s["name"]) for s in p["screens"]) or L["none"]))
    out.append("")
    out += ["## " + L["return_h"], "", L["return_note"], "", "```"] + h["return_form"] + ["```", ""]
    chosen_note = L["chosen_note"].replace("적어 돌려줍니다", "적어 전달합니다") if core_policy else L["chosen_note"]
    out += ["## " + L["chosen_h"], "", chosen_note, "", "```"] + h["discretion"]["form"] + ["```", ""]
    out += ["## " + L["ids_h"], "", L["ids_note"], "", "| id | %s |" % ("이름" if lang == "ko" else "name"), "|---|---|"]
    out += ["| %s | %s |" % (x["id"], x["name"].replace("|", "/")) for x in h["ids"]]
    return "\n".join(out).rstrip("\n") + "\n"


def _empty_text(st, field, lang):
    """What an empty field says: decided as none, the question that asks it, or not decided. A field the contract
    does not need on the service's own lane says so."""
    L = T[lang]
    e = (st.get("empty") or {}).get(field)
    if e is None:
        return L["system_none"]
    return clean(e["text"]) or L["not_specified"]


def step_md(st, lang):
    L = T[lang]
    out = ["#### " + L["step_h"].format(label=clean(st["label"]), lane=clean(st["lane"])), ""]
    if st.get("proposals"):
        P = PROPOSAL_WORDS[lang]
        out.append("- **%s**" % P["apply"])
        for p in st["proposals"]:
            label = S.WORDS[lang]["proposal"].format(n=p["number"])
            out.append("  - %s. %s: %s" % (label[:1].upper() + label[1:], clean(p["title"]), clean(p["choice"])))
            out.append("    - %s: %s" % (P["rework"], clean(p["rework"])))
    if st["screens"] or st.get("used_screens"):
        for scr in st["screens"]:
            out.append("- %s: %s" % (L["screens"], clean(scr["name"])))
            if scr["not_specified"]:
                out.append("  - %s: %s" % (L["blocks"], L["not_specified"]))
            else:
                out.append("  - %s: %s" % (L["blocks"], ", ".join(clean(b["label"]) for b in scr["blocks"])))
            for x in scr["states"]:
                out.append("  - %s, %s: %s" % (L["states"], S._state_word(x["state"], lang),
                                               clean(x["text"]) or L["not_specified"]))
        for scr in st.get("used_screens") or []:
            out.append("- %s: %s" % (L["screens"], L["used_screen"].format(name=clean(scr["name"]),
                                                                        owner=clean(scr["owner_label"]))))
    else:
        out.append("- %s: %s" % (L["screens"], _empty_text(st, "screens", lang)))
    if st["rules"]:
        out.append("- %s:" % L["rules_word"])
        for d in st["rules"]:
            out.append("  - %s: %s" % (clean(d["title"]), clean(d["choice"])))
            for ev in d["evidence"]:
                out.append("    - %s: \"%s\"" % (L["evidence"], _quote(ev["quote"])))
    else:
        out.append("- %s: %s" % (L["rules_word"], _empty_text(st, "rules", lang)))
    items = []
    for it in st["storage"]:
        line = clean(it["label"])
        if it["store"]:
            line += " (%s: %s)" % (L["kept"], clean(it["retention"]) if it["retention"] not in (None, "undecided")
                                   else L["not_specified"])
        items.append(line)
    out.append("- %s: %s" % (L["storage"], "; ".join(items) if items else _empty_text(st, "storage", lang)))
    if st.get("others_work"):
        out.append("- %s: %s" % (L["inputs"], "; ".join(
            L["input_line"].format(label=clean(x["label"]), steps=", ".join("\"%s\"" % clean(n)
                                                                          for n in x["step_labels"]))
            for x in st["others_work"])))
    if st["movements"]:
        out.append("- %s: %s" % (L["moves"], "; ".join(clean(m["label"]) for m in st["movements"])))
    out.append("- %s: %s" % (L["notices"], "; ".join("%s: %s" % (clean(n["what"]), clean(n["text"]) or
                                                                  L["not_specified"]) for n in st["notices"])
                              if st["notices"] else _empty_text(st, "notices", lang)))
    parts = [p for p in st["parts"] if p["kind"] != "empty"]
    if parts:
        out.append("- %s:" % L["parts"])
        for p in parts:
            out.append("  - %s: %s" % (clean(p["what"]), clean(p["text"]) or L["not_specified"]))
    out.append("")
    return out


def dumps(h):
    return json.dumps(h, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the implementer's hand-off (handoff.json, handoff.md).")
    ap.add_argument("contract")
    ap.add_argument("-o", "--out-dir", help="directory to write to (default: the contract's directory)")
    ap.add_argument("--lang", choices=sorted(T), help="language (default: from the project name)")
    ap.add_argument("--probe-input", action="store_true", help="print an implementer probe draft, without writing a hand-off")
    args = ap.parse_args(argv)
    try:
        with open(args.contract, encoding="utf-8") as f:
            contract = json.load(f)
    except (IOError, OSError, ValueError) as exc:
        print("uigwe build handoff: cannot read contract: %s" % exc, file=sys.stderr)
        return 1
    validation = check_contract.check(contract, os.path.dirname(os.path.abspath(args.contract)))
    if validation["exit_code"]:
        print(check_contract.format_text(validation, args.contract), file=sys.stderr)
        return 1
    if args.probe_input:
        sys.stdout.write(to_markdown(build(contract, args.lang, draft=True)))
        return 0
    code, message = probe_record.gate(contract)
    if code:
        print("uigwe build handoff: " + message, file=sys.stderr)
        return code
    h = build(contract, args.lang)
    out = args.out_dir or os.path.dirname(os.path.abspath(args.contract))
    if not os.path.isdir(out):
        os.makedirs(out)
    for name, text in (("handoff.json", dumps(h)), ("handoff.md", to_markdown(h))):
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    print("uigwe build handoff: wrote %s and %s" % (os.path.join(out, "handoff.json"), os.path.join(out, "handoff.md")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
