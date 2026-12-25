"""Make the observation form for a build and move a filled form into the contract's observations.

Standard library only, Python 3.9 compatible. No network access, no LLM call. The script does not read what an
observation means: it copies each field as written and maps the fixed words of the closed fields (source, the three
results, the evidence level, the area) to their values. It refuses a form made for another contract version or hash.

The form has one block per check of the verification contract (each done state, failure path and experience line
of a task, as in the hand-off), one block per prediction that no experience line carries, one block for something
built outside the scope, and one block for what the implementer decided. A block whose "seen" field is empty is not
an observation and is left out. Add blocks by copying one and giving it the next number.

Usage:
  python3 scripts/record_observations.py form CONTRACT.json [--lang ko|en] [--handoff HANDOFF.json]
  python3 scripts/record_observations.py record CONTRACT.json FILLED.txt -o OUT.json

Exit codes: 0 done, 1 error.
"""
import argparse
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import build_handoff as B  # noqa: E402
import compare_build as C  # noqa: E402
import start_scope as S  # noqa: E402

L = {
    "ko": {
        "title": "Uigwe 관찰 기록",
        "service": "서비스", "version": "계약 버전", "hash": "계약 해시", "handoff": "전달 문서 해시",
        "how": ("쓰는 법: 확인 항목마다 \"보인 것\"에 화면과 결과에서 본 사실을 한두 문장으로 적고, \"증거\"에 캡처, 로그, "
                "시험 출력의 파일 이름을 쉼표로 나눠 적습니다. 보인 것이 빈 항목은 관찰하지 않은 것으로 남습니다. "
                "닫힌 칸에는 괄호 안의 낱말 하나를 적습니다. 감정, 만족, 불안은 출처가 사용자 시험일 때만 적습니다. "
                "[ ] 줄과 \"항목\" 줄은 고치지 않습니다."),
        "check": "확인", "pred": "예측", "extra": "범위 밖", "impl": "구현자가 정한 것",
        "fields": [("item", "항목"), ("user_condition", "사용자 조건"), ("input", "입력과 데이터 상태"),
                   ("note", "보인 것"), ("evidence", "증거"), ("source", "출처 (구현 | 사용자 시험)"),
                   ("trials", "시행 횟수"), ("contract_result", "계약 대조 (준수 | 위반)"),
                   ("purpose_result", "목적 대조 (달성 | 미달 | 알 수 없음)"),
                   ("prediction_result", "예측 대조 (같음 | 다름)"),
                   ("correction_level", "고친 근거 수준 (명세 확정 | 가설 | 구현 관찰 | 사용자 관찰)"),
                   ("correction_hyps", "고친 근거의 가설"), ("correction_note", "고친 근거 설명"),
                   ("mismatch", "불일치")],
        "extra_fields": [("target", "대상 (보류 단계 또는 제안의 id)"), ("feature", "계약에 없는 기능"),
                         ("note", "보인 것"), ("evidence", "증거"), ("source", "출처 (구현 | 사용자 시험)"),
                         ("mismatch", "불일치")],
        "impl_fields": [("text", "내용"), ("area", "영역 (라이브러리 | 저장 구조 | 통신 방식 | 파일 배치 | 글 | 기다림 | "
                                                     "실패 뒤 처리 | 저장 기간 | 볼 수 있는 사람 | 그 밖)"),
                        ("step", "단계"), ("mismatch", "불일치")],
        "words": {
            "source": {"구현": "implementation", "사용자 시험": "user_test"},
            "contract_result": {"준수": "complies", "위반": "violates"},
            "purpose_result": {"달성": "met", "미달": "not_met", "알 수 없음": "unknown"},
            "prediction_result": {"같음": "same", "다름": "differs"},
            "correction_level": {"명세 확정": "derived", "가설": "hypothesis", "구현 관찰": "implementation",
                                 "사용자 관찰": "user_test"},
            "area": {"라이브러리": "library", "저장 구조": "storage_structure", "통신 방식": "communication",
                     "파일 배치": "file_layout", "글": "wording", "기다림": "waiting", "실패 뒤 처리": "failure",
                     "저장 기간": "retention", "볼 수 있는 사람": "visibility", "그 밖": "other"},
        },
        "default_source": "구현",
    },
    "en": {
        "title": "Uigwe observation record",
        "service": "Service", "version": "Contract version", "hash": "Contract hash", "handoff": "Hand-off hash",
        "how": ("How to fill in: for each check write in \"Seen\" what the screen and the result showed, in one or two "
                "sentences, and in \"Evidence\" the file names of captures, logs or test output, separated by commas. "
                "A check whose \"Seen\" is empty stays not observed. In a closed field write one of the words in "
                "brackets. Feelings, satisfaction and worry are written only when the source is a user test. Do not "
                "change the [ ] lines and the \"Item\" lines."),
        "check": "Check", "pred": "Prediction", "extra": "Outside the scope", "impl": "Decided by the implementer",
        "fields": [("item", "Item"), ("user_condition", "User condition"), ("input", "Input and data state"),
                   ("note", "Seen"), ("evidence", "Evidence"), ("source", "Source (implementation | user test)"),
                   ("trials", "Trials"), ("contract_result", "Contract (complies | violates)"),
                   ("purpose_result", "Purpose (met | not met | unknown)"),
                   ("prediction_result", "Prediction (same | differs)"),
                   ("correction_level", "Corrected evidence level (derived | hypothesis | implementation | user test)"),
                   ("correction_hyps", "Corrected hypotheses"), ("correction_note", "Corrected basis"),
                   ("mismatch", "Mismatch")],
        "extra_fields": [("target", "Target (id of a held step or a proposal)"), ("feature", "Feature not in the contract"),
                         ("note", "Seen"), ("evidence", "Evidence"), ("source", "Source (implementation | user test)"),
                         ("mismatch", "Mismatch")],
        "impl_fields": [("text", "What"), ("area", "Area (library | storage structure | communication | file layout | "
                                                  "wording | waiting | failure | retention | visibility | other)"),
                        ("step", "Step"), ("mismatch", "Mismatch")],
        "words": {
            "source": {"implementation": "implementation", "user test": "user_test"},
            "contract_result": {"complies": "complies", "violates": "violates"},
            "purpose_result": {"met": "met", "not met": "not_met", "unknown": "unknown"},
            "prediction_result": {"same": "same", "differs": "differs"},
            "correction_level": {"derived": "derived", "hypothesis": "hypothesis", "implementation": "implementation",
                                 "user test": "user_test"},
            "area": {"library": "library", "storage structure": "storage_structure", "communication": "communication",
                     "file layout": "file_layout", "wording": "wording", "waiting": "waiting", "failure": "failure",
                     "retention": "retention", "visibility": "visibility", "other": "other"},
        },
        "default_source": "implementation",
    },
}


