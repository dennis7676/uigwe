"""Walk step: tasks, transitions, experience predictions and intent mismatches."""
import copy
import os
import subprocess
import sys
import unittest

from helpers import (ROOT, SCRIPTS, canonicalize, case_dir, case_names, check_contract, keys, load_case,
                     load_contract, run)

WALK_DEFECT_KINDS = {
    "task_cannot_complete", "failure_without_recovery", "wait_without_notice", "blocked_user_type",
    "contradicts_intent",
}


def walk_specs():
    for name in case_names():
        for file_name, spec in sorted(load_case(name)["walk"]["contracts"].items()):
            yield name, file_name, spec


def good(name):
    return copy.deepcopy(load_contract(name, "contract.good.json"))


def find(items, item_id):
    return [x for x in items if x["id"] == item_id][0]


def transition(contract, tr_id):
    for task in contract["walk"]["tasks"]:
        for tr in task["transitions"]:
            if tr["id"] == tr_id:
                return tr
    raise KeyError(tr_id)


def codes(contract, name):
    return keys(run(contract, name)["violations"])


class WalkEvalSet(unittest.TestCase):
    def test_every_case_has_walk_data(self):
        for name in case_names():
            with self.subTest(case=name):
                self.assertIn("walk", load_contract(name, "contract.good.json"))
                self.assertIn("contract.walk-defective.json", load_case(name)["walk"]["contracts"])

    def test_every_walk_defect_kind_is_planted(self):
        planted = set()
        for _, _, spec in walk_specs():
            planted.update(d["kind"] for d in spec["planted_defects"])
        self.assertTrue(WALK_DEFECT_KINDS <= planted, WALK_DEFECT_KINDS - planted)

    def test_expected_results(self):
        for name, file_name, spec in walk_specs():
            with self.subTest(case=name, contract=file_name):
                result = run(load_contract(name, file_name), name)
                self.assertEqual(result["exit_code"], spec["expected_exit"], result["violations"])
                found = keys(result["violations"])
                for d in spec["planted_defects"]:
                    hits = [k for k in found if k[0] == d["code"] and k[1] == d["item"]
                            and ("field" not in d or k[2] == d["field"])]
                    self.assertTrue(hits, "planted defect %s (%s) not detected in %s" % (d["id"], d["code"], found))
                self.assertEqual(len(found), len(spec["planted_defects"]), found)

    def test_exit_codes(self):
        script = os.path.join(SCRIPTS, "check_contract.py")
        for name, file_name, spec in walk_specs():
            with self.subTest(case=name, contract=file_name):
                proc = subprocess.run([sys.executable, script, os.path.join(case_dir(name), file_name)],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)
                self.assertEqual(proc.returncode, spec["expected_exit"], proc.stdout.decode("utf-8"))

    def test_good_contract_tasks(self):
        for name in case_names():
            with self.subTest(case=name):
                want = {(t["id"], tuple(sorted(t["user_conditions"])), tuple(sorted(t["requirements"])))
                        for t in load_case(name)["walk"]["tasks"]}
                got = {(t["id"], tuple(sorted(t["user_conditions"])), tuple(sorted(t["requirements"])))
                       for t in load_contract(name, "contract.good.json")["walk"]["tasks"]}
                self.assertEqual(got, want)

    def test_good_contract_records_required_mismatches(self):
        for name in case_names():
            mismatches = {m["id"]: m for m in load_contract(name, "contract.good.json")["walk"]["mismatches"]}
            for want in load_case(name)["walk"]["required_mismatches"]:
                with self.subTest(case=name, mismatch=want["id"]):
                    got = mismatches[want["id"]]
                    for field in ("severity", "kind", "scope"):
                        self.assertEqual(got[field], want[field])
                    self.assertEqual(got.get("blocks_completion", False), want.get("blocks_completion", False))

    def test_good_contract_held_findings(self):
        for name in case_names():
            with self.subTest(case=name):
                held = run(load_contract(name, "contract.good.json"), name)["held"]
                want = sorted(load_case(name)["walk"]["held"],
                              key=lambda h: (h["code"], h["item"], h.get("field", ""), h["by"]))
                self.assertEqual(held, want)


