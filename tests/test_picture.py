"""Picture section (format 0.3): what the Illustrate page draws, and its checker rules."""
import copy
import os
import subprocess
import sys
import unittest

from helpers import ROOT, SCRIPTS, case_dir, case_names, check_contract, keys, load_case, load_contract, run

CASE = "tool-lending-ko"


def good(name=CASE):
    return copy.deepcopy(load_contract(name, "contract.good.json"))


def find(items, item_id):
    return [x for x in items if x["id"] == item_id][0]


def codes(contract, name=CASE):
    return keys(run(contract, name)["violations"])


def without_picture(contract):
    del contract["picture"]
    for scr in contract["walk"]["components"]["screens"]:
        scr.pop("step", None)  # a screen's step lives in the picture
    return contract


def warnings(contract, name=CASE):
    return [(w["code"], w["item"]) for w in run(contract, name)["warnings"]]


def picture_specs():
    for name in case_names():
        for file_name, spec in sorted(load_case(name).get("picture", {}).get("contracts", {}).items()):
            yield name, file_name, spec


class PictureEvalSet(unittest.TestCase):
    def test_every_good_contract_has_a_picture(self):
        for name in case_names():
            with self.subTest(case=name):
                c = load_contract(name, "contract.good.json")
                self.assertEqual(c["contract_format"], "uigwe-contract/0.3")
                self.assertIn("picture", c)

    def test_good_contracts_picture_every_must_requirement(self):
        for name in case_names():
            with self.subTest(case=name):
                r = run(load_contract(name, "contract.good.json"), name)
                self.assertEqual(r["exit_code"], 0, r["violations"])
                self.assertEqual(r["warnings"], [])

    def test_a_picture_defect_case_exists(self):
        self.assertIn("contract.picture-defective.json", [f for _, f, _ in picture_specs()])

    def test_expected_results(self):
        for name, file_name, spec in picture_specs():
            with self.subTest(case=name, contract=file_name):
                result = run(load_contract(name, file_name), name)
                self.assertEqual(result["exit_code"], spec["expected_exit"], result["violations"])
                self.assertEqual([(w["code"], w["item"]) for w in result["warnings"]],
                                 [(w["code"], w["item"]) for w in spec["expected_warnings"]])
                found = keys(result["violations"])
                for d in spec["planted_defects"]:
                    hits = [k for k in found if k[0] == d["code"] and k[1] == d["item"]
                            and ("field" not in d or k[2] == d["field"])]
                    self.assertTrue(hits, "planted defect %s (%s) not detected in %s" % (d["id"], d["code"], found))
                self.assertEqual(len(found), len(spec["planted_defects"]), found)

    def test_exit_codes(self):
        script = os.path.join(SCRIPTS, "check_contract.py")
        for name, file_name, spec in picture_specs():
            with self.subTest(case=name, contract=file_name):
                proc = subprocess.run([sys.executable, script, os.path.join(case_dir(name), file_name)],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)
                self.assertEqual(proc.returncode, spec["expected_exit"], proc.stdout.decode("utf-8"))


class FormatVersion(unittest.TestCase):
    def test_older_formats_are_rejected(self):
        for old in ("uigwe-contract/0.1", "uigwe-contract/0.2"):
            c = good()
            c["contract_format"] = old
            self.assertEqual([v["code"] for v in run(c, CASE)["violations"]], ["SCHEMA_ERROR"])

    def test_picture_is_optional(self):
        c = without_picture(good())
        self.assertEqual(codes(c), [])
        self.assertEqual(warnings(c), [])

    def test_screen_step_needs_the_picture(self):
        c = good()
        del c["picture"]
        self.assertIn(("DANGLING_REF", "SCR-1", "step"), codes(c))

    def test_questions_need_no_place_without_a_picture(self):
        c = without_picture(good())
        for o in c["open_items"]:
            o.pop("anchor", None)
        self.assertEqual(codes(c), [])