class FormError(ValueError):
    pass


def _label(field):
    """The key of a field line: its name without the bracketed choices."""
    return field.split(" (")[0]


def form(contract, lang=None, handoff_hash=""):
    lang = S.lang_of(contract, lang)
    X = L[lang]
    items, ix, j = C.checks(contract, lang)
    c_hash = C.observed_hash(contract)
    out = [X["title"],
           "%s: %s" % (X["service"], (contract.get("project") or {}).get("name", "")),
           "%s: %s" % (X["version"], (contract.get("version") or {}).get("number")),
           "%s: %s" % (X["hash"], c_hash),
           "%s: %s" % (X["handoff"], handoff_hash or ""),
           X["how"], ""]
    preds = ix.walk.get("predictions") or []
    n = 0
    covered = set()
    for it in items:
        n += 1
        uc = ""
        xps = [ix.get(x) for x in it["predictions"]]
        if xps and xps[0]:
            uc = xps[0].get("user_condition", "")
        else:
            ucs = ix.get(it["task"]).get("user_conditions") or []
            uc = ucs[0] if ucs else ""
        if it["kind"] == "experience":
            covered.update(it["predictions"])
        out.append("[%s %d] %s" % (X["check"], n, B.clean(it["check"])))
        for key, name in X["fields"]:
            val = ""
            if key == "item":
                val = "%s %s %s" % it["key"]
            elif key == "user_condition":
                val = uc
            elif key == "source":
                val = X["default_source"]
            elif key == "trials":
                val = "1"
            out.append("%s: %s" % (_label(name) if key in ("item", "user_condition") else name, val))
        out.append("")
    for xp in preds:
        if xp.get("id") in covered:
            continue
        n += 1
        out.append("[%s %d] %s" % (X["pred"], n, B.clean(xp.get("scene", ""))))
        for key, name in X["fields"]:
            val = ""
            if key == "item":
                val = "- prediction %s" % xp["id"]
            elif key == "user_condition":
                val = xp.get("user_condition", "")
            elif key == "source":
                val = X["default_source"]
            elif key == "trials":
                val = "1"
            if key in ("contract_result", "purpose_result"):
                continue
            out.append("%s: %s" % (_label(name) if key in ("item", "user_condition") else name, val))
        out.append("")
    out.append("[%s 1]" % X["extra"])
    for key, name in X["extra_fields"]:
        out.append("%s: %s" % (name, X["default_source"] if key == "source" else ""))
    out.append("")
    out.append("[%s 1]" % X["impl"])
    for key, name in X["impl_fields"]:
        out.append("%s: " % name)
    return "\n".join(x.rstrip() for x in out) + "\n"


