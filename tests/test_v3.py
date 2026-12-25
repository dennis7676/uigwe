"""When steps of more than one path write the same store, a
step that reads it keeps every writer that does not come after it as an input, and a step that reads and writes the
store keeps what it reads. Only a step that writes the store without reading it uses the writer exception."""
import copy
import unittest

from helpers import check_contract

import start_scope
from test_v2 import EXAMPLE_DIR, example, owner_first, read, signature, with_clinic_question

STORE = "PART-6"  # the vaccination record


def with_second_writer(c):
    """The reminder step (STEP-4) also writes to the vaccination record that the clinic's first step
    (STEP-1) makes. STEP-4 reads the record (MOVE-2) and STEP-5 only reads it (MOVE-5)."""
    c["picture"]["data_flows"].append({"id": "MOVE-6", "from": "PART-7", "to": STORE, "label": "알림 처리 기록",
                                       "refs": ["DEC-3"], "data": "DATA-1"})
    return c


def owner_question_resolved(c):
    """The owner's question OPEN-1 is resolved, so only the clinic's question can hold a step."""
    q = next(q for q in c["open_items"] if q["id"] == "OPEN-1")
    q["status"], q["resolved_by"] = "resolved", "DEC-4"
    pic = c["picture"]
    pic["intent_links"] = [x for x in pic["intent_links"] if "OPEN-1" not in x.get("refs", [])]
    pic["summaries"]["intent_links"] = [x for x in pic["summaries"]["intent_links"]
                                        if "OPEN-1" not in x.get("refs", [])]
    for items in pic["structure"].values():
        for x in items if isinstance(items, list) else []:
            if "OPEN-1" in x.get("refs", []):
                x["refs"], x["status"] = ["DEC-4"], "decided"
    return c


def counterexample():
    return with_second_writer(owner_question_resolved(with_clinic_question(example())))


def clinic_question_resolved(c):
    q = next(q for q in c["open_items"] if q["id"] == "OPEN-3")
    q["status"], q["resolved_by"] = "resolved", "DEC-1"
    return c


def judged(c):
    return {s["id"]: s for s in start_scope.judge(c)["steps"]}


def inputs(c):
    return {sid: dict(s["inputs"]) for sid, s in judged(c).items()}


class ReaderKeepsEveryWriter(unittest.TestCase):
    """Two writers on two paths and a step that only reads the store."""

    def test_counterexample_passes_the_check(self):
        for d in (counterexample(), owner_first(counterexample())):
            self.assertEqual(check_contract.check(d, EXAMPLE_DIR)["exit_code"], 0)

    def test_both_writers_are_found(self):
        ix = start_scope.Index(counterexample())
        self.assertEqual(sorted(start_scope.writers_of(ix, STORE)), ["STEP-1", "STEP-4"])

    def test_pure_reader_waits_for_the_writer_of_the_other_path(self):
        for d in (counterexample(), owner_first(counterexample())):
            by = judged(d)
            self.assertEqual(by["STEP-1"]["verdict"], "answer")
            self.assertEqual(by["STEP-5"]["verdict"], "after")
            self.assertEqual(dict(by["STEP-5"]["inputs"]), {"STEP-4": ["flow", "store"], "STEP-1": ["store"]})
            self.assertIn("STEP-1", [r["id"] for r in by["STEP-5"]["reasons"] if r["kind"] == "step"])

    def test_the_clinic_question_touches_the_reader(self):
        rows = {r["question"]: r for r in start_scope.judge(counterexample())["unlock"]}
        self.assertIn("STEP-5", rows["OPEN-3"]["steps_touched"])


class ReadAndWriteKeepsWhatItReads(unittest.TestCase):
    """STEP-4 reads the record (MOVE-2) and writes to it (MOVE-6)."""

    def test_writing_does_not_remove_the_read(self):
        for d in (counterexample(), owner_first(counterexample())):
            by = judged(d)
            self.assertEqual(dict(by["STEP-4"]["inputs"]), {"STEP-1": ["store"]})
            self.assertEqual(by["STEP-4"]["verdict"], "after")

    def test_the_writer_exception_is_only_for_a_step_that_does_not_read(self):
        ix = start_scope.Index(counterexample())
        self.assertEqual(start_scope.makers_of(ix, STORE, "STEP-4", reads=True), ["STEP-1"])
        self.assertEqual(start_scope.makers_of(ix, STORE, "STEP-4", reads=False), [])
        self.assertEqual(start_scope.makers_of(ix, STORE, "STEP-1", reads=False), [])
        self.assertEqual(sorted(start_scope.makers_of(ix, STORE, "STEP-5")), ["STEP-1", "STEP-4"])

    def test_the_maker_that_only_writes_takes_from_no_one(self):
        self.assertEqual(inputs(counterexample())["STEP-1"], {})


class ListOrderAndAnswers(unittest.TestCase):
    def test_reordered_lists_keep_the_judgment(self):
        c = counterexample()
        base = signature(c)
        self.assertEqual(signature(owner_first(c)), base)
        d = copy.deepcopy(c)
        flow = d["picture"]["service_flow"]
        for key in ("steps", "edges", "lanes"):
            flow[key] = flow[key][::-1]
        d["picture"]["data_flows"] = d["picture"]["data_flows"][::-1]
        self.assertEqual(signature(d), base)

    def test_answering_the_writer_question_frees_the_reader(self):
        before = counterexample()
        after = clinic_question_resolved(counterexample())
        self.assertEqual(check_contract.check(after, EXAMPLE_DIR)["exit_code"], 0)
        b, a = judged(before), judged(after)
        self.assertEqual((b["STEP-1"]["verdict"], b["STEP-4"]["verdict"], b["STEP-5"]["verdict"]),
                         ("answer", "after", "after"))
        self.assertIn(a["STEP-1"]["verdict"], ("ready", "proposed"))
        for sid in ("STEP-4", "STEP-5"):
            self.assertIn(a[sid]["verdict"], ("ready", "proposed"), sid)
        self.assertEqual(dict(a["STEP-5"]["inputs"]), {"STEP-4": ["flow", "store"], "STEP-1": ["store"]})

    def test_the_example_is_unchanged(self):
        c = example()
        self.assertEqual(inputs(c)["STEP-5"], {"STEP-4": ["flow"], "STEP-1": ["store"]})
        self.assertEqual(start_scope.judge(c)["input_cycles"], [])


class Documented(unittest.TestCase):
    def test_contract_format(self):
        fmt = read("docs", "contract-format.md")
        self.assertIn("A step that reads the store takes it from every other writer that does not come after it", fmt)
        self.assertIn("writing to a store does not remove what the step reads from it", fmt)
        self.assertIn("A step that writes to the store and does not read it", fmt)

    def test_procedure(self):
        proc = read("docs", "procedure.md")
        self.assertIn("a step that reads it waits for every writer that does not come after it", proc)
        self.assertIn("because writing to it does not remove what it reads", proc)
        self.assertIn("Only a step that writes the store without reading it takes nothing from the writers of other "
                      "roles.", proc)


if __name__ == "__main__":
    unittest.main()
