"""The canonical hash ignores metadata and order, and changes with the body."""
import copy
import json
import os
import subprocess
import sys
import unittest

from helpers import ROOT, SCRIPTS, canonicalize, case_dir, case_names, load_contract


class CanonicalHash(unittest.TestCase):
    def test_same_data_same_hash(self):
        for name in case_names():
            with self.subTest(case=name):
                a = load_contract(name, "contract.good.json")
                b = json.loads(json.dumps(a, sort_keys=True))
                self.assertEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(b))

    def test_metadata_is_excluded(self):
        a = load_contract("explainer-page", "contract.good.json")
        b = copy.deepcopy(a)
        b["meta"] = {"generated_at": "2030-01-01T00:00:00Z", "run_id": "another-run"}
        c = copy.deepcopy(a)
        del c["meta"]
        self.assertEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(b))
        self.assertEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(c))

    def test_order_of_items_and_references_is_ignored(self):
        a = load_contract("async-processing", "contract.good.json")
        b = copy.deepcopy(a)
        for key in ("excerpts", "requirements", "decisions", "open_items"):
            b[key].reverse()
        for r in b["requirements"]:
            r["excerpts"].reverse()
            r["user_types"].reverse()
        self.assertEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(b))

    def test_option_order_is_kept(self):
        a = load_contract("async-processing", "contract.good.json")
        b = copy.deepcopy(a)
        b["open_items"][0]["options"].reverse()
        self.assertNotEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(b))

    def test_body_change_changes_hash(self):
        a = load_contract("multi-step-application", "contract.good.json")
        b = copy.deepcopy(a)
        b["excerpts"][0]["quote"] += " "
        self.assertNotEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(b))

    def test_command_line_is_stable(self):
        path = os.path.join(case_dir("explainer-page"), "contract.good.json")
        script = os.path.join(SCRIPTS, "canonicalize.py")
        outs = [subprocess.run([sys.executable, script, path], stdout=subprocess.PIPE, cwd=ROOT).stdout
                for _ in range(2)]
        self.assertEqual(outs[0], outs[1])
        self.assertTrue(outs[0].decode("ascii").startswith("sha256:"))


if __name__ == "__main__":
    unittest.main()
