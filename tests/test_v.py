"""What a first-time run could not settle. Severity of new stored fields and states, the
implementer probe on an empty scope and findings set aside, anchors written before the flow exists, roles that start
on their own, `depends_on` moving a hold, and the small finished example outside the eval cases."""
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, SCRIPTS, check_contract, doc_path, load_contract

import start_scope

EXAMPLE_DIR = os.path.join(ROOT, "examples", "pet-vaccination-ko")
EXAMPLE = os.path.join(EXAMPLE_DIR, "contract.json")
CLINIC = ("STEP-1", "STEP-2", "STEP-3")


def example():
    with open(EXAMPLE, encoding="utf-8") as f:
        return json.load(f)


def check(c):
    return check_contract.check(c, EXAMPLE_DIR)


def codes(c):
    return sorted((v["code"], v["item"], v.get("field")) for v in check(c)["violations"])


def warnings(c):
    return sorted((w["code"], w["item"]) for w in check(c)["warnings"])


def verdicts(c):
    return {s["id"]: s["verdict"] for s in start_scope.judge(c)["steps"] if not s["outside"]}


def read(*parts):
    with open(doc_path(os.path.join(*parts)), encoding="utf-8") as f:
        return f.read()


def find(items, oid):
    return next(o for o in items if o["id"] == oid)


def interview_question(anchor, finding):
    return {"id": "OPEN-3", "question": "다음 접종일 화면에 접종 종류도 보여 줍니까?", "kind": "options",
            "options": ["이름과 날짜만 보여 준다", "접종 종류도 함께 보여 준다"], "severity": "minor", "status": "open",
            "affects": ["REQ-5"], "anchor": anchor, "option_effects": ["보호자는 이름과 날짜만 본다.",
                                                                     "보호자는 어떤 접종인지도 본다."],
            "recommendation": "원문이 날짜 확인만 말하므로 먼저 권한다.",
            "importance": {"failure_impact": "low", "reach": "low", "change_cost": "low"},
            "start_impact": {"level": "other", "reason": "이미 있는 화면에 보이는 값만 바뀐다."},
            "interview_batch": 1, "probe_sources": [{"run": "example-probe-1", "finding": finding}]}


