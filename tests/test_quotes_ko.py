"""Sentence boundaries in Korean sources: tables, missing periods, sentence-final negation."""
import copy
import re
import unittest

from helpers import keys, load_case, load_contract, run

NAME = "tool-lending-ko"


def _contract():
    return copy.deepcopy(load_contract(NAME, "contract.good.json"))


def _excerpt(contract, text):
    return [e for e in contract["excerpts"] if e["quote"] == text][0]


def _found(contract):
    return keys(run(contract, NAME)["violations"])


class KoreanBoundaries(unittest.TestCase):
    def test_table_cell_sentences_are_whole_sentences(self):
        contract = _contract()
        for text in ("한 번에 최대 7일까지 빌릴 수 있다.", "연장은 한 번만 할 수 있다",
                     "안전 교육을 받지 않은 주민은 전동 공구를 빌릴 수 없다."):
            with self.subTest(text=text):
                ex = _excerpt(contract, text)
                self.assertNotIn(("TRUNCATED_QUOTE", ex["id"], None), _found(contract))

    def test_cut_inside_a_table_cell_is_detected(self):
        contract = _contract()
        ex = _excerpt(contract, "안전 교육을 받지 않은 주민은 전동 공구를 빌릴 수 없다.")
        ex["quote"] = "안전 교육을 받지 않은 주민은"
        self.assertIn(("TRUNCATED_QUOTE", ex["id"], None), _found(contract))

    def test_removing_a_sentence_final_word_is_detected(self):
        # Korean puts the negation or verb last. Removing it leaves an exact
        # prefix of the source, so the boundary rule reports it.
        for s in load_case(NAME)["verbatim_sentences"]:
            for word in s.get("contains_final", []):
                with self.subTest(sentence=s["text"], word=word):
                    contract = _contract()
                    ex = _excerpt(contract, s["text"])
                    changed = re.sub(r"\s*%s$" % re.escape(word), "", ex["quote"])
                    self.assertNotEqual(changed, ex["quote"])
                    ex["quote"] = changed
                    self.assertIn(("TRUNCATED_QUOTE", ex["id"], None), _found(contract))

    def test_cut_before_a_sentence_without_period(self):
        contract = _contract()
        ex = _excerpt(contract, "다른 날짜로 다시 신청할 수 있으면 다시 신청 버튼도 보여 주고요")
        ex["quote"] = "다시 신청 버튼도 보여 주고요"
        ex["location"]["column"] += len("다른 날짜로 다시 신청할 수 있으면 ")
        self.assertIn(("TRUNCATED_QUOTE", ex["id"], None), _found(contract))

    def test_condition_cut_from_the_end_is_detected(self):
        contract = _contract()
        ex = _excerpt(contract, "명단에 없으면 전동 공구는 신청 화면에 보이지 않게 해 주세요.")
        ex["quote"] = "명단에 없으면"
        self.assertIn(("TRUNCATED_QUOTE", ex["id"], None), _found(contract))


if __name__ == "__main__":
    unittest.main()
