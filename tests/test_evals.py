"""Run the checker against the frozen eval cases in evals/cases/."""
import os
import subprocess
import sys
import unittest

from helpers import (ROOT, SCRIPTS, case_dir, case_names, keys, load_case, load_contract, run)

DEFECT_KINDS = {
    "requirement_conflict", "unsupported_number", "missing_state",
    "restricted_user_type", "altered_quote", "unsupported_decision",
}


class EvalSetShape(unittest.TestCase):
    def test_three_service_kinds(self):
        # The Korean case repeats a service kind, so compare the set of kinds.
        kinds = sorted({load_case(n)["service_kind"] for n in case_names()})
        self.assertEqual(kinds, ["asynchronous processing service", "explanatory web page",
                                 "multi-screen application service"])

    def test_one_normal_case(self):
        self.assertEqual([n for n in case_names() if load_case(n)["normal_input"]], ["explainer-page"])

    def test_every_defect_kind_is_planted(self):
        planted = set()
        for name in case_names():
            for spec in load_case(name)["contracts"].values():
                planted.update(d["kind"] for d in spec["planted_defects"])
        self.assertEqual(planted, DEFECT_KINDS)


class EvalContracts(unittest.TestCase):
    def test_expected_results(self):
        for name in case_names():
            for file_name, spec in sorted(load_case(name)["contracts"].items()):
                with self.subTest(case=name, contract=file_name):
                    result = run(load_contract(name, file_name), name)
                    self.assertEqual(result["exit_code"], spec["expected_exit"], result["violations"])
                    found = keys(result["violations"])
                    for d in spec["planted_defects"]:
                        hits = [k for k in found if k[0] == d["code"] and k[1] == d["item"]
                                and ("field" not in d or k[2] == d["field"])]
                        self.assertTrue(hits, "planted defect %s (%s) not detected in %s" % (d["id"], d["code"], found))
                    # No violation beyond the planted ones.
                    self.assertEqual(len(found), len(spec["planted_defects"]), found)

    def test_good_contract_covers_expected_requirements(self):
        for name in case_names():
            with self.subTest(case=name):
                expected = load_case(name)
                contract = load_contract(name, "contract.good.json")
                got = {(r["id"], r["priority"]) for r in contract["requirements"] if r["status"] == "active"}
                want = {(r["id"], r["priority"]) for r in expected["requirements"]}
                self.assertEqual(got, want)

    def test_good_contract_surfaces_input_findings(self):
        for name in case_names():
            expected = load_case(name)
            contract = load_contract(name, "contract.good.json")
            ids = {o["id"] for k in ("decisions", "hypotheses", "open_items") for o in contract[k]}
            for f in expected["input_findings"]:
                with self.subTest(case=name, finding=f["id"]):
                    self.assertTrue(set(f["good_contract_items"]) <= ids, f)


class CommandLine(unittest.TestCase):
    def test_exit_codes(self):
        script = os.path.join(SCRIPTS, "check_contract.py")
        for name in case_names():
            for file_name, spec in sorted(load_case(name)["contracts"].items()):
                with self.subTest(case=name, contract=file_name):
                    proc = subprocess.run([sys.executable, script, os.path.join(case_dir(name), file_name)],
                                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)
                    self.assertEqual(proc.returncode, spec["expected_exit"], proc.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
