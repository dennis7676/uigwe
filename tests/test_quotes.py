"""Negations and conditions in user sentences must survive into the contract verbatim."""
import copy
import os
import re
import unittest

from helpers import case_dir, case_names, keys, load_case, load_contract, run


def _excerpt_with(contract, text):
    return [e for e in contract["excerpts"] if e["quote"] == text]


class VerbatimSentences(unittest.TestCase):
    def test_sentences_with_negation_or_condition_are_quoted_verbatim(self):
        for name in case_names():
            expected = load_case(name)
            contract = load_contract(name, "contract.good.json")
            result = run(contract, name)
            flagged = {v["item"] for v in result["violations"]}
            for s in expected["verbatim_sentences"]:
                with self.subTest(case=name, sentence=s["text"]):
                    with open(os.path.join(case_dir(name), s["source"]), encoding="utf-8") as f:
                        self.assertIn(s["text"], f.read())
                    for word in s["contains"]:
                        self.assertIn(word, s["text"])
                    matches = _excerpt_with(contract, s["text"])
                    self.assertEqual(len(matches), 1, "sentence not quoted exactly once")
                    self.assertNotIn(matches[0]["id"], flagged)

    def test_removing_a_negation_or_condition_is_detected(self):
        for name in case_names():
            expected = load_case(name)
            for s in expected["verbatim_sentences"]:
                for word in s["contains"]:
                    with self.subTest(case=name, sentence=s["text"], word=word):
                        contract = copy.deepcopy(load_contract(name, "contract.good.json"))
                        ex = _excerpt_with(contract, s["text"])[0]
                        changed = re.sub(r"\s*\b%s\b" % re.escape(word), "", ex["quote"], count=1).strip()
                        self.assertNotEqual(changed, ex["quote"])
                        ex["quote"] = changed
                        found = keys(run(contract, name)["violations"])
                        self.assertIn(("ALTERED_QUOTE", ex["id"], None), found)

    def test_cutting_the_conditional_clause_is_detected(self):
        # The cut quote is still an exact substring at the right position,
        # so only the sentence-boundary rule can catch it.
        name = "explainer-page"
        contract = copy.deepcopy(load_contract(name, "contract.good.json"))
        ex = _excerpt_with(contract, "No. Do not animate the illustrations, because some residents get dizzy from motion.")[0]
        ex["quote"] = "No."
        self.assertNotIn(("TRUNCATED_QUOTE", ex["id"], None), keys(run(contract, name)["violations"]))
        ex["quote"] = "No. Do not animate the illustrations"
        self.assertIn(("TRUNCATED_QUOTE", ex["id"], None), keys(run(contract, name)["violations"]))

    def test_cutting_the_start_of_a_sentence_is_detected(self):
        name = "explainer-page"
        contract = copy.deepcopy(load_contract(name, "contract.good.json"))
        ex = _excerpt_with(contract, "Not unless the resident ticks a box to receive reminders.")[0]
        ex["quote"] = "the resident ticks a box to receive reminders."
        ex["location"]["column"] += len("Not unless ")
        self.assertIn(("TRUNCATED_QUOTE", ex["id"], None), keys(run(contract, name)["violations"]))

    def test_wrong_location_is_detected(self):
        name = "async-processing"
        contract = copy.deepcopy(load_contract(name, "contract.good.json"))
        ex = contract["excerpts"][0]
        ex["location"]["column"] += 1
        self.assertIn(("ALTERED_QUOTE", ex["id"], None), keys(run(contract, name)["violations"]))
        ex["location"]["line"] = 10000
        self.assertIn(("QUOTE_LOCATION_INVALID", ex["id"], None), keys(run(contract, name)["violations"]))


if __name__ == "__main__":
    unittest.main()
