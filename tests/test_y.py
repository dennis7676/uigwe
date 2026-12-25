"""A deletion (`kind: delete`) does not make the deleting step
an input of the steps that read the store; a role's movement drawn one hop at a time through a processing item still
writes or reads the store it reaches; the probe draft asks the implementer to name the step a line leads to. All on
the fictional pet vaccination example."""
import unittest

from helpers import check_contract, load_contract

import build_handoff
import start_scope
from test_i import PHOTO, REVISION, TOOL
from test_v2 import EXAMPLE_DIR, example, owner_first, with_clinic_question

STORE = "PART-6"  # the vaccination record


def judged(c):
    return {s["id"]: s for s in start_scope.judge(c)["steps"]}


def inputs(c, sid):
    return dict(judged(c)[sid]["inputs"])


def passes(test, c):
    result = check_contract.check(c, EXAMPLE_DIR)
    test.assertEqual(result["exit_code"], 0, result["violations"])
    return result


def with_deletion(c, kind=True):
    """The service's next-date step (STEP-2, on the clinic's path) also deletes old records from the vaccination
    record. The movement cites no transition and shares DEC-2 with the step."""
    mv = {"id": "MOVE-6", "from": "PART-8", "to": STORE, "label": "오래된 접종 기록 삭제", "refs": ["DEC-2"]}
    if kind:
        mv["kind"] = "delete"
    c["picture"]["data_flows"].append(mv)
    return c


def with_write_hop(c, onward_refs, data="DATA-1"):
    """The clinic's record goes through a check item (PART-9) before it is saved: LANE-1 -> PART-9 -> PART-6, one
    movement per hop (docs/procedure.md 3a.5)."""
    c["picture"]["structure"]["backend"].append({"id": "PART-9", "label": "접종 기록 확인", "status": "decided",
                                                 "refs": ["DEC-1"]})
    first = next(m for m in c["picture"]["data_flows"] if m["id"] == "MOVE-1")
    first["to"] = "PART-9"
    onward = {"id": "MOVE-6", "from": "PART-9", "to": STORE, "label": "확인한 접종 기록", "refs": onward_refs}
    if data:
        onward["data"] = data
    c["picture"]["data_flows"].append(onward)
    return c


def with_read_hop(c):
    """The owner's next date comes from the record through a lookup item (PART-9): PART-6 -> PART-9 -> LANE-3."""
    c["picture"]["structure"]["backend"].append({"id": "PART-9", "label": "다음 접종일 조회", "status": "decided",
                                                 "refs": ["DEC-4"]})
    last = next(m for m in c["picture"]["data_flows"] if m["id"] == "MOVE-5")
    last["from"] = "PART-9"
    c["picture"]["data_flows"].append({"id": "MOVE-6", "from": STORE, "to": "PART-9", "label": "접종 기록",
                                       "refs": ["TR-4", "DEC-4"], "data": "DATA-1"})
    return c


class DeletionIsNotAnInput(unittest.TestCase):
    """A step on the service's lane that deletes from a store became an input of every step that reads
    it, because a movement to a store counted as a write."""

    def test_unmarked_deletion_keeps_the_old_reading(self):
        c = with_deletion(with_clinic_question(example()), kind=False)
        passes(self, c)
        ix = start_scope.Index(c)
        self.assertEqual(sorted(start_scope.writers_of(ix, STORE)), ["STEP-1", "STEP-2"])
        self.assertIn("STEP-2", inputs(c, "STEP-5"))

    def test_marked_deletion_is_not_a_writer(self):
        c = with_deletion(with_clinic_question(example()))
        passes(self, c)
        for d in (c, owner_first(c)):
            ix = start_scope.Index(d)
            self.assertEqual(start_scope.writers_of(ix, STORE), ["STEP-1"])
            self.assertNotIn("STEP-2", inputs(d, "STEP-5"))
            self.assertNotIn("STEP-2", inputs(d, "STEP-4"))
            self.assertEqual(inputs(d, "STEP-5")["STEP-1"], ["store"])

    def test_deleting_step_waits_for_the_writers_and_keeps_the_store(self):
        c = with_deletion(with_clinic_question(example()))
        ix = start_scope.Index(c)
        step = ix.get("STEP-2")
        self.assertIn((STORE, "write"), start_scope.stores_used(ix, step, start_scope.step_transitions(ix, step)))
        self.assertIn("STEP-2", start_scope.owners_of(ix, STORE))
        self.assertIn("store", inputs(c, "STEP-2")["STEP-1"])
        self.assertIn(STORE, [b.get("store") for b in judged(c)["STEP-2"]["blanks"] if b["kind"] == "retention"])

    def test_a_store_only_deleted_from_has_no_input(self):
        c = example()
        c["picture"]["structure"]["backend"].append({"id": "PART-9", "label": "보낸 알림 목록", "status": "decided",
                                                     "kind": "store", "refs": ["DEC-3"],
                                                     "retention": {"text": "30일", "refs": ["DEC-3"]}})
        c["picture"]["data_flows"].append({"id": "MOVE-6", "from": "PART-7", "to": "PART-9", "label": "지난 알림 삭제",
                                           "refs": ["DEC-3"], "kind": "delete"})
        codes = {w["code"] for w in check_contract.check(c, EXAMPLE_DIR)["warnings"]}
        self.assertIn("STORE_WITHOUT_INPUT", codes)
        del c["picture"]["data_flows"][-1]["kind"]
        codes = {w["code"] for w in check_contract.check(c, EXAMPLE_DIR)["warnings"]}
        self.assertNotIn("STORE_WITHOUT_INPUT", codes)


