"""Set up Uigwe on one computer and show it on a made-up plan. Planning itself follows SKILL.md."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

import check_contract
import question_round
import render_contract
import settings
import start_scope

HERE = Path(__file__).resolve().parent
LANGUAGES = ("en", "ko")
TEXT = {
    "en": {"head": 'Made-up plan "%s"',
           "check": "Planner's sentences copied word for word: %d. Record check: %s.",
           "open": "Open questions: %d. Defaults waiting for a yes: %d. Steps that can start now: %d of %d.",
           "ask": "To ask in round %d:",
           "page": "Page drawn: %d KB, one file. The temporary folder is removed."},
    "ko": {"head": '가상 기획 "%s"',
           "check": "기획자의 문장을 그대로 옮긴 수: %d. 기록 검사: %s.",
           "open": "열린 질문: %d. 확인을 기다리는 제안: %d. 지금 시작할 수 있는 단계: %d/%d.",
           "ask": "%d회차에 물을 것:",
           "page": "그린 페이지: %d KB, 파일 하나. 임시 폴더는 지웁니다."},
}


def example(lang):
    """Check, judge and draw one case in a temporary folder. Nothing outside that folder is written."""
    case = json.loads((HERE / "example.json").read_text(encoding="utf-8"))[lang]
    words = TEXT[lang]
    with tempfile.TemporaryDirectory(prefix="uigwe-") as tmp:
        work = Path(tmp) / "plan"
        shutil.copytree(str(HERE.parent / case["folder"]), str(work))
        path = work / case["contract"]
        contract = json.loads(path.read_text(encoding="utf-8"))
        result = check_contract.check(contract, str(work))
        judged = start_scope.judge(contract, lang)
        ready = [s for s in judged["steps"] if not s["outside"] and s["verdict"] in start_scope.STARTABLE]
        asked = question_round.plan(contract)
        page = work / "contract.html"
        page.write_text(render_contract.render(contract, str(work), lang), encoding="utf-8")
        size = page.stat().st_size // 1024
    print(words["head"] % contract["project"]["name"])
    print(words["check"] % (len(contract["excerpts"]), result["status"].upper()))
    proposed = [d for d in contract["decisions"] if d["status"] == "proposed"]
    print(words["open"] % (result["summary"]["open_items"], len(proposed), len(ready), judged["steps_judged"]))
    print(words["ask"] % asked["round"])
    for row in asked["ask"]:
        print("  %d. %s" % (row["n"], row["question"]))
    print(judged["unlock_sentence"])
    print(words["page"] % size)
    return result["exit_code"]


def preferred():
    """The language of the settings file, or the default. The chosen folder does not have to exist for the example."""
    path = settings.config_path()
    local = settings.read(path) if path.exists() else {}
    lang = settings.fill(settings.read(settings.DEFAULTS), local)["language"]
    if lang not in LANGUAGES:
        raise ValueError("Set language to en or ko.")
    return lang


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["setup", "config", "example"])
    parser.add_argument("--directory")
    parser.add_argument("--lang", choices=LANGUAGES)
    args = parser.parse_args()
    if args.command == "example":
        return example(args.lang or preferred())
    if args.command == "setup":
        settings.setup(args.directory)
        return 0
    cfg = settings.load(args.directory)
    if cfg.get("language") not in LANGUAGES:
        raise ValueError("Set language to en or ko.")
    print(json.dumps(cfg, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    try:
        code = main()
    except (ValueError, OSError, TypeError, AttributeError, KeyError) as exc:
        sys.exit("Check the folder and the configuration before retrying. " + str(exc))
    sys.exit(code)
