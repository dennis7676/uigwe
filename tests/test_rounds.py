"""Question rounds: the order of the questions, recording answers, applying them and the page."""
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, SCRIPTS, case_dir, check_contract, doc_path, keys, load_case, load_contract, run

import question_round as Q  # noqa: E402
import record_answers  # noqa: E402
import render_contract as R  # noqa: E402

CASES = ("tool-lending-ko", "async-processing")
EXAMPLES = os.path.join(ROOT, "examples")
FORBIDDEN = ("어긋", "엇갈", "재다", "재고 ", "잰다", "갈리", "가르다", "가른", "지켜보", "돌리", "돌려", "잡다", "잡아", "잡은",
             "붙이", "붙여", "박다", "박아", "태우", "태워", "나오", "나와", "나온", "밀리", "밀려", "넘기", "넘겨")


def rounds(name):
    return load_case(name)["rounds"]


def plan(name, file_name):
    return Q.plan(load_contract(name, file_name))


def by(lst, oid):
    return [x for x in lst if x["id"] == oid][0]


def read(name, file_name):
    with open(os.path.join(case_dir(name), file_name), encoding="utf-8") as f:
        return f.read()


class D1Order(unittest.TestCase):
    def test_round_one_asks_the_frozen_questions(self):
        for name in CASES:
            exp = rounds(name)["round1"]
            pl = plan(name, exp["contract"])
            with self.subTest(case=name):
                self.assertEqual([c["id"] for c in pl["ask"]], exp["ask"])
                self.assertEqual(sorted(pl["blocking"]), sorted(exp["blocking"]))
                self.assertEqual({c["id"]: c["waiting_on"] for c in pl["waiting"]}, exp["waiting"])
                self.assertEqual([c["id"] for c in pl["later"]], exp["kept_outside_budget"])
                self.assertEqual([h["id"] for h in pl["checks"]], exp["not_asked_checks"])
                self.assertEqual((pl["round"], pl["asked_version"], pl["budget"]),
                                 (exp["round"], exp["asked_version"], exp["budget"]))

    def test_round_two_asks_what_is_left(self):
        for name in CASES:
            exp = rounds(name)["round2"]
            pl = plan(name, exp["contract"])
            with self.subTest(case=name):
                self.assertEqual([c["id"] for c in pl["ask"]], exp["ask"])
                self.assertEqual(pl["round"], exp["round"])
                if "waiting" in exp:
                    self.assertEqual({c["id"]: c["waiting_on"] for c in pl["waiting"]}, exp["waiting"])

    def test_nothing_outside_the_budget_is_removed(self):
        for name in CASES:
            c = load_contract(name, "contract.good.json")
            pl = Q.plan(c)
            every = [x["id"] for x in Q.candidates(c)]
            with self.subTest(case=name):
                self.assertEqual(len(pl["ask"]), 3)
                self.assertEqual(sorted(x["id"] for x in pl["ask"] + pl["later"] + pl["waiting"]), sorted(every))
                big = Q.plan(c, 100)
                self.assertEqual(len(big["ask"]) + len(big["waiting"]), len(every))

    def test_upper_question_first(self):
        c = load_contract("tool-lending-ko", "contract.good.json")
        self.assertNotIn("OPEN-8", [x["id"] for x in Q.plan(c, 100)["ask"]])
        by(c["open_items"], "OPEN-3")["status"] = "resolved"
        by(c["open_items"], "OPEN-3")["resolved_by"] = "DEC-9"
        self.assertIn("OPEN-8", [x["id"] for x in Q.plan(c, 100)["ask"]])

    def test_blocking_is_marked_outside_the_budget(self):
        pl = Q.plan(load_contract("tool-lending-ko", "contract.good.json"), 1)
        self.assertEqual([x["id"] for x in pl["ask"]], ["OPEN-3"])
        self.assertEqual([x["id"] for x in pl["later"] if x["blocking"]], ["OPEN-5", "OPEN-1"])
        self.assertEqual(sorted(pl["blocking"]), ["OPEN-1", "OPEN-3", "OPEN-5"])

    def test_same_contract_same_output_twice(self):
        script = os.path.join(SCRIPTS, "next_questions.py")
        for name in CASES:
            for k in ("contract.good.json", "contract.round2.json"):
                for flag in ([], ["--json"], ["--form"]):
                    outs = [subprocess.run([sys.executable, script, os.path.join(case_dir(name), k)] + flag,
                                           stdout=subprocess.PIPE, cwd=ROOT, check=True).stdout for _ in range(2)]
                    with self.subTest(case=name, contract=k, flag=flag):
                        self.assertEqual(outs[0], outs[1])
                        self.assertTrue(outs[0])

    def test_importance_is_required_once_rounds_are_used(self):
        c = load_contract("tool-lending-ko", "contract.good.json")
        del by(c["open_items"], "OPEN-2")["importance"]
        self.assertEqual(keys(run(c, "tool-lending-ko")["violations"]),
                         [("IMPORTANCE_MISSING", "OPEN-2", "importance")])
        c.pop("rounds")
        self.assertEqual(run(c, "tool-lending-ko")["violations"], [])

    def test_dependency_circle(self):
        c = load_contract("tool-lending-ko", "contract.good.json")
        by(c["open_items"], "OPEN-3")["depends_on"] = ["OPEN-8"]
        self.assertEqual([v["code"] for v in run(c, "tool-lending-ko")["violations"]], ["DEPENDENCY_CYCLE"])


