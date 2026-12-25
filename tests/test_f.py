"""Comparing the build with the contract (observations, the two verdicts, the record rules, the page)."""
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import unittest

from helpers import ROOT, SCRIPTS, case_dir, load_case, load_contract, run

import canonicalize  # noqa: E402
import check_contract as K  # noqa: E402
import compare_build as C  # noqa: E402
import question_round as Q  # noqa: E402
import record_observations as RO  # noqa: E402
import render_build as RB  # noqa: E402
import render_contract as R  # noqa: E402
import render_scope as RS  # noqa: E402
import start_scope as S  # noqa: E402

CASES = ("tool-lending-ko", "async-processing")
EXAMPLES = os.path.join(ROOT, "examples")
OBSERVED_PAGES = {"tool-lending-ko": "contract.observed.json", "async-processing": "contract.observed-defective.json"}
ID = re.compile(r"\b[A-Z]+-\d+\b")


def observed(name, kind="good"):
    return load_contract(name, load_case(name)["build"][kind]["file"])


def codes(contract, name):
    return [(v["code"], v["item"]) for v in run(contract, name)["violations"]]


def obs_of(c, oid):
    return next(o for o in c["walk"]["observations"] if o["id"] == oid)


def section(html, sid):
    start = html.index('id="%s"' % sid)
    end = html.find("<section", start + 1)
    return html[start:end if end > 0 else len(html)]


def visible(html):
    return re.sub(r"<[^>]+>", " ", html)


# ---------------------------------------------------------------------------
# F0. Screen fixes
# ---------------------------------------------------------------------------

class F0EarlierSteps(unittest.TestCase):
    def test_a_later_step_is_never_an_earlier_step(self):
        for name in CASES:
            for k in ("contract.good.json", "contract.round2.json"):
                c = load_contract(name, k)
                ix = S.Index(c)
                j = S.judge(c)
                with self.subTest(case=name, contract=k):
                    for s in j["steps"]:
                        for f, _ in s["inputs"]:
                            self.assertLess(ix.rank[f], ix.rank[s["id"]], (s["id"], f))

    def test_no_two_steps_wait_for_each_other(self):
        for name in CASES:
            j = S.judge(load_contract(name, "contract.round2.json"))
            ins = {s["id"]: {f for f, _ in s["inputs"]} for s in j["steps"]}
            for a, fs in ins.items():
                for b in fs:
                    self.assertNotIn(a, ins.get(b, set()), (a, b))

    def test_the_named_cases(self):
        j = S.judge(load_contract("tool-lending-ko", "contract.round2.json"))
        ins = {s["id"]: dict(s["inputs"]) for s in j["steps"]}
        self.assertEqual(ins["STEP-3"], {"STEP-2": ["flow"]})           # not the later "승인 대기"
        j = S.judge(load_contract("async-processing", "contract.round2.json"))
        ins = {s["id"]: dict(s["inputs"]) for s in j["steps"]}
        self.assertEqual(ins["STEP-9"], {"STEP-5": ["flow"]})           # "Share the link" does not wait for "Read"
        # "Read and print" reads the recipe text: every writer before it ("Recognize", "Correct", "Print a clean card")
        self.assertEqual(ins["STEP-10"], {"STEP-9": ["flow"], "STEP-3": ["store"], "STEP-5": ["store"],
                                          "STEP-6": ["store"]})


