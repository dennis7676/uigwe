"""Checker rules not covered by the planted eval defects, using modified copies of good contracts."""
import copy
import unittest

from helpers import check_contract, keys, load_contract, run

CASE = "multi-step-application"


def good():
    # Record rules only. The walk and picture sections refer to decisions and
    # open items that these tests remove, so they are left out here (see
    # test_walk.py and test_picture.py).
    c = copy.deepcopy(load_contract(CASE, "contract.good.json"))
    c.pop("walk", None)
    c.pop("picture", None)
    return c


def by_id(items, oid):
    return [x for x in items if x["id"] == oid][0]


def codes(contract):
    return keys(run(contract, CASE)["violations"])


class ChainRules(unittest.TestCase):
    def test_unlinked_must_requirement(self):
        c = good()
        c["decisions"] = [d for d in c["decisions"] if d["id"] != "DEC-7"]
        self.assertEqual(codes(c), [])  # still linked through open item OPEN-3
        c["open_items"] = [o for o in c["open_items"] if o["id"] != "OPEN-3"]
        self.assertEqual(codes(c), [("UNLINKED_REQUIREMENT", "REQ-10", None)])

    def test_should_requirement_may_stay_unlinked(self):
        c = good()
        c["hypotheses"] = []
        self.assertEqual(codes(c), [])

    def test_requirement_without_excerpt(self):
        c = good()
        by_id(c["requirements"], "REQ-3")["excerpts"] = []
        self.assertEqual(codes(c), [("UNSOURCED_REQUIREMENT", "REQ-3", None)])

    def test_link_through_constraint(self):
        c = good()
        c["constraints"].append({"id": "CON-1", "statement": "Export includes every application.",
                                 "derived_from": ["REQ-10"], "reasoning": "Coordinators see all applications."})
        by_id(c["decisions"], "DEC-7")["addresses"] = ["CON-1"]
        self.assertEqual(codes(c), [])

    def test_dangling_reference(self):
        c = good()
        by_id(c["decisions"], "DEC-1")["evidence"].append("EX-99")
        self.assertEqual(codes(c), [("DANGLING_REF", "DEC-1", "evidence")])

    def test_evidence_that_does_not_exist_is_unsupported(self):
        c = good()
        by_id(c["decisions"], "DEC-1")["evidence"] = ["EX-99"]
        self.assertEqual(codes(c), [("DANGLING_REF", "DEC-1", "evidence"), ("UNSUPPORTED_DECISION", "DEC-1", None)])

    def test_duplicate_id(self):
        c = good()
        c["decisions"].append(copy.deepcopy(by_id(c["decisions"], "DEC-1")))
        self.assertIn(("DUPLICATE_ID", "DEC-1", None), codes(c))


class NumberRules(unittest.TestCase):
    def test_declared_assumption_allows_a_number(self):
        c = good()
        d = by_id(c["decisions"], "DEC-6")
        d["choice"] = "The status link expires after 30 days."
        self.assertEqual(codes(c), [("UNSUPPORTED_NUMBER", "DEC-6", "30")])
        c["hypotheses"].append({"id": "HYP-2", "statement": "A 30 day link lifetime is long enough.",
                                "basis": "Proposed by the planner; not stated by the owner.", "severity": "minor",
                                "status": "unverified", "affects": ["DEC-6"]})
        d["assumed_numbers"] = [{"value": "30", "hypothesis": "HYP-2"}]
        self.assertEqual(codes(c), [])

    def test_number_supported_through_addressed_requirement(self):
        c = good()
        by_id(c["requirements"], "REQ-9")["priority"] = "must"
        c["decisions"].append({"id": "DEC-9", "component": "ui", "status": "decided", "title": "Short form",
                               "choice": "Keep the flow under 5 minutes.", "evidence": ["EX-1"],
                               "addresses": ["REQ-9"]})
        self.assertEqual(codes(c), [])


