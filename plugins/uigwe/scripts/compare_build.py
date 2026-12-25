"""Compare the build with the contract (Enforce step, second half).

Standard library only, Python 3.9 compatible. No network access, no LLM call. The same contract always gives the
same output.

The script reads the contract and its observations (walk.observations, walk.build). It does not read what an
observation means. For every check of the verification contract (start_scope.py: each done state, failure path and
experience line of a task) it gives two verdicts apart:

- contract: complies, violates or not observed. Taken from the `contract_result` the recording agent wrote.
- purpose: met, not met or unknown. Taken from the `purpose_result`, linked to the intent lines of picture 4. A line
  that rests on an assumption or a proposal, or a prediction at hypothesis level, needs a user observation: an
  implementation observation alone never makes it "met".

Each finding is put in one of four classes, each with the place it goes back to:

- violation: the build differs from the contract. Back to the implementer (a mismatch with cause implementation).
- design: the build follows the contract and the intent is not reached. Back to the contract (a mismatch with cause
  design or requirement, asked as a question in the next round).
- prediction: the observation differs from the prediction but not from the contract. The prediction's basis is
  corrected and every verdict that rested on it is given again.
- extra: a held step, a proposal or something the contract does not have was built, or the implementer decided
  something outside what the hand-off leaves to them. Recorded at the same level as something missing.

It also checks the observation record (rules OBS_*, also reported by check_contract.py).

Usage:
  python3 scripts/compare_build.py CONTRACT.json [--json] [--lang ko|en]

Exit codes: 0 no rule violation, 1 rule violations (the comparison is still printed), 2 no observations.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import build_handoff as B  # noqa: E402
import canonicalize  # noqa: E402
import start_scope as S  # noqa: E402

FORMAT = "uigwe-build-comparison/0.1"

# Areas the hand-off leaves to the implementer (build_handoff.py, "What the implementer may decide").
MAY_AREAS = ("library", "storage_structure", "communication", "file_layout")

# Words of feeling, satisfaction or worry. An implementation observation may not contain them: how a person feels is
# known only from a user test. A deterministic word list, not a reading of the sentence.
FEELING_WORDS = {
    "ko": ("만족", "불만", "불안", "안심", "답답", "편하", "편해", "편리", "불편", "짜증", "기쁘", "기뻐", "즐거", "좋아하",
           "싫어하", "걱정", "헷갈", "혼란", "당황", "놀라", "실망", "뿌듯", "속상", "화가", "지루", "어렵게 느", "쉽게 느",
           "느꼈", "느낀다", "느낄"),
    "en": ("satisf", "happy", "happier", "unhappy", "frustrat", "anxious", "anxiety", "worried", "worry", "relieved",
           "reassur", "comfortable", "uncomfortable", "confus", "annoy", "upset", "pleased", "delight", "enjoy",
           "love", "hate", "disappoint", "bored", "nervous", "calm", "feel", "feels", "felt", "feeling"),
}
_EN_WORD = re.compile(r"[a-z]+")

CLASSES = ("violation", "design", "prediction", "extra")

WORDS = {
    "ko": {
        "head": "구현 결과 대조: {name} (계약 버전 {v}, {h})",
        "virtual": "가상 관찰 자료입니다. 실제 구현을 관찰한 기록이 아닙니다.",
        "assumed": "가상 구현이 착수 범위로 둔 단계: {steps}.",
        "trials_note": "시행 횟수는 그 조건에서 확인한 횟수입니다. 한 번의 관찰을 모든 사용자의 경험으로 넓히지 않습니다.",
        "task": "과업 \"{name}\": 확인 항목 {n}개, 관찰한 항목 {o}개, 계약 준수 {c}개, 목적 달성 {m}개. {state}",
        "task_done": "확인 끝.",
        "task_open": "관찰하지 않은 항목이 있어 확인 끝이 아닙니다.",
        "item": "  {check}",
        "item_v": "    계약 준수: {c}. 목적 달성: {p}. 관찰 {o}건, 시행 {t}회.",
        "contract": {"complies": "준수", "violates": "위반", "unobserved": "관찰 없음"},
        "purpose": {"met": "달성", "not_met": "미달", "unknown": "알 수 없음"},
        "needs_user": " (사용자 관찰이 필요한 의도 줄)",
        "rejudged": " (예측 교정으로 다시 낸 판정)",
        "class": {"violation": "계약 위반", "design": "기획 결함", "prediction": "예측 교정", "extra": "범위 밖 구현"},
        "back": {"violation": "구현 수정으로 돌아갑니다. 불일치에 원인 \"구현\"으로 기록합니다.",
                 "design": "계약 수정으로 돌아갑니다. 불일치를 질문으로 올려 다음 회차에 묻습니다.",
                 "prediction": "예측의 근거를 고치고, 그 예측에 기대던 판정을 다시 냅니다.",
                 "extra": "구현에서 빼거나 계약에 넣을지 묻습니다. 누락과 같은 수준으로 기록합니다."},
        "findings": "분류별 결과:",
        "finding": "  {cls} {n}건. {back}",
        "finding_line": "    {what}",
        "rejudge": "    다시 낼 판정: {items}",
        "impl": "구현자가 정한 것 {n}건 (재량 범위 밖 {o}건).",
        "violations": "기록 규칙 위반 {n}건:",
        "no_violations": "기록 규칙 위반이 없습니다.",
        "none_obs": "관찰 기록이 없습니다.",
        "extra_what": "{what}",
        "glance": "구현 결과: 확인 항목 {n}개 가운데 {o}개를 관찰했습니다. 계약 준수 {c}개, 목적 달성 {m}개입니다.",
        "glance_find": " 계약 위반 {violation}건, 기획 결함 {design}건, 예측 교정 {prediction}건, 범위 밖 구현 {extra}건.",
    },
    "en": {
        "head": "Build comparison: {name} (contract version {v}, {h})",
        "virtual": "Made-up observation material. Not a record of a real build.",
        "assumed": "Steps the made-up build treats as in scope: {steps}.",
        "trials_note": "Trials are the times a check was tried in that condition. One observation is not the experience "
                       "of every user.",
        "task": "Task \"{name}\": {n} checks, {o} observed, {c} comply with the contract, {m} reach the purpose. {state}",
        "task_done": "Checked to the end.",
        "task_open": "Not checked to the end: some checks have no observation.",
        "item": "  {check}",
        "item_v": "    Contract: {c}. Purpose: {p}. {o} observation(s), {t} trial(s).",
        "contract": {"complies": "complies", "violates": "violates", "unobserved": "not observed"},
        "purpose": {"met": "met", "not_met": "not met", "unknown": "unknown"},
        "needs_user": " (an intent line that needs a user observation)",
        "rejudged": " (given again after a prediction was corrected)",
        "class": {"violation": "Contract violation", "design": "Design gap", "prediction": "Prediction corrected",
                  "extra": "Built outside the scope"},
        "back": {"violation": "Goes back to the implementer. Recorded as a mismatch with cause \"implementation\".",
                 "design": "Goes back to the contract. The mismatch is asked as a question in the next round.",
                 "prediction": "The prediction's basis is corrected and the verdicts that rested on it are given again.",
                 "extra": "Remove it from the build or ask whether it joins the contract. Recorded like something "
                          "missing."},
        "findings": "Findings by class:",
        "finding": "  {cls}: {n}. {back}",
        "finding_line": "    {what}",
        "rejudge": "    Verdicts to give again: {items}",
        "impl": "The implementer decided {n} thing(s) ({o} outside what is left to them).",
        "violations": "{n} record rule violation(s):",
        "no_violations": "No record rule violation.",
        "none_obs": "No observation is recorded.",
        "extra_what": "{what}",
        "glance": "Build: {o} of {n} checks observed. Follows the contract: {c}. Reaches the purpose: {m}.",
        "glance_find": " Contract violations: {violation}. Design gaps: {design}. Predictions corrected: "
                       "{prediction}. Built outside the scope: {extra}.",
    },
}


def observed_hash(contract):
    """The hash an observation of this contract must name: the contract without its build layer."""
    return canonicalize.contract_hash(contract)


def has_observations(contract):
    return bool(((contract.get("walk") or {}).get("observations")))


def feeling_words(text, lang_hint=None):
    """The feeling words (FEELING_WORDS, Korean and English) found in a text, in list order."""
    text = text or ""
    low = text.lower()
    found = [w for w in FEELING_WORDS["ko"] if w in text]
    words = set(_EN_WORD.findall(low))
    for w in FEELING_WORDS["en"]:
        if w in words or any(x.startswith(w) for x in words if len(w) >= 6):
            found.append(w)
    return found


def item_key(check):
    k = check.get("kind")
    if k in ("done", "failure"):
        return (check.get("task"), k, check.get("state"))
    if k == "experience":
        return (check.get("task"), k, check.get("line"))
    if k == "prediction":
        return (None, k, check.get("prediction"))
    return None


def _ends_in(ix, xp, state):
    path = xp.get("path") or []
    return bool(path) and ix.get(path[-1]).get("to") == state


def _line_needs_user(ix, ln, xp, levels=None):
    """A line rests on an assumption or a proposal (unverified), or its prediction is at hypothesis level: only a
    user observation can show that the intent is reached. `levels` holds corrected evidence levels of predictions
    (an observation that differs from a prediction corrects its level; the verdict is given again with it)."""
    if ln and ln.get("alignment") == "unverified":
        return True
    if not xp:
        return False
    return (levels or {}).get(xp.get("id"), xp.get("evidence_level")) == "hypothesis"


def corrected_levels(contract):
    """{prediction id: corrected evidence level} from the valid observations that differ from their prediction."""
    walk = contract.get("walk") or {}
    h = observed_hash(contract)
    ver = (contract.get("version") or {}).get("number")
    out = {}
    for o in walk.get("observations") or []:
        corr = o.get("correction") or {}
        oc = o.get("contract") or {}
        if o.get("prediction_result") != "differs" or not corr.get("evidence_level") or not o.get("evidence"):
            continue
        if oc.get("hash") != h or oc.get("version") != ver or o.get("contract_result") == "violates":
            continue
        xp = o.get("prediction") or (o.get("check") or {}).get("prediction")
        if xp:
            out[xp] = corr["evidence_level"]
    return out


def checks(contract, lang, levels=None):
    """The verification contract as a flat list of checks. `levels`: corrected evidence levels (corrected_levels)."""
    ix = S.Index(contract)
    j = S.scope(contract, lang)
    lines = {ln.get("id"): ln for ln in ix.pic.get("intent_links") or []}
    preds = {x.get("id"): x for x in ix.walk.get("predictions") or []}
    out = []
    for t in j["scope"]:
        if not t["task"]:
            continue
        for v in t["verification"]:
            key = (t["task"], v["kind"], v.get("state") or v.get("line"))
            if v["kind"] == "experience":
                ln_ids = [v["line"]]
                xps = [v["prediction"]]
            else:
                xps = [x for x, xp in preds.items() if xp.get("task") == t["task"] and _ends_in(ix, xp, v["state"])]
                ln_ids = [lid for lid, ln in lines.items()
                          if set((ln.get("experience") or {}).get("refs") or []) & set(xps)]
            needs = any(_line_needs_user(ix, lines.get(l), preds.get((((lines.get(l) or {}).get("experience") or {})
                                                                       .get("refs") or [None])[0]), levels)
                        for l in ln_ids)
            before = any(_line_needs_user(ix, lines.get(l), preds.get((((lines.get(l) or {}).get("experience") or {})
                                                                       .get("refs") or [None])[0]))
                         for l in ln_ids)
            out.append({"key": key, "task": t["task"], "task_name": t["name"], "kind": v["kind"],
                        "ref": key[2], "check": v["check"], "lines": sorted(ln_ids, key=S._id_key),
                        "predictions": sorted(xps, key=S._id_key), "needs_user": needs,
                        "rejudged": needs != before, "now": v["now"]})
    return out, ix, j


def _mismatch(ix, mid):
    return ix.get(mid) if mid and mid.startswith("MIS-") else {}


def compare(contract, lang=None):
    """The comparison (a dict). See the module text."""
    lang = S.lang_of(contract, lang)
    W = WORDS[lang]
    walk = contract.get("walk") or {}
    obs = list(walk.get("observations") or [])
    build = walk.get("build") or {}
    items, ix, j = checks(contract, lang, corrected_levels(contract))
    by_key = {it["key"]: it for it in items}
    h = observed_hash(contract)
    ver = (contract.get("version") or {}).get("number")
    viol = []

    def add(code, item, message, field=None):
        v = {"code": code, "item": item, "message": message}
        if field:
            v["field"] = field
        viol.append(v)

    ready = set(j["ready_steps"])
    released = set(build.get("assumed_released") or []) if build.get("virtual") else set()
    if build.get("assumed_released") and not build.get("virtual"):
        add("OBS_SCOPE_ASSUMED", "build", "assumed_released is only for made-up material (virtual: true); a real "
            "build takes its scope from start_scope.py", "assumed_released")
    in_scope = ready | released
    proposal_review = {}
    for step in j["steps"]:
        if step["id"] not in in_scope or contract.get("start_policy") != "core_questions":
            continue
        for reason in step["reasons"]:
            if reason["kind"] != "proposal":
                continue
            decision = reason["id"]
            if decision not in proposal_review:
                proposal_review[decision] = dict(S.proposal_detail(ix.get(decision), reason["number"]), steps=[])
            proposal_review[decision]["steps"].append(step["label"])
    preds = {x.get("id"): x for x in walk.get("predictions") or []}

    counted = {}      # item key -> [observation]
    valid_ids = []    # observations that count (evidence, this contract version)
    findings = {c: [] for c in CLASSES}
    for o in obs:
        oid = o["id"]
        ch = o.get("check") or {}
        valid = True
        if not o.get("evidence"):
            add("OBS_WITHOUT_EVIDENCE", oid, "the observation names no capture, log or test output", "evidence")
            valid = False
        if o.get("source") == "implementation":
            fw = feeling_words(" ".join([o.get("note") or "", o.get("input") or ""]))
            if fw:
                add("OBS_FEELING_IN_IMPLEMENTATION", oid, "an implementation observation states a feeling (%s); "
                    "feelings are recorded only from a user test" % ", ".join(fw), "note")
        oc = o.get("contract") or {}
        if oc.get("hash") != h or oc.get("version") != ver:
            add("OBS_OTHER_VERSION", oid, "observed contract version %s (%s); the contract is now version %s (%s)"
                % (oc.get("version"), oc.get("hash"), ver, h), "contract")
            valid = False
        if valid:
            valid_ids.append(oid)
        kind = ch.get("kind")
        mis = _mismatch(ix, o.get("mismatch"))
        if o.get("mismatch") and not mis:
            add("DANGLING_REF", oid, "mismatch %s does not exist" % o.get("mismatch"), "mismatch")
        recorded = bool(mis) and oid in (mis.get("observations") or [])
        if kind == "extra":
            tgt = ch.get("target")
            what = None
            if tgt and tgt.startswith("STEP-"):
                st = next((s for s in j["steps"] if s["id"] == tgt), None)
                if st is None:
                    add("DANGLING_REF", oid, "step %s does not exist" % tgt, "check")
                elif st["outside"] or tgt in in_scope:
                    add("OBS_EXTRA_INVALID", oid, "step %s is in the scope (or outside the service); it is not built "
                        "outside the scope" % tgt, "check")
                else:
                    what = ("단계 \"%s\"" if lang == "ko" else "step \"%s\"") % st["label"]
            elif tgt and tgt.startswith("DEC-"):
                d = ix.get(tgt)
                if not d:
                    add("DANGLING_REF", oid, "decision %s does not exist" % tgt, "check")
                elif d.get("status") != "proposed":
                    add("OBS_EXTRA_INVALID", oid, "decision %s is not a proposal" % tgt, "check")
                elif tgt in proposal_review:
                    add("OBS_EXTRA_INVALID", oid, "proposal %s is in the build scope" % tgt, "check")
                else:
                    what = "%s %d \"%s\"" % ("제안" if lang == "ko" else "proposal",
                                             (ix.numbers.get("proposal") or {}).get(tgt) or 0, d.get("title", ""))
            elif ch.get("feature"):
                what = ch["feature"]
            else:
                add("OBS_EXTRA_INVALID", oid, "an extra observation names a held step, a proposal or a feature",
                    "check")
            if what is not None:
                if not recorded or mis.get("cause") != "implementation":
                    add("OBS_EXTRA_UNRECORDED", oid, "something built outside the scope has no mismatch with cause "
                        "implementation that lists this observation", "mismatch")
                if valid:
                    findings["extra"].append({"observation": oid, "what": what, "mismatch": o.get("mismatch")})
            continue
        key = item_key(ch)
        if kind == "prediction":
            if ch.get("prediction") not in preds:
                add("DANGLING_REF", oid, "prediction %s does not exist" % ch.get("prediction"), "check")
                continue
        elif key not in by_key:
            add("DANGLING_REF", oid, "the check %s is not in the verification contract" % "/".join(
                str(x) for x in key or ()), "check")
            continue
        cr = o.get("contract_result")
        pr = o.get("purpose_result")
        if cr == "violates":
            if not recorded or mis.get("cause") != "implementation":
                add("OBS_MISMATCH_UNRECORDED", oid, "the observation differs from the contract and no mismatch with "
                    "cause implementation lists it", "mismatch")
        elif cr == "complies" and pr == "not_met":
            if not recorded or mis.get("cause") not in ("design", "requirement"):
                add("OBS_DESIGN_GAP_MISRECORDED", oid, "the build follows the contract and the purpose is not met; "
                    "this is a design gap: it needs a mismatch with cause design or requirement that lists the "
                    "observation (found: %s)" % (mis.get("cause") if recorded else "none"), "mismatch")
        xp_id = o.get("prediction") or ch.get("prediction") or (
            by_key[key]["predictions"][0] if key in by_key and by_key[key]["kind"] == "experience" else None)
        if o.get("prediction_result") == "differs":
            xp = preds.get(xp_id) or {}
            corr = o.get("correction") or {}
            same = (corr.get("evidence_level") == xp.get("evidence_level")
                    and sorted(corr.get("hypotheses") or []) == sorted(xp.get("hypotheses") or []))
            if not corr or same:
                add("OBS_PREDICTION_NOT_CORRECTED", oid, "the observation differs from prediction %s and its basis "
                    "is not corrected (evidence level %s)" % (xp_id, xp.get("evidence_level")), "correction")
            elif valid and cr != "violates":
                rej = [ln.get("id") for ln in ix.pic.get("intent_links") or []
                       if xp_id in ((ln.get("experience") or {}).get("refs") or [])]
                rej += ["/".join(str(x) for x in it["key"]) for it in items if xp_id in it["predictions"]]
                findings["prediction"].append({"observation": oid, "prediction": xp_id, "what": o.get("note"),
                                               "correction": corr.get("evidence_level"), "rejudge": rej})
        if kind == "prediction":
            continue
        it = by_key[key]
        if pr == "met" and it["needs_user"] and o.get("source") == "implementation":
            others = [x for x in obs if item_key(x.get("check") or {}) == key and x.get("source") == "user_test"
                      and x.get("purpose_result") == "met"]
            if not others:
                add("OBS_PURPOSE_NEEDS_USER", oid, "the intent line rests on an assumption, a proposal or a "
                    "hypothesis-level prediction; an implementation observation alone cannot show it is met",
                    "purpose_result")
        if valid:
            counted.setdefault(key, []).append(o)
            if cr == "violates":
                findings["violation"].append({"observation": oid, "what": o.get("note"), "item": it["check"],
                                              "mismatch": o.get("mismatch")})
            elif cr == "complies" and pr == "not_met":
                findings["design"].append({"observation": oid, "what": o.get("note"), "item": it["check"],
                                           "mismatch": o.get("mismatch")})

    # implementer decisions (what the implementer decided and sent back)
    impl = list(build.get("implementer_decisions") or [])
    outside_impl = 0
    for d in impl:
        if d.get("area") in MAY_AREAS:
            continue
        outside_impl += 1
        mis = _mismatch(ix, d.get("mismatch"))
        if not mis or mis.get("cause") != "implementation":
            add("OBS_EXTRA_UNRECORDED", d["id"], "the implementer decided something the hand-off does not leave to "
                "them (%s) and no mismatch with cause implementation records it" % d.get("area"), "mismatch")
        findings["extra"].append({"implementer_decision": d["id"], "what": d.get("text"), "mismatch": d.get("mismatch")})

    # verdicts per check and per task
    out_items = []
    for it in items:
        os_ = counted.get(it["key"], [])
        if not os_:
            c = "unobserved"
        elif any(o.get("contract_result") == "violates" for o in os_):
            c = "violates"
        elif all(o.get("contract_result") == "complies" for o in os_):
            c = "complies"
        else:
            c = "unobserved"
        pvals = [o.get("purpose_result") for o in os_]
        user_met = any(o.get("purpose_result") == "met" and o.get("source") == "user_test" for o in os_)
        if "not_met" in pvals:
            p = "not_met"
        elif pvals and all(v == "met" for v in pvals) and (user_met or not it["needs_user"]):
            p = "met"
        else:
            p = "unknown"
        out_items.append(dict(it, key=list(it["key"]), contract=c, purpose=p,
                              observations=[o["id"] for o in os_],
                              trials=sum(int(o.get("trials") or 1) for o in os_),
                              sources=sorted({o.get("source") for o in os_})))
    tasks = []
    order = []
    for it in out_items:
        if it["task"] not in order:
            order.append(it["task"])
    done_claim = set(build.get("tasks_done") or [])
    for tid in order:
        its = [x for x in out_items if x["task"] == tid]
        n_obs = sum(1 for x in its if x["contract"] != "unobserved")
        row = {"task": tid, "name": its[0]["task_name"], "items": len(its), "observed": n_obs,
               "complies": sum(1 for x in its if x["contract"] == "complies"),
               "met": sum(1 for x in its if x["purpose"] == "met"),
               "violates": sum(1 for x in its if x["contract"] == "violates"),
               "not_met": sum(1 for x in its if x["purpose"] == "not_met"),
               "checked": n_obs == len(its)}
        tasks.append(row)
        if tid in done_claim and not row["checked"]:
            add("OBS_TASK_DONE_UNOBSERVED", tid, "the task is recorded as checked to the end, but %d of its %d "
                "checks have no observation" % (len(its) - n_obs, len(its)), "tasks_done")
    for tid in sorted(done_claim - set(order), key=S._id_key):
        add("OBS_TASK_DONE_UNOBSERVED", tid, "the task is recorded as checked to the end and has no checks", "tasks_done")
    counts = {c: len(findings[c]) for c in CLASSES}
    tot = {"items": len(out_items), "observed": sum(t["observed"] for t in tasks),
           "complies": sum(t["complies"] for t in tasks), "met": sum(t["met"] for t in tasks)}
    glance = W["glance"].format(n=tot["items"], o=tot["observed"], c=tot["complies"], m=tot["met"]) + \
        W["glance_find"].format(**counts)
    viol.sort(key=lambda v: (v["code"], S._id_key(v["item"]), v.get("field", ""), v["message"]))
    return {"format": FORMAT, "lang": lang,
            "contract": {"name": (contract.get("project") or {}).get("name", ""), "version": ver, "hash": h},
            "virtual": bool(build.get("virtual")), "assumed_released": sorted(released, key=S._id_key),
            "handoff": build.get("handoff"), "observations": len(obs), "valid": valid_ids, "items": out_items, "tasks": tasks,
            "findings": findings, "counts": counts, "totals": tot, "glance": glance,
            "implementer_decisions": {"total": len(impl), "outside": outside_impl},
            "proposal_review": sorted(proposal_review.values(), key=lambda p: p["number"]),
            "violations": viol}


def violations(contract):
    """Rule violations of the observation record, for check_contract.py. Empty without observations or build."""
    walk = contract.get("walk") or {}
    if not walk.get("observations") and not walk.get("build"):
        return []
    return compare(contract)["violations"]


def as_text(r, contract=None):
    """The comparison for a person. Checks are written as the hand-off writes them (build_handoff.clean: no internal
    ids); with the contract, steps are named by their label. The rule violation lines keep their ids, as the
    checker's do."""
    W = WORDS[r["lang"]]
    c = r["contract"]
    out = [W["head"].format(name=c["name"], v=c["version"], h=c["hash"])]
    labels = {}
    if contract is not None:
        labels = {s.get("id"): s.get("label", "") for s in
                  ((contract.get("picture") or {}).get("service_flow") or {}).get("steps") or []}
    if r["virtual"]:
        out.append(W["virtual"])
        if r["assumed_released"]:
            out.append(W["assumed"].format(steps=", ".join(
                ("\"%s\"" % labels[s]) if labels.get(s) else s for s in r["assumed_released"])))
    if not r["observations"]:
        out.append(W["none_obs"])
    out.append(r["glance"])
    out.append(W["trials_note"])
    for t in r["tasks"]:
        out.append(W["task"].format(name=t["name"], n=t["items"], o=t["observed"], c=t["complies"], m=t["met"],
                                    state=W["task_done"] if t["checked"] else W["task_open"]))
        for it in r["items"]:
            if it["task"] != t["task"]:
                continue
            out.append(W["item"].format(check=B.clean(it["check"])))
            out.append(W["item_v"].format(c=W["contract"][it["contract"]], p=W["purpose"][it["purpose"]],
                                          o=len(it["observations"]), t=it["trials"]) +
                       (W["needs_user"] if it["needs_user"] else "") + (W["rejudged"] if it["rejudged"] else ""))
    out.append(W["findings"])
    for cls in CLASSES:
        fs = r["findings"][cls]
        out.append(W["finding"].format(cls=W["class"][cls], n=len(fs), back=W["back"][cls]))
        for f in fs:
            out.append(W["finding_line"].format(what=f.get("what") or ""))
            if f.get("rejudge"):
                out.append(W["rejudge"].format(items="; ".join(_rejudge_names(r, f["rejudge"]))))
    d = r["implementer_decisions"]
    out.append(W["impl"].format(n=d["total"], o=d["outside"]))
    if r["proposal_review"]:
        out.extend(proposal_review_text(r))
    if r["violations"]:
        out.append(W["violations"].format(n=len(r["violations"])))
        for v in r["violations"]:
            field = " [%s]" % v["field"] if "field" in v else ""
            out.append("  %s %s%s: %s" % (v["code"], v["item"], field, v["message"]))
    else:
        out.append(W["no_violations"])
    return "\n".join(out) + "\n"


