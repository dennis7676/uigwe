"""The walk through processing items keeps the item together with the data that reaches
it, so the same item reached with other data is walked again, a loop of items ends, and the order of data_flows does
not change what a step writes or reads. The same holds for the items that wait on one reason (depends_on) in
judge_step. All on the fictional pet vaccination example."""
import copy
import threading
import unittest

from helpers import check_contract

import start_scope
from test_v2 import EXAMPLE_DIR, example, with_clinic_question

STORE = "PART-6"  # the vaccination record


def passes(test, c):
    result = check_contract.check(c, EXAMPLE_DIR)
    test.assertEqual(result["exit_code"], 0, result["violations"])


def reversed_flows(c):
    d = copy.deepcopy(c)
    d["picture"]["data_flows"].reverse()
    return d


def verdicts(c):
    return {s["id"]: (s["verdict"], s["inputs"]) for s in start_scope.judge(c)["steps"]}


def add_items(c, refs, numbers=(9, 10)):
    for n in numbers:
        c["picture"]["structure"]["backend"].append({"id": "PART-%d" % n, "label": "처리 %d" % n,
                                                     "status": "decided", "refs": refs})


def two_data_write():
    """The clinic's step sends two data items through PART-9 and PART-10; only DATA-2 goes on to the
    vaccination record. The hops cite only an excerpt, so they belong to the step by their data alone."""
    c = with_clinic_question(example())
    add_items(c, ["DEC-1"])
    first = c["picture"]["data_flows"][0]
    first["to"] = "PART-9"
    other = copy.deepcopy(first)
    other.update(id="MOVE-6", data="DATA-2")
    ex = [c["excerpts"][0]["id"]]
    c["picture"]["data_flows"] += [
        other,
        {"id": "MOVE-7", "from": "PART-9", "to": "PART-10", "data": "DATA-1", "label": "기록", "refs": ex},
        {"id": "MOVE-8", "from": "PART-9", "to": "PART-10", "data": "DATA-2", "label": "알림", "refs": ex},
        {"id": "MOVE-9", "from": "PART-10", "to": STORE, "data": "DATA-2", "label": "알림 저장", "refs": ex}]
    return c


def two_data_read():
    """The owner's step reads through PART-9 and PART-10; two data items go from PART-10 to PART-9, and
    only DATA-2 comes from the vaccination record into PART-10."""
    c = with_clinic_question(example())
    add_items(c, ["DEC-4"])
    last = next(m for m in c["picture"]["data_flows"] if m["id"] == "MOVE-5")
    last["from"] = "PART-9"
    c["picture"]["data_flows"] += [
        {"id": "MOVE-6", "from": "PART-10", "to": "PART-9", "data": "DATA-1", "label": "기록", "refs": ["TR-4"]},
        {"id": "MOVE-7", "from": "PART-10", "to": "PART-9", "data": "DATA-2", "label": "알림", "refs": ["TR-4"]},
        {"id": "MOVE-8", "from": STORE, "to": "PART-10", "data": "DATA-2", "label": "알림 조회",
         "refs": [c["excerpts"][0]["id"]]}]
    return c


def store_writes(c, sid="STEP-1"):
    ix = start_scope.Index(c)
    st = ix.get(sid)
    return sorted(m["id"] for m in start_scope.writes_of(ix, st, start_scope.step_transitions(ix, st), into={STORE},
                                                         by_decision=True))


def store_reads(c, sid="STEP-5"):
    ix = start_scope.Index(c)
    st = ix.get(sid)
    return sorted({item for item, m in start_scope.reads_of(ix, st, start_scope.step_transitions(ix, st), ix.stores)})


def finishes(test, fn, seconds=10):
    """Runs `fn` on a thread and fails when it does not return in time (a walk that does not end)."""
    box = {}

    def run():
        box["value"] = fn()

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(seconds)
    test.assertFalse(t.is_alive(), "the walk did not end")
    return box["value"]


class OtherDataThroughTheSameItem(unittest.TestCase):
    """An item reached again with other data is walked again, in either order of data_flows."""

    def test_write_counterexample_in_both_orders(self):
        c = two_data_write()
        for label, d in (("forward", c), ("reversed", reversed_flows(c))):
            with self.subTest(order=label):
                passes(self, d)
                self.assertEqual(store_writes(d), ["MOVE-9"])
                self.assertEqual(start_scope.writers_of(start_scope.Index(d), STORE), ["STEP-1"])
                step = {s["id"]: s for s in start_scope.judge(d)["steps"]}["STEP-4"]
                self.assertEqual(step["verdict"], "after")
                self.assertEqual(step["inputs"], [("STEP-1", ["store"])])
        self.assertEqual(verdicts(c), verdicts(reversed_flows(c)))

    def test_read_counterexample_in_both_orders(self):
        c = two_data_read()
        for label, d in (("forward", c), ("reversed", reversed_flows(c))):
            with self.subTest(order=label):
                passes(self, d)
                self.assertEqual(store_reads(d), [STORE])
                step = {s["id"]: s for s in start_scope.judge(d)["steps"]}["STEP-5"]
                self.assertEqual(step["inputs"], [("STEP-4", ["flow"]), ("STEP-1", ["store"])])
        self.assertEqual(verdicts(c), verdicts(reversed_flows(c)))