class ConflictRules(unittest.TestCase):
    def test_open_item_can_register_a_conflict(self):
        c = good()
        del by_id(c["decisions"], "DEC-3")["resolves"]
        self.assertEqual(codes(c), [("REQUIREMENT_CONFLICT", "REQ-6|REQ-7", "application.edit_after_submit")])
        c["open_items"].append({"id": "OPEN-6", "question": "Can applicants edit after submitting?",
                                "kind": "options", "options": ["Yes, until the lottery", "No"],
                                "severity": "critical", "status": "open", "affects": ["REQ-6", "REQ-7"],
                                "conflict": ["REQ-6", "REQ-7"]})
        self.assertEqual(codes(c), [])

    def test_withdrawn_requirement_does_not_conflict(self):
        c = good()
        del by_id(c["decisions"], "DEC-3")["resolves"]
        by_id(c["requirements"], "REQ-6")["status"] = "withdrawn"
        self.assertEqual(codes(c), [])


class StateAndUserTypeRules(unittest.TestCase):
    def test_not_applicable_counts_as_a_state(self):
        c = good()
        self.assertIn("not_applicable", by_id(c["operations"], "OP-2")["states"]["empty"])
        del by_id(c["operations"], "OP-2")["states"]["empty"]
        self.assertEqual(codes(c), [("MISSING_STATE", "OP-2", "empty")])

    def test_exclusion_with_evidence_is_allowed(self):
        c = good()
        d = by_id(c["decisions"], "DEC-1")
        d["applies_to"] = ["UT-1"]
        self.assertEqual(codes(c), [("NARROWED_USER_TYPE", "DEC-1", "UT-2")])
        d["excluded_user_types"] = [{"user_type": "UT-2", "evidence": []}]
        self.assertEqual(codes(c), [("NARROWED_USER_TYPE", "DEC-1", "UT-2"),
                                    ("UNSUPPORTED_EXCLUSION", "DEC-1", "excluded_user_types")])
        d["excluded_user_types"] = [{"user_type": "UT-2", "evidence": ["EX-3"]}]
        self.assertEqual(codes(c), [])

    def test_user_type_without_requirement(self):
        c = good()
        c["user_types"].append({"id": "UT-4", "name": "Neighbor", "excerpts": []})
        self.assertEqual(codes(c), [("USER_TYPE_UNCOVERED", "UT-4", None), ("USER_TYPE_UNSOURCED", "UT-4", None)])


class HypothesisAndOpenItemRules(unittest.TestCase):
    def test_critical_hypothesis_needs_a_test_or_an_open_item(self):
        c = good()
        h = by_id(c["hypotheses"], "HYP-1")
        h["severity"] = "critical"
        del h["check"]
        self.assertEqual(codes(c), [("HYPOTHESIS_UNHANDLED", "HYP-1", None)])
        h["open_item"] = "OPEN-1"
        self.assertEqual(codes(c), [])

    def test_open_item_kinds(self):
        c = good()
        by_id(c["open_items"], "OPEN-4")["options"] = ["Retry"]
        by_id(c["open_items"], "OPEN-1")["options"] = ["Show 'not selected'", "Show nothing"]
        del by_id(c["open_items"], "OPEN-2")["situation_report"]
        self.assertEqual(codes(c), [("OPEN_ITEM_INVALID", "OPEN-1", "options"),
                                    ("OPEN_ITEM_INVALID", "OPEN-2", "situation_report"),
                                    ("OPEN_ITEM_INVALID", "OPEN-4", "options")])


class DesignAndSchema(unittest.TestCase):
    def test_design_asset_source(self):
        c = good()
        c["design"]["asset_source"] = {"bundle": "garden-kit", "version": None, "fallback": None}
        self.assertEqual(codes(c), [("DESIGN_ASSET_INCOMPLETE", "design.asset_source", "version")])
        c["design"]["asset_source"]["version"] = "1.0.0"
        self.assertEqual(codes(c), [])

    def test_schema_errors(self):
        c = good()
        del c["design"]
        by_id(c["requirements"], "REQ-1")["priority"] = "urgent"
        c["sources"][0]["path"] = "/outside.md"
        result = run(c, CASE)
        self.assertEqual(result["exit_code"], 1)
        items = sorted(v["item"] for v in result["violations"])
        self.assertEqual(items, ["$", "$.requirements[0].priority", "$.sources[0].path"])
        self.assertTrue(all(v["code"] == "SCHEMA_ERROR" for v in result["violations"]))

    def test_parent_directory_path_is_rejected(self):
        c = good()
        c["sources"][0]["path"] = "../prd.md"
        self.assertEqual(codes(c), [("SCHEMA_ERROR", "$.sources[0].path", None)])

    def test_missing_source_file(self):
        c = good()
        c["sources"][0]["path"] = "missing.md"
        self.assertEqual(codes(c), [("SOURCE_MISSING", "SRC-1", None)])