class Section116Counterexample(unittest.TestCase):
    """Every component exists, but the task cannot be finished."""
    name = "async-processing"

    def test_components_are_complete_but_the_task_cannot_finish(self):
        contract = good(self.name)
        task = find(contract["walk"]["tasks"], "TASK-1")
        for tr in task["transitions"]:
            for part in check_contract.TRANSITION_PARTS:
                self.assertIn(part, tr)
        result = run(contract, self.name)
        self.assertEqual(result["violations"], [])
        self.assertIn({"code": "TASK_CANNOT_COMPLETE", "item": "TASK-1", "field": "UC-1", "by": "MIS-1"},
                      result["held"])
        mis = find(contract["walk"]["mismatches"], "MIS-1")
        self.assertEqual(mis["kind"], "options")
        self.assertGreaterEqual(len(mis["handling"]["small_test"]["options"]), 2)

    def test_without_the_mismatch_the_task_is_reported(self):
        contract = good(self.name)
        contract["walk"]["mismatches"] = [m for m in contract["walk"]["mismatches"] if m["id"] != "MIS-1"]
        for xp in contract["walk"]["predictions"]:
            if xp["intent"].get("mismatch") == "MIS-1":
                del xp["intent"]["mismatch"]
        for st in find(contract["walk"]["tasks"], "TASK-1")["states"]:
            if st.get("end") == {"mismatch": "MIS-1"}:
                del st["end"]
        found = codes(contract, self.name)
        self.assertIn(("TASK_CANNOT_COMPLETE", "TASK-1", "UC-1"), found)
        self.assertIn(("DEAD_END_STATE", "ST-3", None), found)
        self.assertIn(("MISMATCH_UNRECORDED", "XP-2", None), found)

    def test_adding_a_way_back_completes_the_task(self):
        # Alternative A: a list of past uploads leads back from the closed page.
        contract = good(self.name)
        walk = contract["walk"]
        walk["components"]["screens"].append({"id": "SCR-9", "name": "Past uploads", "basis": ["OPEN-1"]})
        task = find(walk["tasks"], "TASK-1")
        task["transitions"].append({
            "id": "TR-9", "from": "ST-3", "to": "ST-2", "actor": "user", "action": "Opens the list of past uploads",
            "screen": {"ref": "SCR-9"}, "data": {"ref": "DATA-1"}, "permission": {"not_applicable": "test"},
            "time": {"ref": "TIME-1"}, "recovery": {"not_applicable": "test"}})
        result = run(contract, self.name)
        self.assertEqual(result["violations"], [])
        self.assertNotIn("TASK_CANNOT_COMPLETE", [h["code"] for h in result["held"]])


class TransitionRules(unittest.TestCase):
    name = "tool-lending-ko"

    def test_each_missing_part_is_reported(self):
        for part in check_contract.TRANSITION_PARTS:
            with self.subTest(part=part):
                contract = good(self.name)
                del transition(contract, "TR-2")[part]
                self.assertIn(("TRANSITION_REF_MISSING", "TR-2", part), codes(contract, self.name))

    def test_reference_of_the_wrong_kind_is_dangling(self):
        contract = good(self.name)
        transition(contract, "TR-2")["screen"] = {"ref": "DATA-1"}
        self.assertIn(("DANGLING_REF", "TR-2", "screen"), codes(contract, self.name))

    def test_wait_into_a_waiting_state_needs_a_timing(self):
        contract = good(self.name)
        transition(contract, "TR-2")["time"] = {"not_applicable": "no idea"}
        self.assertIn(("WAIT_WITHOUT_NOTICE", "TR-2", None), codes(contract, self.name))

    def test_permission_blocks_only_the_user_type_without_it(self):
        contract = good(self.name)
        perm = find(contract["walk"]["components"]["permissions"], "PERM-1")
        perm["granted_to"] = ["UT-1"]
        found = codes(contract, self.name)
        self.assertIn(("TASK_CANNOT_COMPLETE", "TASK-1", "UC-2"), found)
        self.assertNotIn(("TASK_CANNOT_COMPLETE", "TASK-1", "UC-1"), found)

    def test_accepted_end_needs_no_recovery(self):
        contract = good(self.name)
        st = find(find(contract["walk"]["tasks"], "TASK-1")["states"], "ST-6")
        self.assertIn("reason", st["end"])
        del st["end"]
        self.assertIn(("FAILURE_WITHOUT_RECOVERY", "ST-6", None), codes(contract, self.name))

    def test_via_states_are_required(self):
        contract = good("async-processing")
        task = find(contract["walk"]["tasks"], "TASK-1")
        task["via"] = []
        result = run(contract, "async-processing")
        self.assertNotIn("TASK_CANNOT_COMPLETE", [h["code"] for h in result["held"]])

    def test_minor_mismatch_does_not_hold_a_task(self):
        contract = good("async-processing")
        find(contract["walk"]["mismatches"], "MIS-1")["severity"] = "minor"
        self.assertIn(("TASK_CANNOT_COMPLETE", "TASK-1", "UC-1"), codes(contract, "async-processing"))