class F0Tags(unittest.TestCase):
    def test_tags_of_different_kinds_share_a_line(self):
        marks = [("badge", {"kind": "planning", "items": [["12", "#q12", "12 x"]], "word": "w", "prefix": "",
                            "text": "12 기획"}),
                 ("badge", {"kind": "check", "items": [["2", "#p2", ""]], "word": "", "prefix": "제안 ",
                            "text": "제안 2"})]
        self.assertEqual(R.marks_height(marks, 87, R.mark_reach(0, 87)), R.MARK_H)
        self.assertEqual(R.marks_height(marks, 87), 2 * R.MARK_H)          # without room to the side: two lines
        boxes = R.mark_boxes(marks, 0, 0, 87, R.mark_reach(0, 87, 100))  # never past the next node of the row
        self.assertLessEqual(max(b[0] + b[2] for _, _, _, b in boxes), 100)

    def test_picture_1_of_round_2_stays_compact_with_decision_labels(self):
        page = R.render(load_contract("tool-lending-ko", "contract.round2.json"), case_dir("tool-lending-ko"))
        h = float(re.search(r'<svg class="fig flow1 wide"[^>]* height="([0-9.]+)"', page).group(1))
        self.assertLessEqual(h, 540)


class F0ScopeSection(unittest.TestCase):
    def test_each_step_has_one_counted_line_and_folded_reasons(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        j = S.judge(c)
        html = RS.render(c, "ko")[0]
        for s in j["steps"]:
            if s["outside"]:
                continue
            line = RS.step_line(s, "ko")
            self.assertIn('<span class="sc-one">%s</span>' % RS.esc(line), html)
        self.assertEqual(RS.step_line(next(s for s in j["steps"] if s["id"] == "STEP-3"), "ko"),
                         "질문 3건, 기다리는 앞 단계 1개")
        self.assertIn("<h4>이 단계 자체의 이유</h4>", html)
        self.assertIn("<h4>앞 단계 때문에 기다리는 이유</h4>", html)
        self.assertGreaterEqual(html.count("<details><summary>이유 보기</summary>"), 12)

    def test_question_summary_with_bars_from_the_unlock_count(self):
        for name in CASES:
            c = load_contract(name, "contract.round2.json")
            j = S.judge(c)
            html = RS.render(c, j["lang"])[0]
            top = html.index('class="qs-sum"')
            self.assertLess(top, html.index('<table class="sc"'))
            widths = [float(w) for w in re.findall(r'class="bar[^"]*" style="width:([0-9.]+)%"', html)]
            rows = [u for u in j["unlock"] if u["touches"]]
            self.assertEqual(len(widths), len(rows))
            self.assertEqual(widths, [round(55.0 * u["touches"] / j["steps_judged"], 1) for u in rows])

    def test_the_held_task_sentence_only_when_a_step_can_start(self):
        c = load_contract("async-processing", "contract.round2.json")
        self.assertNotIn(RS.TEXT["en"]["held_tasks_more"], RS.render(c, "en")[0])
        c = copy.deepcopy(c)
        for o in c["open_items"]:
            if o["id"] == "OPEN-5":
                o["status"] = "resolved"
                o["resolved_by"] = "DEC-1"
        self.assertEqual(S.judge(c)["steps_ready"], 1)
        self.assertIn(RS.TEXT["en"]["held_tasks_more"], RS.render(c, "en")[0])


# ---------------------------------------------------------------------------
# F1. Observation record
# ---------------------------------------------------------------------------

class F1Record(unittest.TestCase):
    def test_the_build_layer_is_not_in_the_hash(self):
        for name in CASES:
            base = canonicalize.contract_hash(load_contract(name, "contract.round2.json"))
            for kind in ("good", "defective"):
                c = observed(name, kind)
                self.assertTrue(c["walk"]["observations"])
                self.assertEqual(canonicalize.contract_hash(c), base)

    def test_the_form_has_a_block_per_check_and_the_record_is_the_filled_form(self):
        for name in CASES:
            c = load_contract(name, "contract.round2.json")
            items, _, _ = C.checks(c, S.lang_of(c))
            form = RO.form(c)
            X = RO.L[S.lang_of(c)]
            self.assertEqual(form.count("[%s " % X["check"]), len(items))
            self.assertIn("%s: %s" % (X["hash"], C.observed_hash(c)), form)
            with open(os.path.join(case_dir(name), load_case(name)["build"]["good"]["form"]), encoding="utf-8") as f:
                filled = f.read()
            rec = RO.record(c, filled)
            self.assertEqual(rec["walk"]["observations"], observed(name)["walk"]["observations"])

    def test_a_form_for_another_version_is_refused(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        form = RO.form(c)
        with self.assertRaises(RO.FormError):
            RO.record(load_contract("tool-lending-ko", "contract.good.json"), form)
        with self.assertRaises(RO.FormError):
            RO.record(c, form.replace("계약 해시: sha256:2", "계약 해시: sha256:3"))

    def test_closed_fields_take_their_words_only(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        form = RO.form(c).replace("보인 것:", "보인 것: 화면을 봤다.", 1).replace(
            "계약 대조 (준수 | 위반):", "계약 대조 (준수 | 위반): 대체로 맞음", 1)
        with self.assertRaises(RO.FormError):
            RO.record(c, form)

    def test_an_empty_seen_field_is_not_an_observation(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        self.assertEqual(RO.record(c, RO.form(c))["walk"]["observations"], [])

    def test_command_line(self):
        path = os.path.join(case_dir("tool-lending-ko"), "contract.round2.json")
        out = subprocess.run([sys.executable, os.path.join(SCRIPTS, "record_observations.py"), "form", path],
                             capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        self.assertTrue(out.stdout.startswith("Uigwe 관찰 기록\n"))


class F1Feelings(unittest.TestCase):
    def test_word_list_in_both_languages(self):
        self.assertEqual(C.feeling_words("봉사자는 만족스러워 보였다."), ["만족"])
        self.assertEqual(C.feeling_words("The relative seemed relieved."), ["relieved"])
        self.assertEqual(C.feeling_words("The page shows the text and a print button."), [])
        self.assertEqual(C.feeling_words("목록에 \"보냄\"만 보인다."), [])


# ---------------------------------------------------------------------------
# F2. Two verdicts and four classes
# ---------------------------------------------------------------------------

class F2Compare(unittest.TestCase):
    def test_expected_tasks_and_findings(self):
        for name in CASES:
            exp = load_case(name)["build"]
            for kind in ("good", "defective"):
                r = C.compare(observed(name, kind))
                with self.subTest(case=name, kind=kind):
                    got = {k: [f.get("observation") or f.get("implementer_decision") for f in v]
                           for k, v in r["findings"].items()}
                    self.assertEqual(got, exp[kind]["findings"])
                    self.assertEqual([{"code": v["code"], "item": v["item"]} for v in r["violations"]],
                                     exp[kind]["violations"])
                    self.assertTrue(r["virtual"])
                    self.assertEqual(r["assumed_released"], exp["assumed_released"])
                    if "tasks" in exp[kind]:
                        self.assertEqual({t["task"]: [t["items"], t["observed"], t["complies"], t["met"], t["checked"]]
                                          for t in r["tasks"]}, exp[kind]["tasks"])

    def test_same_input_same_output(self):
        script = os.path.join(SCRIPTS, "compare_build.py")
        for name in CASES:
            path = os.path.join(case_dir(name), "contract.observed-defective.json")
            for extra in ([], ["--json"]):
                outs = [subprocess.run([sys.executable, script, path] + extra, capture_output=True).stdout
                        for _ in range(2)]
                self.assertEqual(hashlib.sha256(outs[0]).hexdigest(), hashlib.sha256(outs[1]).hexdigest())

    def test_exit_codes(self):
        script = os.path.join(SCRIPTS, "compare_build.py")
        for file_name, code in (("contract.observed.json", 0), ("contract.observed-defective.json", 1),
                                ("contract.round2.json", 2)):
            out = subprocess.run([sys.executable, script, os.path.join(case_dir("tool-lending-ko"), file_name)],
                                 capture_output=True)
            self.assertEqual(out.returncode, code, file_name)

    def test_two_verdicts_are_apart(self):
        r = C.compare(observed("tool-lending-ko", "defective"))
        it = {i["ref"]: i for i in r["items"] if i["task"] == "TASK-2"}
        self.assertEqual((it["ST-10"]["contract"], it["ST-10"]["purpose"]), ("complies", "not_met"))
        self.assertEqual((it["ST-11"]["contract"], it["ST-11"]["purpose"]), ("violates", "not_met"))

    def test_a_task_with_unobserved_checks_is_not_checked_to_the_end(self):
        r = C.compare(observed("tool-lending-ko"))
        t = {x["task"]: x for x in r["tasks"]}
        self.assertFalse(t["TASK-1"]["checked"])
        self.assertTrue(t["TASK-2"]["checked"])
        self.assertIn(C.WORDS["ko"]["task_open"], C.as_text(r))

    def test_the_text_gives_the_trials_and_does_not_widen_them(self):
        text = C.as_text(C.compare(observed("async-processing", "defective")))
        self.assertIn("2 observation(s), 3 trial(s)", text)
        self.assertIn(C.WORDS["en"]["trials_note"], text)

    def test_stale_and_evidence_less_observations_do_not_count(self):
        r = C.compare(observed("tool-lending-ko", "defective"))
        for it in r["items"]:
            self.assertNotIn("OBS-8", it["observations"])
            self.assertNotIn("OBS-2", it["observations"])

    def test_a_corrected_prediction_gives_its_verdicts_again(self):
        r = C.compare(observed("tool-lending-ko", "defective"))
        it = {i["ref"]: i for i in r["items"]}
        self.assertTrue(it["LINE-8"]["rejudged"])
        self.assertFalse(it["LINE-8"]["needs_user"])        # the prediction now rests on an implementation observation
        self.assertIn("LINE-8", r["findings"]["prediction"][0]["rejudge"])

    def test_without_observations(self):
        r = C.compare(load_contract("tool-lending-ko", "contract.round2.json"))
        self.assertEqual(r["observations"], 0)
        self.assertEqual(r["violations"], [])
        self.assertEqual(C.violations(load_contract("tool-lending-ko", "contract.round2.json")), [])


# ---------------------------------------------------------------------------
# F3. Record rules (also reported by check_contract.py)
# ---------------------------------------------------------------------------

class F3Rules(unittest.TestCase):
    name = "tool-lending-ko"

    def good(self):
        return copy.deepcopy(observed(self.name))

    def test_good_records_pass_and_defective_records_show_only_the_planted(self):
        for name in CASES:
            exp = load_case(name)["build"]
            self.assertEqual(codes(observed(name), name), [])
            self.assertEqual(sorted(codes(observed(name, "defective"), name)),
                             sorted((v["code"], v["item"]) for v in exp["defective"]["violations"]))

    def test_without_evidence(self):
        c = self.good()
        obs_of(c, "OBS-1")["evidence"] = []
        self.assertIn(("OBS_WITHOUT_EVIDENCE", "OBS-1"), codes(c, self.name))

    def test_feeling_only_from_a_user_test(self):
        c = self.good()
        obs_of(c, "OBS-1")["note"] += " 주민은 안심했다."
        self.assertIn(("OBS_FEELING_IN_IMPLEMENTATION", "OBS-1"), codes(c, self.name))
        obs_of(c, "OBS-1")["source"] = "user_test"
        self.assertNotIn(("OBS_FEELING_IN_IMPLEMENTATION", "OBS-1"), codes(c, self.name))

    def test_other_version(self):
        c = self.good()
        obs_of(c, "OBS-1")["contract"] = {"version": 5, "hash": c["version"]["previous_hash"]}
        self.assertIn(("OBS_OTHER_VERSION", "OBS-1"), codes(c, self.name))

    def test_a_violation_needs_a_mismatch(self):
        c = self.good()
        obs_of(c, "OBS-2")["contract_result"] = "violates"
        self.assertIn(("OBS_MISMATCH_UNRECORDED", "OBS-2"), codes(c, self.name))

    def test_a_design_gap_recorded_as_an_implementation_fault(self):
        c = self.good()
        obs_of(c, "OBS-2")["purpose_result"] = "not_met"
        self.assertIn(("OBS_DESIGN_GAP_MISRECORDED", "OBS-2"), codes(c, self.name))
        obs_of(c, "OBS-2")["mismatch"] = "MIS-4"
        c["walk"]["mismatches"].append(
            {"id": "MIS-4", "kind": "blank", "cause": "implementation", "severity": "minor", "intent_refs": ["REQ-5"],
             "predictions": [], "basis": "x", "scope": ["TASK-2"], "status": "open", "observations": ["OBS-2"]})
        self.assertIn(("OBS_DESIGN_GAP_MISRECORDED", "OBS-2"), codes(c, self.name))
        c["walk"]["mismatches"][-1].update(cause="design", question="q?", anchor="STEP-14",
                                           importance={"failure_impact": "low", "reach": "low", "change_cost": "low"})
        self.assertEqual(codes(c, self.name), [])

    def test_a_differing_prediction_needs_a_corrected_level(self):
        c = self.good()
        o = obs_of(c, "OBS-5")
        o["prediction_result"] = "differs"
        self.assertIn(("OBS_PREDICTION_NOT_CORRECTED", "OBS-5"), codes(c, self.name))
        o["correction"] = {"evidence_level": "hypothesis", "hypotheses": ["OPEN-6"], "note": "같음"}
        self.assertIn(("OBS_PREDICTION_NOT_CORRECTED", "OBS-5"), codes(c, self.name))
        o["correction"] = {"evidence_level": "implementation", "note": "구현 관찰"}
        self.assertNotIn(("OBS_PREDICTION_NOT_CORRECTED", "OBS-5"), codes(c, self.name))

    def test_a_task_recorded_as_done_with_unobserved_checks(self):
        c = self.good()
        c["walk"]["build"]["tasks_done"].append("TASK-1")
        self.assertIn(("OBS_TASK_DONE_UNOBSERVED", "TASK-1"), codes(c, self.name))

    def test_something_built_outside_the_scope_needs_a_record(self):
        c = self.good()
        c["walk"]["observations"].append(dict(obs_of(c, "OBS-1"), id="OBS-9", check={"kind": "extra",
                                                                                     "target": "DEC-10"}))
        self.assertIn(("OBS_EXTRA_UNRECORDED", "OBS-9"), codes(c, self.name))
        c = self.good()
        c["walk"]["observations"].append(dict(obs_of(c, "OBS-1"), id="OBS-9", check={"kind": "extra",
                                                                                     "target": "STEP-11"}))
        self.assertIn(("OBS_EXTRA_INVALID", "OBS-9"), codes(c, self.name))   # a step in the (assumed) scope

    def test_an_implementer_decision_outside_the_discretion(self):
        c = self.good()
        c["walk"]["build"]["implementer_decisions"].append({"id": "IMPL-2", "text": "연장은 7일로 정했다.",
                                                            "area": "wording"})
        self.assertIn(("OBS_EXTRA_UNRECORDED", "IMPL-2"), codes(c, self.name))
        r = C.compare(c)
        self.assertEqual(r["implementer_decisions"], {"total": 2, "outside": 1})
        self.assertEqual([f.get("implementer_decision") for f in r["findings"]["extra"]], ["IMPL-2"])

    def test_a_line_that_needs_a_user_cannot_be_met_from_the_build(self):
        c = self.good()
        obs_of(c, "OBS-3")["purpose_result"] = "met"                 # LINE-7 rests on an open question
        self.assertIn(("OBS_PURPOSE_NEEDS_USER", "OBS-3"), codes(c, self.name))
        self.assertEqual(next(i for i in C.compare(c)["items"] if i["ref"] == "LINE-7")["purpose"], "unknown")
        c["walk"]["observations"].append(dict(obs_of(c, "OBS-3"), id="OBS-9", source="user_test"))
        self.assertNotIn(("OBS_PURPOSE_NEEDS_USER", "OBS-3"), codes(c, self.name))
        self.assertEqual(next(i for i in C.compare(c)["items"] if i["ref"] == "LINE-7")["purpose"], "met")

    def test_an_assumed_scope_only_for_made_up_material(self):
        c = self.good()
        c["walk"]["build"]["virtual"] = False
        self.assertIn(("OBS_SCOPE_ASSUMED", "build"), codes(c, self.name))

    def test_rules_have_their_own_names(self):
        with open(os.path.join(ROOT, "docs", "contract-format.md"), encoding="utf-8") as f:
            doc = f.read()
        for code in ("OBS_WITHOUT_EVIDENCE", "OBS_FEELING_IN_IMPLEMENTATION", "OBS_OTHER_VERSION",
                     "OBS_MISMATCH_UNRECORDED", "OBS_DESIGN_GAP_MISRECORDED", "OBS_PREDICTION_NOT_CORRECTED",
                     "OBS_TASK_DONE_UNOBSERVED", "OBS_EXTRA_UNRECORDED", "OBS_PURPOSE_NEEDS_USER",
                     "OBS_EXTRA_INVALID", "OBS_SCOPE_ASSUMED"):
            self.assertEqual(doc.count("| `%s` |" % code), 1, code)


# ---------------------------------------------------------------------------
# F4. Page
# ---------------------------------------------------------------------------

class F4Page(unittest.TestCase):
    def test_examples_are_current(self):
        for name, file_name in OBSERVED_PAGES.items():
            tag = file_name.split(".")[1]
            with open(os.path.join(EXAMPLES, "%s.%s.html" % (name, tag)), encoding="utf-8") as f:
                self.assertEqual(f.read(), R.render(load_contract(name, file_name), case_dir(name)))

    def test_only_pages_with_observations_have_the_section(self):
        for name in CASES:
            plain = R.render(load_contract(name, "contract.round2.json"), case_dir(name))
            self.assertNotIn('id="%s"' % RB.SECTION_ID, plain)
            self.assertNotIn(RB.TEXT[S.lang_of(load_contract(name, "contract.round2.json"))]["pred_tag"], plain)
            page = R.render(observed(name), case_dir(name))
            self.assertIn('<section class="figsec" id="build">', page)
            overview = page.split('<nav class="ov"', 1)[1].split('</nav>', 1)[0]
            self.assertIn('href="#build"', overview)

    def test_the_rest_of_the_page_is_unchanged(self):
        for name in CASES:
            plain = R.render(load_contract(name, "contract.round2.json"), case_dir(name))
            page = R.render(observed(name), case_dir(name))
            for sid in ("fig-flow", "fig-structure", "fig-data", "scope", "tasks", "screens"):
                plain_section, built_section = section(plain, sid), section(page, sid)
                if sid == "scope":
                    plain_section = plain_section.split("</section>", 1)[0]
                    built_section = built_section.split("</section>", 1)[0]
                self.assertEqual(plain_section, built_section, (name, sid))

    def test_two_verdicts_side_by_side_and_the_four_classes(self):
        page = R.render(observed("async-processing", "defective"), case_dir("async-processing"))
        sec = section(page, "build")
        T = RB.TEXT["en"]
        self.assertIn("<th>%s</th><th>%s</th>" % (T["cols"][1], T["cols"][2]), sec)
        for cls in C.CLASSES:
            self.assertIn(R.esc(C.WORDS["en"]["back"][cls]), sec)
        self.assertIn(T["diff_h"], sec)
        self.assertIn(T["virtual"], sec)

    def test_no_internal_id_in_the_section_text(self):
        for name in CASES:
            for kind in ("good", "defective"):
                sec = section(R.render(observed(name, kind), case_dir(name)), "build")
                self.assertEqual(ID.findall(visible(sec)), [], (name, kind))

    def test_picture_4_shows_the_observation_first(self):
        page = R.render(observed("tool-lending-ko"), case_dir("tool-lending-ko"))
        fig = section(page, "fig-intent")
        T = RB.TEXT["ko"]
        i = fig.index(R.esc(T["obs_tag"]))
        self.assertLess(i, fig.index(R.esc(T["pred_tag"]), i))
        self.assertIn(R.esc("\"보냄\"만"), fig)

    def test_overview_line_from_the_counts(self):
        page = R.render(observed("tool-lending-ko"), case_dir("tool-lending-ko"))
        nav = page.split('<nav class="ov"', 1)[1].split('</nav>', 1)[0]
        self.assertIn("확인 항목 17개 가운데 5개를 관찰했습니다.", nav)
        self.assertIn("위반 0, 결함 0", nav)

    def test_hashed_script_no_external_request(self):
        for name, file_name in OBSERVED_PAGES.items():
            page = R.render(load_contract(name, file_name), case_dir(name))
            self.assertIn("script-src 'sha256-", page)
            self.assertNotRegex(page, r'(src|href)="(https?:)?//')


# ---------------------------------------------------------------------------
# F5. The loop back to the contract
# ---------------------------------------------------------------------------

class F5Loop(unittest.TestCase):
    def test_a_design_gap_is_asked_in_the_next_round(self):
        for name in CASES:
            c = observed(name, "defective")
            mid = load_case(name)["build"]["defective"]["design_question"]
            pl = Q.plan(c, 30)
            asked = [x["id"] for x in pl["ask"]] + [x["id"] for x in pl.get("later") or []]
            self.assertIn(mid, asked, name)
            units = [u["id"] for u in K.question_units(c)]
            self.assertIn(mid, units)
            out = subprocess.run([sys.executable, os.path.join(SCRIPTS, "next_questions.py"),
                                  os.path.join(case_dir(name), "contract.observed-defective.json")],
                                 capture_output=True, text=True)
            self.assertIn(mid, out.stdout)

    def test_an_implementation_finding_is_not_a_question_and_holds_nothing(self):
        for name in CASES:
            c = observed(name, "defective")
            units = [u["id"] for u in K.question_units(c)]
            for m in c["walk"]["mismatches"]:
                if K.is_build_finding(m):
                    self.assertNotIn(m["id"], units)
            self.assertEqual(S.held_tasks(c), S.held_tasks(load_contract(name, "contract.round2.json")))

    def test_virtual_material_is_marked(self):
        for name in CASES:
            for kind in ("good", "defective"):
                c = observed(name, kind)
                self.assertTrue(c["walk"]["build"]["virtual"])
                with open(os.path.join(case_dir(name), load_case(name)["build"][kind]["form"]), encoding="utf-8") as f:
                    self.assertTrue(f.read())
            self.assertIn("가상" if name.endswith("-ko") else "Made-up", load_case(name)["build"]["note"])


# ---------------------------------------------------------------------------
# F6. What the implementer decided
# ---------------------------------------------------------------------------

class F6Implementer(unittest.TestCase):
    def test_the_list_is_kept_in_the_build_record(self):
        for name in CASES:
            c = observed(name)
            ds = c["walk"]["build"]["implementer_decisions"]
            self.assertEqual(len(ds), 1)
            self.assertIn(ds[0]["area"], C.MAY_AREAS)

    def test_areas_follow_the_handoff(self):
        import build_handoff as B
        self.assertEqual(len(B.T["ko"]["may_not"]), 5)
        self.assertEqual(set(C.MAY_AREAS), {"library", "storage_structure", "communication", "file_layout"})


if __name__ == "__main__":
    unittest.main()