class D2Answers(unittest.TestCase):
    def test_record_is_the_stored_record(self):
        for name in CASES:
            c = load_contract(name, "contract.good.json")
            text = read(name, rounds(name)["answers_file"])
            rec = record_answers.record(c, text, "answers-round-1.md")
            with self.subTest(case=name):
                self.assertEqual(rec, json.loads(read(name, "answers-round-1.json")))

    def test_answers_word_for_word(self):
        for name in CASES:
            text = read(name, "answers-round-1.md")
            rec = json.loads(read(name, "answers-round-1.json"))
            lines = text.split("\n")
            for exp, got in zip(rounds(name)["answers"], rec["answers"]):
                with self.subTest(case=name, question=exp["question"]):
                    self.assertEqual(got["question"], exp["question"])
                    self.assertEqual(got["answered"], exp["answered"])
                    if "choice" in exp:
                        self.assertEqual(got["choice"], exp["choice"])
                    quotes = " ".join(f["quote"] for f in got["fields"])
                    for w in exp.get("keeps", []):
                        self.assertIn(w, quotes)
                    for f in got["fields"]:
                        n = f["quote"].count("\n") + 1
                        self.assertEqual("\n".join(lines[f["line"] - 1:f["line"] - 1 + n]).rstrip(), f["quote"])

    def test_same_form_same_hash_twice(self):
        script = os.path.join(SCRIPTS, "record_answers.py")
        for name in CASES:
            digests = []
            for _ in range(2):
                with tempfile.TemporaryDirectory() as d:
                    subprocess.run([sys.executable, script, os.path.join(case_dir(name), "contract.good.json"),
                                    os.path.join(case_dir(name), "answers-round-1.md"), "--out-dir", d],
                                   stdout=subprocess.PIPE, check=True, cwd=ROOT)
                    h = hashlib.sha256()
                    for f in sorted(os.listdir(d)):
                        with open(os.path.join(d, f), "rb") as fh:
                            h.update(f.encode() + fh.read())
                    digests.append(h.hexdigest())
            with self.subTest(case=name):
                self.assertEqual(digests[0], digests[1])

    def test_saved_file_is_not_overwritten_and_form_must_match(self):
        c = load_contract("tool-lending-ko", "contract.good.json")
        text = read("tool-lending-ko", "answers-round-1.md")
        with self.assertRaises(record_answers.FormError):
            record_answers.record(c, text.replace("계약 버전: 4", "계약 버전: 3"), "x.md")
        with self.assertRaises(record_answers.FormError):
            record_answers.record(c, text + "\n[답할 것 9] 없는 질문\n답: 예\n", "x.md")
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, "filled.txt")
            with open(src, "w", encoding="utf-8") as f:
                f.write(text)
            record_answers.save(os.path.join(case_dir("tool-lending-ko"), "contract.good.json"), src, d)
            with open(src, "w", encoding="utf-8") as f:
                f.write(text.replace("그대로 두세요.", "지워 주세요."))
            with self.assertRaises(record_answers.FormError):
                record_answers.save(os.path.join(case_dir("tool-lending-ko"), "contract.good.json"), src, d)

    def test_choice_is_read_as_a_format(self):
        self.assertEqual([Q.choice_value(v) for v in ("1", "2안", "Option 2", "맞는 안 없음", "none fit", "", "1이나 2")],
                         [1, 2, 2, "none_fit", "none_fit", None, "unparsed"])

    def test_page_has_this_round_and_the_form(self):
        for name in CASES:
            for k in ("contract.good.json", "contract.round2.json"):
                c = load_contract(name, k)
                page = R.render(c, case_dir(name))
                sec = page.split('<section id="round">', 1)[1].split('</section>', 1)[0]
                brief = page.split('<header id="top">', 1)[1].split('</header>', 1)[0]
                pl = Q.plan(c)
                with self.subTest(case=name, contract=k):
                    self.assertNotIn('class="q r', sec)
                    self.assertEqual(brief.count('class="exec-decision"'), len(pl["ask"]))
                    form = re.search(r'<pre class="form" id="round-form">(.*?)</pre>', sec, re.S).group(1)
                    self.assertEqual(R.html.unescape(form), Q.form_text(c, pl))
                    self.assertIn("connect-src 'none'", page)
                    self.assertIn("script-src 'sha256-", page)
                    for cand in pl["ask"]:
                        if cand["kind"] in ("options", "proposal"):
                            self.assertIn(R.esc(R.LABELS[R.detect_lang(c)]["none_fit_row"]), brief)
                            self.assertIn(R.esc(R.LABELS[R.detect_lang(c)]["recommended"]), brief)
                        self.assertNotRegex(R.html.unescape(re.sub(r"<[^>]+>", " ", sec)), r"\b[A-Z]{2,5}-\d+\b")