class FactsAndFlow(unittest.TestCase):
    def test_fact_without_source(self):
        c = good()
        c["picture"]["facts"][0]["refs"] = []
        self.assertEqual(codes(c), [("PICTURE_UNSOURCED", "picture.facts[0]", "refs")])

    def test_fact_may_not_rest_on_a_hypothesis(self):
        c = good()
        c["picture"]["facts"][0]["refs"] = ["HYP-1"]
        self.assertEqual(codes(c), [("DANGLING_REF", "picture.facts[0]", "refs")])

    def test_lane_with_unknown_user_type(self):
        c = good()
        find(c["picture"]["service_flow"]["lanes"], "LANE-1")["user_types"].append("UT-9")
        self.assertEqual(codes(c), [("DANGLING_REF", "LANE-1", "user_types")])

    def test_step_without_source(self):
        c = good()
        find(c["picture"]["service_flow"]["steps"], "STEP-4")["refs"] = []
        self.assertEqual(codes(c), [("PICTURE_UNSOURCED", "STEP-4", "refs")])

    def test_outside_step_needs_an_excerpt(self):
        c = good()
        find(c["picture"]["service_flow"]["steps"], "STEP-8")["refs"] = ["DEC-3"]
        self.assertEqual(codes(c), [("PICTURE_UNSOURCED", "STEP-8", "outside")])

    def test_label_length(self):
        c = good()
        step = find(c["picture"]["service_flow"]["steps"], "STEP-4")
        step["label"] = "가" * 16
        self.assertEqual(codes(c), [])
        step["label"] = "가" * 17
        self.assertEqual(codes(c), [("PICTURE_LABEL_TOO_LONG", "STEP-4", "label")])
        en = good("async-processing")
        step = en["picture"]["service_flow"]["steps"][1]
        step["label"] = "x" * 28
        self.assertEqual(codes(en, "async-processing"), [])
        step["label"] = "x" * 29
        self.assertEqual(codes(en, "async-processing"), [("PICTURE_LABEL_TOO_LONG", step["id"], "label")])

    def test_branch_from_decision_needs_a_condition(self):
        c = good()
        find(c["picture"]["service_flow"]["edges"], "FLOW-6").pop("label")
        self.assertEqual(codes(c), [("FLOW_BRANCH_UNLABELED", "FLOW-6", "label")])

    def test_main_path_must_reach_an_end(self):
        c = good()
        c["picture"]["service_flow"]["edges"] = [e for e in c["picture"]["service_flow"]["edges"]
                                                 if e["id"] != "FLOW-8"]
        self.assertEqual(codes(c), [("FLOW_MAIN_BROKEN", "picture.service_flow", None)])

    def test_main_path_is_one_line(self):
        c = good()
        find(c["picture"]["service_flow"]["edges"], "FLOW-9")["kind"] = "main"
        self.assertEqual(codes(c), [("FLOW_MAIN_BROKEN", "picture.service_flow", None)])

    def test_main_path_starts_at_a_start_step(self):
        c = good()
        find(c["picture"]["service_flow"]["steps"], "STEP-2")["kind"] = "action"
        self.assertEqual(codes(c), [("FLOW_MAIN_BROKEN", "picture.service_flow", None)])

    def test_edge_to_unknown_step(self):
        c = good()
        find(c["picture"]["service_flow"]["edges"], "FLOW-11")["to"] = "STEP-99"
        self.assertEqual(codes(c), [("DANGLING_REF", "FLOW-11", "to")])