class Example(unittest.TestCase):
    """A finished contract a first-time run can read, outside evals/cases."""

    def test_example_passes_without_warnings(self):
        result = check(example())
        self.assertEqual(result["exit_code"], 0, result["violations"])
        self.assertEqual(result["warnings"], [])

    def test_example_passes_from_another_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            proc = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_contract.py"), EXAMPLE],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=tmp)
        self.assertEqual(proc.returncode, 0, proc.stdout.decode("utf-8"))

    def test_example_page_is_current(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "page.html")
            subprocess.run([sys.executable, os.path.join(SCRIPTS, "render_contract.py"), EXAMPLE, "-o", out],
                           check=True, stdout=subprocess.PIPE, cwd=tmp)
            with open(out, encoding="utf-8") as f:
                self.assertEqual(f.read(), read("examples", "pet-vaccination-ko", "contract.html"))

    def test_hand_off_builds_from_the_probe_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = subprocess.run([sys.executable, os.path.join(SCRIPTS, "build_handoff.py"), EXAMPLE, "-o", tmp],
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(build.returncode, 0, build.stderr.decode("utf-8"))
            ok = subprocess.run([sys.executable, os.path.join(SCRIPTS, "check_handoff.py"),
                                 os.path.join(tmp, "handoff.json"), EXAMPLE], stdout=subprocess.PIPE)
            self.assertEqual(ok.returncode, 0, ok.stdout.decode("utf-8"))

    def test_skill_and_procedure_point_at_the_example(self):
        self.assertIn("examples/pet-vaccination-ko/", read("SKILL.md"))
        self.assertIn("examples/pet-vaccination-ko/contract.json", read("docs", "procedure.md"))


class SeverityOfStoredFields(unittest.TestCase):
    """A new field or state of stored data is core; promising what cannot be delivered is critical."""

    def setUp(self):
        text = read("docs", "procedure.md")
        self.section = text[text.index("### Severity and core questions"):text.index("## Step 2. Walk")]

    def test_core_covers_a_field_or_state_of_stored_data(self):
        self.assertIn("a field or state of stored data", self.section)
        self.assertIn("is a change of the storage structure, not a value change", self.section)

    def test_the_test_before_marking_names_both_checks(self):
        test = self.section[self.section.index("**Test before you mark.**"):]
        test = test[:test.index("\n")]
        self.assertIn("adds a field or a state to stored data, the question is `core`", test)
        self.assertIn("promised something that cannot be delivered", test)

    def test_example_row_for_a_new_state(self):
        rows = [ln for ln in self.section.splitlines() if ln.startswith("| `") and "`critical`, `core`" in ln]
        self.assertTrue(any("out-of-stock state" in ln and "not a new value" in ln for ln in rows), rows)


class ProbeOnAnEmptyScope(unittest.TestCase):
    """Findings outside the tested scope are set aside, not asked."""

    def test_set_aside_counts_as_the_registration(self):
        c = example()
        self.assertEqual(codes(c), [])
        c["implementer_probe"]["set_aside"] = c["implementer_probe"]["set_aside"][:1]
        self.assertEqual(codes(c), [("PROBE_FINDING_UNREGISTERED", "implementer_probe", "findings")])

    def test_held_step_entry_may_not_name_a_tested_step(self):
        c = example()
        c["implementer_probe"]["set_aside"][0]["steps"] = ["STEP-1"]
        self.assertEqual(codes(c), [("PROBE_SET_ASIDE_INVALID", "implementer_probe", "set_aside")])
        del c["implementer_probe"]["set_aside"][0]["steps"]
        self.assertEqual(codes(c), [("PROBE_SET_ASIDE_INVALID", "implementer_probe", "set_aside")])

    def test_detail_question_on_an_untested_step_warns(self):
        c = example()
        c["implementer_probe"]["set_aside"] = c["implementer_probe"]["set_aside"][1:]
        c["open_items"].append(interview_question("STEP-5", 3))
        self.assertEqual(codes(c), [])
        self.assertEqual(warnings(c), [("PROBE_QUESTION_OFF_SCOPE", "OPEN-3")])

    def test_with_an_empty_scope_every_detail_question_warns(self):
        c = example()
        c["implementer_probe"]["ready_steps"] = []
        c["implementer_probe"]["set_aside"] = c["implementer_probe"]["set_aside"][1:]
        c["open_items"].append(interview_question("FLOW-3", 3))
        self.assertEqual(warnings(c), [("PROBE_QUESTION_OFF_SCOPE", "OPEN-3")])
        c["implementer_probe"]["ready_steps"] = ["STEP-4"]
        self.assertEqual(warnings(c), [])

    def test_procedure_says_what_to_probe_when_nothing_can_start(self):
        text = read("docs", "procedure.md")
        self.assertIn("**When the scope is empty.**", text)
        self.assertIn("Sentence for an empty scope", text)
        self.assertIn("`implementer_probe.set_aside`", text)


class AnchorsBeforeTheFlow(unittest.TestCase):
    """Anchors written in the right step pass; a reference to a later section says it is not made yet."""

    def test_questions_without_picture_need_no_anchor(self):
        c = example()
        del c["picture"]
        del c["implementer_probe"]
        for scr in c["walk"]["components"]["screens"]:
            scr.pop("step")
        for o in c["open_items"]:
            o.pop("anchor")
        self.assertNotIn("DANGLING_REF", [v[0] for v in codes(c)])
        self.assertNotIn("QUESTION_UNPLACED", [v[0] for v in codes(c)])

    def test_not_made_yet_and_does_not_exist_are_told_apart(self):
        c = example()
        del c["picture"]
        early = [v for v in check(c)["violations"] if v["code"] == "DANGLING_REF" and v.get("field") == "step"]
        self.assertTrue(early)
        self.assertIn("is not made yet", early[0]["message"])
        c = example()
        c["walk"]["components"]["screens"][0]["step"] = "STEP-99"
        typo = [v for v in check(c)["violations"] if v["code"] == "DANGLING_REF"]
        self.assertEqual(len(typo), 1)
        self.assertIn("does not exist", typo[0]["message"])
        self.assertNotIn("not made yet", typo[0]["message"])

    def test_wrong_kind_is_named(self):
        c = example()
        find(c["picture"]["intent_links"], "LINE-1")["refs"] = ["DEC-11"]
        msg = [v["message"] for v in check(c)["violations"] if v["code"] == "DANGLING_REF"]
        self.assertEqual(msg, ["reference DEC-11 is a DEC; this field takes HYP, MIS, OPEN"])

    def test_procedure_moves_the_anchor_to_step_3(self):
        text = read("docs", "procedure.md")
        step18 = text[text.index("8. **Register the blanks an implementer would meet.**"):text.index("9. **Separate")]
        self.assertIn("Leave `anchor` out for now", step18)


class RolesThatStartOnTheirOwn(unittest.TestCase):
    """One normal path per role; the clinic's path does not wait on the owner's question."""

    def test_clinic_steps_are_not_held_by_the_owner_question(self):
        v = verdicts(example())
        self.assertEqual(v["STEP-5"], "answer")
        for sid in CLINIC:
            self.assertIn(v[sid], ("ready", "proposed"), sid)

    def test_joining_the_paths_makes_the_clinic_wait(self):
        """The old way: the owner's end joined to the clinic's start to keep one main chain."""
        c = example()
        flow = c["picture"]["service_flow"]
        flow["steps"] = [s for s in flow["steps"] if s["id"] not in CLINIC] + \
                        [s for s in flow["steps"] if s["id"] in CLINIC]
        flow["edges"].append({"id": "FLOW-6", "from": "STEP-7", "to": "STEP-1", "kind": "main"})
        v = verdicts(c)
        for sid in CLINIC:
            self.assertEqual(v[sid], "after", sid)

    def test_two_paths_in_one_lane_or_joined_are_broken(self):
        c = example()
        find(c["picture"]["service_flow"]["steps"], "STEP-4")["lane"] = "LANE-1"
        self.assertIn(("FLOW_MAIN_BROKEN", "picture.service_flow", None), codes(c))
        c = example()
        find(c["picture"]["service_flow"]["edges"], "FLOW-3")["to"] = "STEP-2"
        self.assertIn(("FLOW_MAIN_BROKEN", "picture.service_flow", None), codes(c))

    def test_one_chain_contracts_keep_their_verdicts(self):
        for name, file_name in (("tool-lending-ko", "contract.start-scope.json"),
                                ("async-processing", "contract.start-scope.json")):
            c = load_contract(name, file_name)
            ix = start_scope.Index(c)
            mains = [e for e in c["picture"]["service_flow"]["edges"] if e["kind"] == "main"]
            self.assertEqual(len(ix.chain), len(mains) + 1, name)


class DependsOnMovesTheHold(unittest.TestCase):
    """A non-core question that depends on an open core question holds its steps."""

    def setUp(self):
        self.c = example()
        q = interview_question("STEP-1", 2)
        for k in ("interview_batch", "probe_sources"):
            q.pop(k)
        q["default_proposal"] = "DEC-11"
        self.c["open_items"].append(q)

    def test_without_depends_on_the_step_starts_with_proposals(self):
        self.assertEqual(verdicts(self.c)["STEP-1"], "proposed")

    def test_with_depends_on_the_step_waits_for_the_core_answer(self):
        c = copy.deepcopy(self.c)
        find(c["open_items"], "OPEN-3")["depends_on"] = ["OPEN-1"]
        self.assertEqual(verdicts(c)["STEP-1"], "answer")
        find(c["open_items"], "OPEN-1")["status"] = "resolved"
        find(c["open_items"], "OPEN-1")["resolved_by"] = "DEC-4"
        self.assertEqual(verdicts(c)["STEP-1"], "proposed")

    def test_procedure_explains_when_to_add_depends_on(self):
        text = read("docs", "procedure.md")
        self.assertIn("**`depends_on` also moves a hold.**", text)
        self.assertIn("Add `depends_on` only when the question cannot be asked", text)


class Ambiguities(unittest.TestCase):
    """The planning version and proposals in `empty`."""

    def test_planning_version_is_the_hash(self):
        text = read("docs", "procedure.md")
        self.assertIn("**Planning version.**", text)
        self.assertIn("not `version.number`", read("SKILL.md"))

    def test_a_proposal_in_empty_makes_the_step_build_with_proposals(self):
        c = example()
        step = find(c["picture"]["service_flow"]["steps"], "STEP-3")
        self.assertEqual(step["empty"]["storage"], ["DEC-11"])
        self.assertEqual(find(c["decisions"], "DEC-11")["status"], "proposed")
        self.assertEqual(verdicts(c)["STEP-3"], "proposed")


if __name__ == "__main__":
    unittest.main()