def parse(text, lang):
    """{"meta": {...}, "blocks": [(kind, n, {key: value})]} from a filled form, word for word."""
    X = L[lang]
    names = {}
    for kind, fields in (("check", X["fields"]), ("extra", X["extra_fields"]), ("impl", X["impl_fields"])):
        for key, name in fields:
            names.setdefault(kind, {})[name] = key
            names[kind][_label(name)] = key
    names["pred"] = names["check"]
    heads = {X["check"]: "check", X["pred"]: "pred", X["extra"]: "extra", X["impl"]: "impl"}
    head_re = re.compile(r"^\[(%s) (\d+)\]" % "|".join(re.escape(h) for h in heads))
    meta = {}
    blocks = []
    cur = None
    last = None
    for raw in text.replace("\r\n", "\n").split("\n"):
        line = raw.rstrip()
        m = head_re.match(line)
        if m:
            cur = (heads[m.group(1)], int(m.group(2)), {})
            blocks.append(cur)
            last = None
            continue
        if cur is None:
            for key, word in (("version", X["version"]), ("hash", X["hash"]), ("handoff", X["handoff"])):
                if line.startswith(word + ":"):
                    meta[key] = line[len(word) + 1:].strip()
            continue
        if not line.strip():
            last = None
            continue
        k, sep, v = line.partition(": ")
        if not sep and line.endswith(":"):
            k, v = line[:-1], ""
            sep = True
        key = names[cur[0]].get(k) if sep else None
        if key:
            cur[2][key] = v.strip()
            last = key
        elif last:
            cur[2][last] = (cur[2][last] + "\n" + line.strip()).strip()
    return {"meta": meta, "blocks": blocks}


def _word(X, field, value, where):
    if not value:
        return None
    w = X["words"][field]
    if value not in w:
        raise FormError("%s: \"%s\" is not one of %s" % (where, value, ", ".join(w)))
    return w[value]


def _next(ids, prefix):
    nums = [int(i.split("-")[1]) for i in ids if i.startswith(prefix + "-")]
    return max(nums + [0]) + 1