class HopsThroughAProcessingItem(unittest.TestCase):
    """A role's write drawn one hop at a time (lane -> processing item -> store) was not a
    write of the role's step, so a step that reads the store did not wait for it."""

    def test_onward_hop_with_the_step_transition_writes_the_store(self):
        c = with_write_hop(with_clinic_question(example()), ["TR-1", "DEC-1"], data=None)
        passes(self, c)
        for d in (c, owner_first(c)):
            self.assertEqual(start_scope.writers_of(start_scope.Index(d), STORE), ["STEP-1"])
            self.assertEqual(judged(d)["STEP-4"]["verdict"], "after")
            self.assertEqual(inputs(d, "STEP-4"), {"STEP-1": ["store"]})

    def test_onward_hop_with_the_same_data_writes_the_store(self):
        c = with_write_hop(with_clinic_question(example()), [c_ex(example())])
        passes(self, c)
        self.assertEqual(start_scope.writers_of(start_scope.Index(c), STORE), ["STEP-1"])
        self.assertEqual(inputs(c, "STEP-4"), {"STEP-1": ["store"]})

    def test_onward_hop_with_a_shared_decision_writes_the_store(self):
        c = with_write_hop(with_clinic_question(example()), ["DEC-11"], data=None)
        passes(self, c)
        self.assertEqual(start_scope.writers_of(start_scope.Index(c), STORE), ["STEP-1"])

    def test_onward_hop_of_another_step_is_not_this_step(self):
        c = with_write_hop(with_clinic_question(example()), ["TR-4"], data=None)
        self.assertNotIn("STEP-1", start_scope.writers_of(start_scope.Index(c), STORE))
        self.assertNotIn("STEP-1", inputs(c, "STEP-4"))

    def test_read_through_a_processing_item_reads_the_store(self):
        c = with_read_hop(with_clinic_question(example()))
        passes(self, c)
        ix = start_scope.Index(c)
        step = ix.get("STEP-5")
        trs = start_scope.step_transitions(ix, step)
        self.assertIn(STORE, [i for i, mv in start_scope.reads_of(ix, step, trs, ix.stores)])
        self.assertIn((STORE, "read"), start_scope.stores_used(ix, step, trs))
        self.assertIn("store", inputs(c, "STEP-5")["STEP-1"])

    def test_existing_example_is_read_as_before(self):
        c = with_clinic_question(example())
        ix = start_scope.Index(c)
        self.assertEqual(start_scope.writers_of(ix, STORE), ["STEP-1"])
        self.assertEqual(inputs(c, "STEP-4"), {"STEP-1": ["store"]})


def c_ex(c):
    """An excerpt id of the example that no step cites as a decision (a hop ref that attaches to no step by itself)."""
    return c["excerpts"][0]["id"]


class LineToAStepLeftOut(unittest.TestCase):
    """The probe draft asks the implementer to name the step a line from the scope leads to."""

    def test_draft_with_a_scope_names_the_rule(self):
        c = load_contract(PHOTO, REVISION)
        draft = build_handoff.to_markdown(build_handoff.build(c, "en", draft=True))
        handoff = build_handoff.to_markdown(build_handoff.build(c, "en"))
        self.assertIn(build_handoff.T["en"]["excluded_draft"], draft)
        self.assertNotIn(build_handoff.T["en"]["excluded_draft"], handoff)

    def test_draft_with_an_empty_scope_leaves_it_out(self):
        c = load_contract(TOOL, REVISION)
        self.assertEqual(start_scope.scope(c)["ready_steps"], [])
        draft = build_handoff.to_markdown(build_handoff.build(c, None, draft=True))
        for lang in ("ko", "en"):
            self.assertNotIn(build_handoff.T[lang]["excluded_draft"], draft)


if __name__ == "__main__":
    unittest.main()