class GuessWords(unittest.TestCase):
    """A decided choice with a guess word is a warning (docs/procedure.md, Step 1.7)."""

    def guess_warnings(self, contract, name):
        return [w["item"] for w in run(contract, name)["warnings"] if w["code"] == "DECIDED_GUESS_WORD"]

    def test_decided_choice_with_a_guess_word_is_reported(self):
        for name, word in (("tool-lending-ko", "\ubcf4\ud1b5"), ("multi-step-application", "usually")):
            c = copy.deepcopy(load_contract(name, "contract.good.json"))
            d = [x for x in c["decisions"] if x["status"] == "decided"][0]
            d["choice"] = word + " " + d["choice"]
            with self.subTest(case=name):
                self.assertEqual(self.guess_warnings(c, name), [d["id"]])
                d["status"] = "proposed"
                d["rationale"] = d.get("rationale") or "test"
                self.assertEqual(self.guess_warnings(c, name), [])

    def test_the_kept_contracts_have_no_guess_word_warning(self):
        for name in ("async-processing", "explainer-page", "multi-step-application", "tool-lending-ko"):
            for k in ("contract.good.json", "contract.start-scope.json", "contract.information-model.json"):
                try:
                    c = load_contract(name, k)
                except (IOError, OSError):
                    continue
                with self.subTest(case=name, contract=k):
                    self.assertEqual(self.guess_warnings(c, name), [])


class ProposalCap(unittest.TestCase):
    """More than PROPOSAL_CAP open proposals is a warning (PROPOSALS_OVER_CAP), not a violation."""

    def cap_warnings(self, c, name=CASE):
        return [w["item"] for w in run(c, name)["warnings"] if w["code"] == "PROPOSALS_OVER_CAP"]

    def with_proposals(self, n):
        c = copy.deepcopy(load_contract(CASE, "contract.good.json"))
        model = [d for d in c["decisions"] if d["status"] == "proposed"][0]
        have = sum(1 for d in c["decisions"] if d["status"] == "proposed")
        for i in range(n - have):
            d = copy.deepcopy(model)
            d["id"] = "DEC-%d" % (100 + i)
            c["decisions"].append(d)
        return c

    def test_cap_is_one_constant(self):
        self.assertEqual(check_contract.PROPOSAL_CAP, 12)

    def test_over_the_cap_warns_and_still_passes(self):
        c = self.with_proposals(check_contract.PROPOSAL_CAP + 1)
        result = run(c, CASE)
        self.assertEqual(self.cap_warnings(c), ["decisions"])
        self.assertNotIn("PROPOSALS_OVER_CAP", [v["code"] for v in result["violations"]])

    def test_at_the_cap_does_not_warn(self):
        self.assertEqual(self.cap_warnings(self.with_proposals(check_contract.PROPOSAL_CAP)), [])
        self.assertEqual(self.cap_warnings(load_contract(CASE, "contract.good.json")), [])

    def test_kept_contracts(self):
        # The two start-scope contracts were written before the cap.
        over = []
        for name in ("async-processing", "explainer-page", "multi-step-application", "tool-lending-ko"):
            for k in ("contract.good.json", "contract.start-scope.json", "contract.information-model.json"):
                try:
                    c = load_contract(name, k)
                except (IOError, OSError):
                    continue
                if self.cap_warnings(c, name):
                    over.append((name, k))
        self.assertEqual(over, [("async-processing", "contract.start-scope.json"),
                                ("tool-lending-ko", "contract.start-scope.json")])


if __name__ == "__main__":
    unittest.main()