def record(contract, text, lang=None):
    """A copy of the contract with the observations and implementer decisions of a filled form added."""
    lang = S.lang_of(contract, lang)
    X = L[lang]
    p = parse(text, lang)
    meta = p["meta"]
    ver = (contract.get("version") or {}).get("number")
    h = C.observed_hash(contract)
    if str(meta.get("version")) != str(ver):
        raise FormError("the form is for contract version %s, the contract is version %s" % (meta.get("version"), ver))
    if meta.get("hash") != h:
        raise FormError("the form is for contract hash %s, the contract hash is %s" % (meta.get("hash"), h))
    items, ix, j = C.checks(contract, lang)
    known = {"%s %s %s" % it["key"]: it for it in items}
    out = json.loads(json.dumps(contract))
    walk = out.setdefault("walk", {})
    obs = walk.setdefault("observations", [])
    oid = _next([o["id"] for o in obs], "OBS")
    build = walk.get("build") or {}
    impl = list(build.get("implementer_decisions") or [])
    iid = _next([d["id"] for d in impl], "IMPL")
    handoff = meta.get("handoff") or None
    for kind, n, f in p["blocks"]:
        where = "[%s %d]" % ({"check": X["check"], "pred": X["pred"], "extra": X["extra"], "impl": X["impl"]}[kind], n)
        if kind == "impl":
            if not f.get("text"):
                continue
            d = {"id": "IMPL-%d" % iid, "text": f["text"], "area": _word(X, "area", f.get("area"), where) or "other"}
            for k in ("step", "mismatch"):
                if f.get(k):
                    d[k] = f[k]
            impl.append(d)
            iid += 1
            continue
        if not f.get("note"):
            continue
        o = {"id": "OBS-%d" % oid}
        if kind == "extra":
            o["check"] = {"kind": "extra"}
            if f.get("target"):
                o["check"]["target"] = f["target"]
            if f.get("feature"):
                o["check"]["feature"] = f["feature"]
        else:
            item = f.get("item", "")
            if item.startswith("- prediction "):
                o["check"] = {"kind": "prediction", "prediction": item.split()[-1]}
            elif item in known:
                t, k, ref = known[item]["key"]
                o["check"] = {"kind": k, "task": t}
                o["check"]["line" if k == "experience" else "state"] = ref
                if k == "experience":
                    o["prediction"] = known[item]["predictions"][0]
            else:
                raise FormError("%s: the item line \"%s\" was changed or is not in the contract" % (where, item))
            if f.get("user_condition"):
                o["user_condition"] = f["user_condition"]
            if f.get("input"):
                o["input"] = f["input"]
        o["note"] = f["note"]
        o["evidence"] = [e.strip() for e in re.split(r"[,\n]", f.get("evidence") or "") if e.strip()]
        o["source"] = _word(X, "source", f.get("source"), where) or "implementation"
        o["contract"] = {"version": ver, "hash": h}
        if handoff:
            o["handoff"] = handoff
        if kind != "extra":
            if f.get("trials"):
                if not f["trials"].isdigit() or int(f["trials"]) < 1:
                    raise FormError("%s: trials must be a whole number of at least 1" % where)
                o["trials"] = int(f["trials"])
            for k in ("contract_result", "purpose_result", "prediction_result"):
                v = _word(X, k, f.get(k), where)
                if v:
                    o[k] = v
            lvl = _word(X, "correction_level", f.get("correction_level"), where)
            if lvl or f.get("correction_note"):
                o["correction"] = {"evidence_level": lvl or "", "note": f.get("correction_note") or ""}
                hyps = [x.strip() for x in re.split(r"[,\s]+", f.get("correction_hyps") or "") if x.strip()]
                if hyps:
                    o["correction"]["hypotheses"] = hyps
        if f.get("mismatch"):
            o["mismatch"] = f["mismatch"]
        obs.append(o)
        oid += 1
    if impl or build:
        build = dict(build)
        if impl:
            build["implementer_decisions"] = impl
        if handoff and "handoff" not in build:
            build["handoff"] = handoff
        walk["build"] = build
    return out


def file_hash(path):
    with open(path, "rb") as f:
        return "sha256:" + hashlib.sha256(f.read()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Observation form and record for a Uigwe build.")
    sub = ap.add_subparsers(dest="cmd")
    a = sub.add_parser("form")
    a.add_argument("contract")
    a.add_argument("--lang", choices=("ko", "en"))
    a.add_argument("--handoff", help="handoff.json the build was made from (its hash goes into the form)")
    b = sub.add_parser("record")
    b.add_argument("contract")
    b.add_argument("filled")
    b.add_argument("-o", "--out", required=True)
    b.add_argument("--lang", choices=("ko", "en"))
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.print_help()
        return 1
    with open(args.contract, encoding="utf-8") as f:
        contract = json.load(f)
    if args.cmd == "form":
        sys.stdout.write(form(contract, args.lang, file_hash(args.handoff) if args.handoff else ""))
        return 0
    with open(args.filled, encoding="utf-8") as f:
        text = f.read()
    try:
        out = record(contract, text, args.lang)
    except FormError as exc:
        print("uigwe record observations: %s" % exc, file=sys.stderr)
        return 1
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(json.dumps(out, ensure_ascii=False, indent=2) + "\n")
    print("uigwe record observations: %d observation(s) in %s" % (
        len(out.get("walk", {}).get("observations") or []), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