class PredictionRules(unittest.TestCase):
    name = "explainer-page"

    def test_hypothesis_level_needs_named_hypotheses(self):
        contract = good(self.name)
        del find(contract["walk"]["predictions"], "XP-1")["hypotheses"]
        self.assertIn(("EVIDENCE_LEVEL_MISMATCH", "XP-1", None), codes(contract, self.name))

    def test_derived_level_rejects_hypothesis_components(self):
        contract = good(self.name)
        xp = find(contract["walk"]["predictions"], "XP-3")
        xp["evidence_level"] = "derived"
        del xp["hypotheses"]
        self.assertIn(("EVIDENCE_LEVEL_MISMATCH", "XP-3", None), codes(contract, self.name))

    def test_missing_detail_is_reported(self):
        contract = good(self.name)
        xp = find(contract["walk"]["predictions"], "XP-2")
        xp["detail"]["hidden_behavior"] = " "
        del xp["detail"]["verify"]
        self.assertIn(("EXPERIENCE_INCOMPLETE", "XP-2", "hidden_behavior,verify"), codes(contract, self.name))

    def test_broken_path(self):
        contract = good("multi-step-application")
        find(contract["walk"]["predictions"], "XP-1")["path"] = ["TR-1", "TR-4"]
        self.assertIn(("PATH_BROKEN", "XP-1", None), codes(contract, "multi-step-application"))

    def test_mismatch_verdict_needs_a_record(self):
        contract = good(self.name)
        del find(contract["walk"]["predictions"], "XP-4")["intent"]["mismatch"]
        self.assertIn(("MISMATCH_UNRECORDED", "XP-4", None), codes(contract, self.name))

    def test_met_at_an_accepted_end_is_not_a_contradiction(self):
        contract = good(self.name)
        xp = find(contract["walk"]["predictions"], "XP-5")
        self.assertEqual(xp["intent"]["verdict"], "met")
        self.assertEqual(run(contract, self.name)["violations"], [])

    def test_observations_are_separate_from_predictions(self):
        contract = good(self.name)
        find(contract["walk"]["predictions"], "XP-2")["evidence_level"] = "observed"
        self.assertEqual(codes(contract, self.name)[0][0], "SCHEMA_ERROR")
        contract = good(self.name)
        # An observation now names what it checked, its evidence and the contract it observed
        contract["walk"]["observations"].append(
            {"id": "OBS-1", "check": {"kind": "prediction", "prediction": "XP-99"}, "prediction": "XP-99",
             "source": "implementation", "note": "placeholder", "evidence": ["shot.png"],
             "contract": {"version": 1, "hash": "sha256:" + "0" * 64}})
        self.assertIn(("DANGLING_REF", "OBS-1", "prediction"), codes(contract, self.name))


class MismatchRules(unittest.TestCase):
    name = "multi-step-application"

    def test_options_mismatch_cannot_be_planning(self):
        contract = good(self.name)
        find(contract["walk"]["mismatches"], "MIS-4")["handling"] = {"planning": {"open_item": "OPEN-1"}}
        self.assertIn(("MISMATCH_HANDLING_INVALID", "MIS-4", None), codes(contract, self.name))

    def test_planning_needs_a_blank_open_item(self):
        contract = good(self.name)
        find(contract["walk"]["mismatches"], "MIS-1")["handling"] = {"planning": {"open_item": "OPEN-4"}}
        self.assertIn(("MISMATCH_HANDLING_INVALID", "MIS-1", None), codes(contract, self.name))

    def test_small_test_needs_two_options(self):
        contract = good(self.name)
        find(contract["walk"]["mismatches"], "MIS-2")["handling"]["small_test"]["options"] = ["Retry"]
        self.assertIn(("MISMATCH_HANDLING_INVALID", "MIS-2", None), codes(contract, self.name))

    def test_resolved_mismatch_needs_a_decision(self):
        contract = good(self.name)
        find(contract["walk"]["mismatches"], "MIS-2")["status"] = "resolved"
        self.assertIn(("MISMATCH_HANDLING_INVALID", "MIS-2", "resolved_by"), codes(contract, self.name))

    def test_minor_open_mismatch_may_wait(self):
        contract = good(self.name)
        del find(contract["walk"]["mismatches"], "MIS-2")["handling"]
        self.assertEqual(codes(contract, self.name), [])

    def test_held_tasks_in_summary(self):
        summary = run(good(self.name), self.name)["summary"]["walk"]
        self.assertEqual(summary["held_tasks"], ["TASK-1"])
        self.assertEqual(summary["observations"], 0)


class WalkFormat(unittest.TestCase):
    def test_contract_without_walk_still_checks(self):
        contract = good("async-processing")
        del contract["walk"]
        del contract["picture"]  # the picture cites predictions of the walk
        result = run(contract, "async-processing")
        self.assertEqual(result["exit_code"], 0)
        self.assertIsNone(result["summary"]["walk"])

    def test_path_and_via_order_change_the_hash(self):
        a = good("async-processing")
        b = copy.deepcopy(a)
        xp = find(b["walk"]["predictions"], "XP-2")
        xp["path"] = list(reversed(xp["path"]))
        self.assertNotEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(b))

    def test_order_of_walk_lists_is_ignored(self):
        a = good("tool-lending-ko")
        b = copy.deepcopy(a)
        b["walk"]["tasks"].reverse()
        find(b["walk"]["components"]["permissions"], "PERM-1")["granted_to"].reverse()
        self.assertEqual(canonicalize.contract_hash(a), canonicalize.contract_hash(b))


if __name__ == "__main__":
    unittest.main()
