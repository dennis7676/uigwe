"""The unseen Korean case side-dish-preorder-ko: its reference contracts pass the checker, the
planted decisions are in them with the expected labels, and none of its sentences leak into the skill files."""
import os
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, SCRIPTS, case_dir, check_contract, doc_path, load_case, load_contract, run, unseen

NAME = "side-dish-preorder-ko"
CONTRACTS = ("contract.good.json", "contract.start-scope.json")


def items(c):
    return {o["id"]: o for k in ("decisions", "hypotheses", "open_items") for o in c[k]}


class UnseenCaseContracts(unittest.TestCase):
    def test_reference_contracts_pass(self):
        for file_name in CONTRACTS:
            with self.subTest(contract=file_name):
                result = run(load_contract(NAME, file_name), NAME)
                self.assertEqual(result["exit_code"], 0, result["violations"])
                self.assertEqual(result["violations"], [])
                self.assertEqual(result["warnings"], [])

    def test_command_line_from_another_folder(self):
        script = os.path.join(SCRIPTS, "check_contract.py")
        with tempfile.TemporaryDirectory() as tmp:
            for file_name in CONTRACTS:
                with self.subTest(contract=file_name):
                    proc = subprocess.run([sys.executable, script, os.path.join(case_dir(NAME), file_name)],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=tmp)
                    self.assertEqual(proc.returncode, 0, proc.stdout.decode("utf-8"))

    def test_start_scope_contract_uses_core_questions(self):
        c = load_contract(NAME, "contract.start-scope.json")
        self.assertEqual(c["start_policy"], "core_questions")
        proposals = [d for d in c["decisions"] if d["status"] == "proposed"]
        self.assertLessEqual(len(proposals), check_contract.PROPOSAL_CAP)


class PlantedDecisions(unittest.TestCase):
    def setUp(self):
        self.case = load_case(NAME)

    def test_shape_of_the_planted_set(self):
        planted = self.case["planted_decisions"]
        self.assertTrue(6 <= len(planted) <= 8)
        self.assertTrue(2 <= sum(1 for p in planted if p["structural"]) <= 3)
        for p in planted:
            self.assertEqual(p["structural"], p["start_impact"] == "core", p["id"])

    def test_reference_contract_labels_each_planted_decision(self):
        for file_name in CONTRACTS:
            got = items(load_contract(NAME, file_name))
            for p in self.case["planted_decisions"]:
                with self.subTest(contract=file_name, decision=p["id"]):
                    q = got[p["good_contract_items"][0]]
                    self.assertEqual(q["status"], "open")
                    self.assertEqual(q["severity"], p["severity"])
                    self.assertEqual(q["start_impact"]["level"], p["start_impact"])
                    if p.get("default_proposal"):
                        self.assertEqual(q.get("default_proposal"), p["default_proposal"])
                        self.assertEqual(got[p["default_proposal"]]["status"], "proposed")
                    else:
                        self.assertNotIn("default_proposal", q)

    def test_guess_sentences_are_hypotheses(self):
        c = load_contract(NAME, "contract.good.json")
        hyps = {h["id"]: h for h in c["hypotheses"]}
        for f in self.case["input_findings"]:
            if f["kind"] == "guess_word":
                with self.subTest(finding=f["id"]):
                    self.assertEqual(hyps[f["good_contract_items"][0]]["status"], "unverified")
        guesses = [s for s in self.case["verbatim_sentences"] if s.get("note") == "Guess word."]
        self.assertEqual(len(guesses), 2)

    def test_prd_has_table_and_periodless_sentences(self):
        notes = [s.get("note", "") for s in self.case["verbatim_sentences"]]
        self.assertTrue(any("table cell" in n for n in notes))
        self.assertTrue(any("without a period" in n or "no period" in n for n in notes))


class NoLeak(unittest.TestCase):
    """The case stays unseen: its sentences and distinctive words appear nowhere a first-time run reads."""
    WORDS = ("반찬", "포장 완료", "찾아갈 시간")

    def test_case_is_marked_unseen(self):
        self.assertTrue(unseen(NAME))

    def test_words_do_not_appear_in_the_skill_files(self):
        hits = []
        for top in ("docs", "SKILL.md", "examples", "scripts"):
            path = doc_path(top)
            files = [path] if os.path.isfile(path) else [os.path.join(d, f) for d, _, fs in os.walk(path) for f in fs]
            for fp in files:
                try:
                    with open(fp, encoding="utf-8") as fh:
                        text = fh.read()
                except (UnicodeDecodeError, OSError):
                    continue
                hits += [(os.path.relpath(fp, ROOT), w) for w in self.WORDS + (NAME,) if w in text]
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