class LoopOfProcessingItems(unittest.TestCase):
    """A loop of processing items (PART-9 -> PART-10 -> PART-9) ends, with the same data and with other data. A hop
    that cites the step's transition brings the other data into the loop; only that data reaches the store."""

    def loop_write(self):
        c = with_clinic_question(example())
        add_items(c, ["DEC-1"])
        c["picture"]["data_flows"][0]["to"] = "PART-9"
        ex = [c["excerpts"][0]["id"]]
        c["picture"]["data_flows"] += [
            {"id": "MOVE-6", "from": "PART-9", "to": "PART-10", "data": "DATA-1", "label": "확인", "refs": ex},
            {"id": "MOVE-7", "from": "PART-10", "to": "PART-9", "data": "DATA-1", "label": "다시 확인", "refs": ex},
            {"id": "MOVE-8", "from": "PART-10", "to": "PART-9", "data": "DATA-2", "label": "알림", "refs": ["TR-1"]},
            {"id": "MOVE-9", "from": "PART-9", "to": "PART-10", "data": "DATA-2", "label": "알림 확인", "refs": ex},
            {"id": "MOVE-10", "from": "PART-10", "to": STORE, "data": "DATA-2", "label": "알림 저장", "refs": ex}]
        return c

    def loop_read(self):
        c = with_clinic_question(example())
        add_items(c, ["DEC-4"])
        next(m for m in c["picture"]["data_flows"] if m["id"] == "MOVE-5")["from"] = "PART-9"
        ex = [c["excerpts"][0]["id"]]
        c["picture"]["data_flows"] += [
            {"id": "MOVE-6", "from": "PART-10", "to": "PART-9", "data": "DATA-1", "label": "조회", "refs": ["TR-4"]},
            {"id": "MOVE-7", "from": "PART-9", "to": "PART-10", "data": "DATA-1", "label": "다시 조회", "refs": ex},
            {"id": "MOVE-8", "from": "PART-9", "to": "PART-10", "data": "DATA-2", "label": "알림", "refs": ex},
            {"id": "MOVE-9", "from": "PART-10", "to": "PART-9", "data": "DATA-2", "label": "알림 조회", "refs": ["TR-4"]},
            {"id": "MOVE-10", "from": STORE, "to": "PART-10", "data": "DATA-2", "label": "기록 조회", "refs": ex}]
        return c

    def test_write_walk_ends_and_finds_the_store(self):
        c = self.loop_write()
        passes(self, c)
        for d in (c, reversed_flows(c)):
            self.assertEqual(finishes(self, lambda: store_writes(d)), ["MOVE-10"])
            self.assertEqual(finishes(self, lambda: verdicts(d)), verdicts(c))

    def test_read_walk_ends_and_finds_the_store(self):
        c = self.loop_read()
        passes(self, c)
        for d in (c, reversed_flows(c)):
            self.assertEqual(finishes(self, lambda: store_reads(d)), [STORE])
            self.assertEqual(finishes(self, lambda: verdicts(d)), verdicts(c))


class ItemsWaitingOnOneReason(unittest.TestCase):
    """The same kind of order in judge_step: two proposals of a step wait on one question that is placed on another
    step. Both take the question's level whichever proposal the step lists first."""

    def contract(self, refs):
        c = with_clinic_question(example())
        for d in c["decisions"]:
            if d["id"] in ("DEC-7", "DEC-11"):
                d["depends_on"] = ["OPEN-1"]
        next(s for s in c["picture"]["service_flow"]["steps"] if s["id"] == "STEP-1")["refs"] = refs
        return c

    def reasons(self, c):
        step = {s["id"]: s for s in start_scope.judge(c)["steps"]}["STEP-1"]
        return step["verdict"], {r["id"]: (r["level"], r.get("waits_on"), r.get("needed_by")) for r in step["reasons"]}

    def test_both_proposals_wait_in_either_order(self):
        first = self.contract(["TR-1", "TR-2", "DEC-1", "DEC-7", "DEC-11"])
        second = self.contract(["TR-1", "TR-2", "DEC-1", "DEC-11", "DEC-7"])
        passes(self, first)
        passes(self, second)
        verdict, got = self.reasons(first)
        self.assertEqual(verdict, "answer")
        self.assertEqual(got["DEC-7"][:2], ("answer", "OPEN-1"))
        self.assertEqual(got["DEC-11"][:2], ("answer", "OPEN-1"))
        self.assertEqual(self.reasons(second), (verdict, got))


if __name__ == "__main__":
    unittest.main()
