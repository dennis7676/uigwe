"""Exercise the detail interview from the CLI through the contract checker."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import SCRIPTS, case_dir, load_contract, run

import canonicalize
import check_contract
import interview_round as I


PHOTO = "async-processing"
REVISION = "contract.start-scope.json"


def cli(script: str, *args: str | Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, Path(SCRIPTS, script + ".py"), *args], capture_output=True)


def next_prompt(contract: Path) -> dict:
    result = cli("next_questions", contract, "--interview", "--json")
    result.check_returncode()
    return json.loads(result.stdout)


def add_preview_recovery(contract: dict) -> None:
    contract["open_items"].append({
        "id": "OPEN-25", "display_number": 25, "status": "open", "kind": "options", "severity": "minor",
        "anchor": "STEP-1", "affects": ["REQ-1"], "interview_batch": 2, "depends_on": ["OPEN-14"],
        "importance": dict.fromkeys(("failure_impact", "reach", "change_cost"), "high"),
        "start_impact": {"level": "other", "reason": "The recovery fits the photo form."},
        "question": "What should the form do if its preview cannot load?",
        "options": ["Show the filename and offer reselection.", "Return to an empty selection."],
        "option_effects": ["The uploader can identify the file and choose again.", "The uploader must choose again."],
        "recommendation": "Keeping the name identifies which photo could not be displayed.",
    })


def apply_reply(contract: dict, round_: dict, prompt: dict, reply: I.Reply, option: int) -> None:
    """Apply a known fictional answer as the skill author would during an interview."""
    qid = prompt["id"]
    question = next(q for q in contract["open_items"] if q["id"] == qid)
    excerpt = f"EX-{len(contract['excerpts']) + 1}"
    decision = f"DEC-{len(contract['decisions']) + 1}"
    aid = f"ANS-{10 + reply.sequence}"
    contract["excerpts"].append({
        "id": excerpt, "source": round_["source"], "location": {"line": reply.line, "column": 1},
        "quote": reply.text,
    })
    contract["decisions"].append({
        "id": decision, "component": "ui", "status": "decided", "title": question["question"],
        "choice": question["options"][option - 1], "evidence": [excerpt], "addresses": ["REQ-1"],
    })
    question.update(status="resolved", resolved_by=decision)
    contract["picture"]["service_flow"]["steps"][0]["refs"].append(decision)
    round_["asked"].append({"question": qid, "pictured": prompt["pictured"]})
    round_["answers"].append({"id": aid, "question": qid, "kind": reply.kind, "excerpts": [excerpt]})
    change = {"answer": aid, "decisions": [decision], "items": [qid, *prompt["pictured"]]}
    round_["changes"].append(change)
    if qid == "OPEN-13":
        label = next(q for q in contract["open_items"] if q["id"] == "OPEN-22")
        label.update(status="resolved", resolved_by=decision, closure_reason="The native label remains in use.")
        change["items"].append(label["id"])
    if qid == "OPEN-14":
        add_preview_recovery(contract)


class DetailInterview(unittest.TestCase):
    def test_one_question_is_selected_and_facts_stay_out_of_both_queues(self) -> None:
        photo = Path(case_dir(PHOTO), REVISION)
        first = cli("next_questions", photo, "--interview", "--json")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(first.stdout, cli("next_questions", photo, "--interview", "--json").stdout)
        result = json.loads(first.stdout)
        self.assertEqual(result["remaining"], 9)
        self.assertEqual([q["id"] for q in result["ask"]], ["OPEN-15"])
        q = result["ask"][0]
        self.assertEqual(q["display_number"], 15)
        self.assertTrue(q["recommended"]["reason"])
        self.assertEqual(len(q["alternatives"]), 1)
        self.assertTrue(q["alternatives"][0]["effect"])

        tool = Path(case_dir("tool-lending-ko"), REVISION)
        self.assertEqual(next_prompt(tool)["ask"], [])
        form = cli("next_questions", photo, "--json", "--budget", "50")
        form.check_returncode()
        asked = json.loads(form.stdout)["ask"]
        self.assertTrue({"OPEN-17", "OPEN-19"} <= {q["id"] for q in asked})
        self.assertTrue({"OPEN-13", "DEC-21"}.isdisjoint(q["id"] for q in asked))

    def test_append_rejects_replacement_and_blank_answers(self) -> None:
        photo = Path(case_dir(PHOTO), REVISION)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "reply.txt")
            journal = Path(tmp, "interview-2.md")
            args = (photo, path, "--single", "OPEN-15", "--out-dir", tmp)
            path.write_bytes(b" \r\n")
            refused = cli("record_answers", *args)
            self.assertEqual(refused.returncode, 1)
            self.assertFalse(journal.exists())

            raw = "JPEG만 받습니다.  \r\n\r\nPNG는 보류합니다.".encode()
            path.write_bytes(raw)
            accepted = cli("record_answers", *args)
            self.assertEqual(accepted.returncode, 0, accepted.stderr)
            saved = journal.read_bytes()
            self.assertEqual(saved.partition(b"\n")[2], raw + b"\n\n")
            path.write_bytes(b"Use the other option.")
            refused = cli("record_answers", *args)
            self.assertEqual(refused.returncode, 1)
            self.assertIn(b"sequence 1 conflicts", refused.stderr)
            self.assertEqual(journal.read_bytes(), saved)

    def test_fictional_dialogue_reaches_confirmation_with_sourced_decisions(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp, PHOTO)
            shutil.copytree(case_dir(PHOTO), workspace)
            fixture = json.loads(Path(workspace, "interview-script.test.json").read_text(encoding="utf-8"))
            contract = load_contract(PHOTO, REVISION)
            path, raw, journal = (workspace / name for name in (REVISION, "reply.txt", "interview-2.md"))
            pre_interview = canonicalize.contract_hash(contract)
            first = fixture["opening"]
            last = fixture["closing"]
            bulk = fixture["bulk"]
            script = [(first["question"], first["reply"], first["option"], False)]
            script += [(qid, bulk["reply"], 1, True) for qid in bulk["questions"]]
            script.append((last["question"], last["reply"], last["option"], False))
            round_ = {
                "number": 2, "mode": "interview", "asked_version": 9, "source": "SRC-5",
                "asked": [], "answers": [], "changes": [],
            }
            expected_kinds = []
            for index, (qid, words, option, bulk_accept) in enumerate(script):
                path.write_text(json.dumps(contract, ensure_ascii=False), encoding="utf-8")
                result = next_prompt(path)
                self.assertEqual([q["id"] for q in result["ask"]], [qid])
                prompt = result["ask"][0]
                raw.write_bytes(words.encode("utf-8"))
                args = ["--bulk-accept"] if bulk_accept else []
                written = cli("record_answers", path, raw, "--single", qid, *args)
                self.assertEqual(written.returncode, 0, written.stderr)
                reply = I.read_replies(journal.read_bytes())[-1]
                self.assertEqual((reply.question, reply.version, reply.sequence), (qid, 9, index + 1))
                expected_kinds.append("bulk_accept" if bulk_accept else "free")
                if index == 0:
                    contract["rounds"].append(round_)
                    contract["sources"].append({
                        "id": round_["source"], "path": journal.name, "kind": fixture["kind"],
                    })
                apply_reply(contract, round_, prompt, reply, option)
                if index == 0:
                    active = check_contract.check(contract, workspace)
                    self.assertEqual(active["violations"], [])

            self.assertEqual([answer["kind"] for answer in round_["answers"]], expected_kinds)
            self.assertEqual({reply.text for reply in I.read_replies(journal.read_bytes()) if reply.kind == "bulk_accept"},
                             {bulk["reply"]})
            self.assertNotIn("OPEN-22", {a["question"] for a in round_["asked"]})
            round_["version"] = 10
            contract["version"] = {"number": 10, "previous_hash": pre_interview,
                                   "changes": [fixture["confirmation"]]}
            path.write_text(json.dumps(contract, ensure_ascii=False), encoding="utf-8")
            final = next_prompt(path)
            self.assertEqual((final["ask"], final["remaining"], final["round"]), ([], 0, 3))
            result = cli("check_contract", path)
            self.assertEqual(result.returncode, 0, result.stdout.decode() + result.stderr.decode())

            round_["answers"][1]["kind"] = "free"
            errors = check_contract.check(contract, workspace)["violations"]
            self.assertIn(("INTERVIEW_ROUND_INVALID", "OPEN-14", "kind"),
                          {(v["code"], v["item"], v.get("field")) for v in errors})

    def test_interview_metadata_requires_a_non_core_choice(self) -> None:
        contract = load_contract(PHOTO, REVISION)
        question = next(q for q in contract["open_items"] if q["id"] == "OPEN-15")
        del question["recommendation"]
        violations = run(contract, PHOTO)["violations"]
        self.assertIn(("INTERVIEW_QUESTION_INVALID", "OPEN-15"),
                      {(v["code"], v["item"]) for v in violations})