PROPOSAL_REVIEW = {
    "ko": ("구현에서 다시 확인할 제안", "실제 적용 여부를 확인하고, 틀린 제안은 표시된 범위를 다시 구현합니다."),
    "en": ("Proposals to review after building", "Check which defaults the build used and implement the stated area again if a proposal was wrong."),
}


def proposal_review_text(result):
    lang = result["lang"]
    label = S.WORDS[lang]["proposal"]
    rework = B.PROPOSAL_WORDS[lang]["rework"]
    out = list(PROPOSAL_REVIEW[lang])
    for p in result["proposal_review"]:
        out.append("- %s. %s (%s): %s. %s: %s" % (label.format(n=p["number"]), B.clean(p["title"]),
                   ", ".join(B.clean(s) for s in p["steps"]), B.clean(p["choice"]), rework, B.clean(p["rework"])))
    return out


def _rejudge_names(r, refs):
    """The checks behind the verdicts given again (intent line ids and check keys of the comparison), each named by
    its check text once."""
    out = []
    for ref in refs:
        names = [B.clean(it["check"]) for it in r["items"]
                 if "/".join(str(x) for x in it["key"]) == ref or ref in (it.get("lines") or [])]
        for n in names or [B.clean(ref)]:
            if n and n not in out:
                out.append(n)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare the build (observations) with a Uigwe contract.")
    ap.add_argument("contract")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--lang", choices=("ko", "en"))
    args = ap.parse_args(argv)
    with open(args.contract, encoding="utf-8") as f:
        contract = json.load(f)
    r = compare(contract, args.lang)
    if args.json:
        sys.stdout.write(json.dumps(r, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    else:
        sys.stdout.write(as_text(r, contract))
    if not r["observations"]:
        return 2
    return 1 if r["violations"] else 0


if __name__ == "__main__":
    sys.exit(main())