class D3Apply(unittest.TestCase):
    def test_eval_contracts(self):
        for name in CASES:
            for file_name, spec in sorted(rounds(name)["contracts"].items()):
                result = run(load_contract(name, file_name), name)
                found = keys(result["violations"])
                with self.subTest(case=name, contract=file_name):
                    self.assertEqual(result["exit_code"], spec["expected_exit"], found)
                    want = sorted((d["code"], d["item"]) for d in spec["planted_defects"])
                    self.assertEqual(sorted((k[0], k[1]) for k in found), want)
                    for d in spec["planted_defects"]:
                        if "field" in d:
                            self.assertIn((d["code"], d["item"], d["field"]), found)
                    warns = sorted((w["code"], w["item"], w.get("field")) for w in result["warnings"])
                    self.assertEqual(warns, sorted((w["code"], w["item"], w.get("field"))
                                                   for w in spec["expected_warnings"]))

    def test_closed_and_open_after_the_answers(self):
        for name in CASES:
            exp = rounds(name)["round2"]
            c = load_contract(name, exp["contract"])
            with self.subTest(case=name):
                for q, d in exp["closed"].items():
                    o = Q.index(c)[q]
                    self.assertEqual((o["status"], o["resolved_by"]), ("resolved", d))
                    self.assertEqual(by(c["decisions"], d)["status"], "decided")
                for q in exp["still_open"]:
                    self.assertEqual(Q.index(c)[q]["status"], "open")
                for q in exp.get("became_planning", []):
                    self.assertEqual(Q.index(c)[q]["kind"], "blank")
                # Round 2 is asked from the current version. The answers of round 1 were applied in an earlier
                # version (applied_version); the version after it only registered new questions, and its
                # previous hash is the hash of that version.
                self.assertEqual(c["version"]["number"], exp["asked_version"])
                rnd = [r for r in c["rounds"] if r["number"] == 1][0]
                self.assertEqual(rnd["version"], exp["applied_version"])
                self.assertEqual(rnd["asked_version"], load_contract(name, "contract.good.json")["version"]["number"])
                self.assertEqual(c["version"]["previous_hash"], exp["previous_hash"])

    def test_answer_without_picture_update(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        by(c["picture"]["structure"]["structure"], "PART-14")["refs"] = ["DEC-9"]
        self.assertEqual(keys(run(c, "tool-lending-ko")["violations"]),
                         [("ANSWER_NOT_PICTURED", "PART-14", "DEC-15")])

    def test_summary_on_a_closed_question(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        c["picture"]["summaries"]["intent_links"][0]["refs"] = ["OPEN-3"]
        self.assertEqual(keys(run(c, "tool-lending-ko")["violations"]),
                         [("CLOSED_QUESTION_PICTURED", "picture.summaries.intent_links[0]", "OPEN-3")])

    def test_decision_must_cite_the_answer(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        by(c["decisions"], "DEC-16")["evidence"] = ["EX-19"]
        self.assertEqual(keys(run(c, "tool-lending-ko")["violations"]),
                         [("UNANSWERED_DECIDED", "OPEN-1", "evidence")])

    def test_none_fit_is_not_a_choice(self):
        c = load_contract("async-processing", "contract.round2.json")
        good = copy.deepcopy(c)
        # recorded as the option text
        o1 = by(c["open_items"], "OPEN-1")
        o1.update({"kind": "options", "options": ["An email with a link when the text is ready",
                                                  "A list of past uploads"],
                   "option_effects": ["a", "b"], "status": "resolved", "resolved_by": "DEC-14"})
        o1.pop("situation_report")
        o1.pop("depends_on")
        c["decisions"].append({"id": "DEC-14", "component": "ui", "status": "decided", "title": "Way back",
                               "choice": "A list of past uploads", "evidence": ["EX-22"], "addresses": ["REQ-3"]})
        c["rounds"][0]["changes"][0]["decisions"].append("DEC-14")
        codes = [k[:2] for k in keys(run(c, "async-processing")["violations"])]
        self.assertIn(("OPTION_NOT_CHOSEN", "OPEN-1"), codes)
        # left as a choice after 'none fit'
        c = copy.deepcopy(good)
        o1 = by(c["open_items"], "OPEN-1")
        o1.update({"kind": "options", "options": ["x", "y"], "option_effects": ["a", "b"]})
        o1.pop("situation_report")
        m1 = by(c["walk"]["mismatches"], "MIS-1")
        m1["kind"] = "options"
        m1["handling"] = {"small_test": {"options": ["x", "y"], "test": "t"}}
        self.assertIn(("NONE_FIT_NOT_PLANNING", "OPEN-1", "kind"), keys(run(c, "async-processing")["violations"]))

    def test_round_change_and_version(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        c["rounds"][0]["changes"] = c["rounds"][0]["changes"][1:]
        self.assertEqual(keys(run(c, "tool-lending-ko")["violations"]),
                         [("ROUND_CHANGE_UNRECORDED", "DEC-15", "ANS-1")])
        c = load_contract("tool-lending-ko", "contract.round2.json")
        c["rounds"][0]["version"] = 4
        self.assertEqual(keys(run(c, "tool-lending-ko")["violations"]),
                         [("ROUND_CHANGE_UNRECORDED", "rounds[1]", "version")])

    def test_picture_4_is_computed_again(self):
        for name, line in (("tool-lending-ko", "LINE-4"), ("async-processing", "LINE-2")):
            before = by(load_contract(name, "contract.good.json")["picture"]["intent_links"], line)
            after = by(load_contract(name, "contract.round2.json")["picture"]["intent_links"], line)
            with self.subTest(case=name):
                self.assertEqual(before["alignment"], "blank")
                self.assertNotEqual(after["alignment"], "blank")
        # 'matches' needs the decision: with the decision still a proposal the checker refuses it
        c = load_contract("tool-lending-ko", "contract.round2.json")
        d = by(c["decisions"], "DEC-16")
        d["status"] = "proposed"
        d["rationale"] = "r"
        self.assertIn(("ALIGNED_ON_UNSETTLED", "LINE-4", "alignment"), keys(run(c, "tool-lending-ko")["violations"]))

    def test_page_marks_what_the_last_round_decided(self):
        for name in CASES:
            c = load_contract(name, "contract.round2.json")
            L = R.LABELS[R.detect_lang(c)]
            page = R.render(c, case_dir(name))
            new = rounds(name)["round2"]["newly_decided"]
            sec = page.split('<section id="round">', 1)[1].split("</section>", 1)[0]
            with self.subTest(case=name):
                self.assertEqual(sec.count('<span class="tag tagn">%s</span>' % R.esc(L["new_tag"])), len(new))
                fig4 = page[page.index('id="fig-intent"'):].split('</section>', 1)[0]
                self.assertIn(R.esc(L["new_tag"]), fig4)
                self.assertNotIn('class="tag tagn"', R.render(load_contract(name, "contract.good.json"),
                                                              case_dir(name)))


class D4Evals(unittest.TestCase):
    def test_answer_files_are_fictional_and_have_the_cases(self):
        kinds = set()
        for name in CASES:
            for a in rounds(name)["answers"]:
                kinds.add(a["kind"])
        self.assertEqual(kinds, {"free", "none_fit", "no_answer"})

    def test_every_defect_kind_is_planted(self):
        kinds = set()
        for name in CASES:
            spec = rounds(name)["contracts"]["contract.round2-defective.json"]
            kinds.update(d["kind"] for d in spec["planted_defects"] + spec["expected_warnings"])
        self.assertEqual(kinds, {"answer_not_pictured", "unanswered_decided", "altered_quote", "none_fit_as_option",
                                 "child_before_parent"})

    def test_examples_are_current(self):
        for name in CASES:
            path = os.path.join(EXAMPLES, "%s.round2.html" % name)
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), R.render(load_contract(name, "contract.round2.json"), case_dir(name)))

    def test_no_forbidden_words_on_the_pages_and_documents(self):
        texts = []
        for name in CASES:
            for k in ("contract.good.json", "contract.round2.json"):
                c = load_contract(name, k)
                text = R.html.unescape(re.sub(r"<[^>]+>", " ", R.render(c, case_dir(name))))
                for ex in c["excerpts"]:   # the user's own words are quoted as written
                    text = text.replace(ex["quote"], "")
                texts.append((name + k, text))
            texts.append((name + "answers", read(name, "answers-round-1.md")))
        for path in ("SKILL.md", "README.md", os.path.join("docs", "contract-format.md"), os.path.join("docs", "procedure.md"),
                     os.path.join("docs", "checks.md"), os.path.join("docs", "page.md"), os.path.join("docs", "walkthrough.md")):
            with open(doc_path(path), encoding="utf-8") as f:
                texts.append((path, f.read()))
        for where, text in texts:
            with self.subTest(where=where):
                for w in FORBIDDEN:
                    self.assertNotIn(w, text.replace('이 답이 나와도 더 기다리는 단계', ''))
                for ch in ("\u00b7", "\u2014"):
                    self.assertNotIn(ch, text)


if __name__ == "__main__":
    unittest.main()