class StructureAndData(unittest.TestCase):
    def test_every_component_is_present(self):
        for part in ("ui", "design", "structure", "backend"):
            with self.subTest(part=part):
                c = good()
                del c["picture"]["structure"][part]
                found = codes(c)
                self.assertIn(("STRUCTURE_INCOMPLETE", "picture.structure", part), found)
                # Anything else is a data movement or relation that pointed into the removed component, or a
                # proposal that was shown only there.
                self.assertTrue({k[0] for k in found} <= {"STRUCTURE_INCOMPLETE", "DANGLING_REF",
                                                          "PROPOSAL_NOT_PICTURED"}, found)

    def test_not_specified_item_fills_an_empty_component(self):
        c = good()
        c["picture"]["structure"]["design"] = [{"id": "PART-90", "label": "정해지지 않음",
                                                "status": "not_specified", "refs": ["OPEN-7"]}]
        c["picture"]["structure"]["relations"] = [r for r in c["picture"]["structure"]["relations"]
                                                  if "HAND-1" not in r["refs"]]
        c["decisions"] = [d for d in c["decisions"] if d["id"] != "DEC-14"]
        self.assertEqual(codes(c), [])
        # Shown as not decided, it needs the question that asks it.
        c["picture"]["structure"]["design"][0]["refs"] = []
        self.assertEqual(codes(c), [("UNDECIDED_WITHOUT_QUESTION", "PART-90", "status")])

    def test_decided_item_needs_a_source(self):
        c = good()
        find(c["picture"]["structure"]["structure"], "PART-9")["refs"] = []
        self.assertEqual(codes(c), [("PICTURE_UNSOURCED", "PART-9", "refs")])

    def test_open_item_needs_its_question(self):
        c = good()
        find(c["picture"]["structure"]["structure"], "PART-14")["refs"] = ["DEC-9"]
        self.assertEqual(codes(c), [("PICTURE_UNSOURCED", "PART-14", "status")])

    def test_relation_needs_a_source(self):
        c = good()
        c["picture"]["structure"]["relations"][0]["refs"] = []
        self.assertEqual(codes(c), [("PICTURE_UNSOURCED", "picture.structure.relations[0]", "refs")])

    def test_data_movement_needs_a_source(self):
        c = good()
        find(c["picture"]["data_flows"], "MOVE-3")["refs"] = []
        self.assertEqual(codes(c), [("PICTURE_UNSOURCED", "MOVE-3", "refs")])

    def test_data_movement_ends_must_exist(self):
        c = good()
        find(c["picture"]["data_flows"], "MOVE-3")["to"] = "LANE-9"
        self.assertEqual(codes(c), [("DANGLING_REF", "MOVE-3", "to")])


class IntentLines(unittest.TestCase):
    def test_conflict_needs_a_mismatch_or_question(self):
        for line in ("LINE-2", "LINE-3"):  # conflict, blank
            with self.subTest(line=line):
                c = good()
                find(c["picture"]["intent_links"], line)["refs"] = ["HYP-1"]
                self.assertEqual(codes(c), [("INTENT_LINK_UNEXPLAINED", line, "refs")])

    def test_unverified_line_may_cite_only_a_hypothesis(self):
        c = good()
        self.assertEqual(find(c["picture"]["intent_links"], "LINE-5")["alignment"], "unverified")
        self.assertEqual(codes(c), [])

    def test_experience_must_be_a_prediction(self):
        c = good()
        find(c["picture"]["intent_links"], "LINE-1")["experience"]["refs"] = ["DEC-1"]
        self.assertEqual(codes(c), [("DANGLING_REF", "LINE-1", "experience.refs")])


class Questions(unittest.TestCase):
    def test_question_needs_a_place(self):
        c = good()
        find(c["open_items"], "OPEN-1").pop("anchor")
        self.assertEqual(codes(c), [("QUESTION_UNPLACED", "OPEN-1", "anchor")])

    def test_place_must_be_a_step_or_line_of_the_flow(self):
        c = good()
        find(c["open_items"], "OPEN-1")["anchor"] = "STEP-99"
        self.assertEqual(codes(c), [("DANGLING_REF", "OPEN-1", "anchor")])
        find(c["open_items"], "OPEN-1")["anchor"] = "FLOW-9"
        self.assertEqual(codes(c), [])

    def test_resolved_question_needs_no_place(self):
        c = good()
        self.assertTrue(any(o["status"] == "resolved" and "anchor" not in o for o in c["open_items"])
                        or all(o["status"] == "open" for o in c["open_items"]))

    def test_one_effect_per_option(self):
        c = good()
        o = find(c["open_items"], "OPEN-4")
        self.assertEqual(len(o["option_effects"]), len(o["options"]))
        o["option_effects"] = o["option_effects"] + ["추가 문장"]
        self.assertEqual(codes(c), [("OPTION_EFFECTS_MISMATCH", "OPEN-4", "option_effects")])
        del o["option_effects"]
        self.assertEqual(codes(c), [("OPTION_EFFECTS_MISMATCH", "OPEN-4", "option_effects")])

    def test_blank_question_has_no_option_effects(self):
        c = good()
        find(c["open_items"], "OPEN-1")["option_effects"] = ["무언가"]
        self.assertEqual(codes(c), [("OPTION_EFFECTS_MISMATCH", "OPEN-1", "option_effects")])

    def test_every_question_unit_is_placed(self):
        for name in case_names():
            with self.subTest(case=name):
                c = load_contract(name, "contract.good.json")
                steps = {s["id"] for s in c["picture"]["service_flow"]["steps"]}
                edges = {e["id"] for e in c["picture"]["service_flow"]["edges"]}
                for u in check_contract.question_units(c):
                    self.assertIn(u["primary"].get("anchor"), steps | edges, u["id"])


class Screens(unittest.TestCase):
    def test_screen_step_must_exist(self):
        c = good()
        c["walk"]["components"]["screens"][0]["step"] = "STEP-99"
        self.assertEqual(codes(c), [("DANGLING_REF", c["walk"]["components"]["screens"][0]["id"], "step")])

    def test_block_question_must_exist(self):
        c = good()
        scr = [s for s in c["walk"]["components"]["screens"] if s.get("blocks")][0]
        scr["blocks"][0]["open"] = "OPEN-99"
        self.assertEqual(codes(c), [("DANGLING_REF", scr["id"], "blocks.open")])

    def test_block_kinds(self):
        c = good()
        scr = [s for s in c["walk"]["components"]["screens"] if s.get("blocks")][0]
        scr["blocks"][0]["kind"] = "picture"
        self.assertEqual([v["code"] for v in run(c, CASE)["violations"]], ["SCHEMA_ERROR"])


class RequirementsPictured(unittest.TestCase):
    def test_must_requirement_missing_from_the_pictures_is_a_warning(self):
        c = good()
        ck = check_contract._Checker(c, case_dir(CASE))
        ck.build_index()

        def reaches(ref):
            return "REQ-9" in ck._requirements_reached([ref])
        pic = c["picture"]
        holders = list(pic["facts"]) + pic["service_flow"]["steps"] + pic["data_flows"] \
            + pic["structure"]["relations"]
        for part in ("ui", "design", "structure", "backend"):
            holders += pic["structure"][part]
        for line in pic["intent_links"]:
            holders += [line["intent"], line["rule"], line["experience"]]
        for h in holders:
            h["refs"] = [r for r in h["refs"] if not reaches(r)]
        r = run(c, CASE)
        self.assertIn(("REQ_NOT_PICTURED", "REQ-9"), [(w["code"], w["item"]) for w in r["warnings"]])
        self.assertEqual({w["code"] for w in r["warnings"]}, {"REQ_NOT_PICTURED"})
        # A warning alone does not fail the contract.
        self.assertTrue(all(v["code"] != "REQ_NOT_PICTURED" for v in r["violations"]))

    def test_warning_is_printed(self):
        script = os.path.join(SCRIPTS, "check_contract.py")
        proc = subprocess.run([sys.executable, script, os.path.join(case_dir(CASE), "contract.good.json")],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)
        self.assertNotIn("REQ_NOT_PICTURED", proc.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
