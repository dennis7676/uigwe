"""Fixed display numbers, where building may start, the hand-off and its check, the page section."""
import copy
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from helpers import ROOT, SCRIPTS, case_dir, case_names, load_case, load_contract, probe_fixture, run

import build_handoff as B  # noqa: E402
import check_handoff as CH  # noqa: E402
import question_round as Q  # noqa: E402
import render_contract as R  # noqa: E402
import start_scope as S  # noqa: E402

ROUND_CASES = ("tool-lending-ko", "async-processing")
ID = re.compile(r"\b[A-Z]+-\d+\b")


def page(name, file_name):
    return R.render(load_contract(name, file_name), case_dir(name))


def section(html, sid):
    start = html.index('id="%s"' % sid)
    end = html.find("<section", start)
    return html[start:end if end > 0 else len(html)]


def visible(html):
    return re.sub(r"<[^>]+>", " ", html)


def settled_copy(name, ids, file_name="contract.round2.json"):
    """A copy of a contract in which the open items `ids` are answered (the steps they hold are free of them)."""
    c = copy.deepcopy(load_contract(name, file_name))
    for o in c["open_items"]:
        if o["id"] in ids:
            o["status"] = "resolved"
            o["resolved_by"] = "DEC-1"
    return c


class E0Numbers(unittest.TestCase):
    def test_same_item_same_number_in_both_rounds(self):
        for name in ROUND_CASES:
            a = Q.display_numbers(load_contract(name, "contract.good.json"))
            b = Q.display_numbers(load_contract(name, "contract.round2.json"))
            for space in a:
                with self.subTest(case=name, space=space):
                    for oid, n in a[space].items():
                        if oid in b[space]:
                            self.assertEqual(b[space][oid], n, oid)

    def test_list_question_keeps_number_8_on_both_pages(self):
        q = "봉사자가 가진 안전 교육 명단을 서비스에 어떻게 넣나요?"
        for file_name in ("contract.good.json", "contract.round2.json"):
            with self.subTest(contract=file_name):
                html = section(page("tool-lending-ko", file_name), "questions")
                cards = dict((n, body) for n, body in re.findall(r'<div class="q" id="q(\d+)"><h3>\d+\. ([^<]*)</h3>',
                                                                   html))
                self.assertEqual(cards.get("8"), q)

    def test_closed_numbers_are_not_used_again_and_new_items_take_the_next(self):
        nums = Q.display_numbers(load_contract("tool-lending-ko", "contract.round2.json"))["question"]
        self.assertEqual(nums["OPEN-1"], 1)          # closed in round 1, keeps its number
        self.assertEqual(nums["OPEN-9"], 9)          # new in round 2
        self.assertEqual(len(set(nums.values())), len(nums))

    def test_explicit_number_wins_and_duplicates_are_reported(self):
        c = copy.deepcopy(load_contract("tool-lending-ko", "contract.round2.json"))
        c["open_items"][8]["display_number"] = 20
        self.assertEqual(Q.display_numbers(c)["question"]["OPEN-9"], 20)
        self.assertEqual(run(c, "tool-lending-ko")["violations"], [])
        c["open_items"][1]["display_number"] = 2
        c["open_items"][8]["display_number"] = 2
        codes = [(v["code"], v["item"]) for v in run(c, "tool-lending-ko")["violations"]]
        self.assertIn(("DISPLAY_NUMBER_DUPLICATE", "OPEN-9"), codes)


class E1Verdicts(unittest.TestCase):
    def test_expected_verdicts(self):
        for name in ROUND_CASES:
            exp = load_case(name)["start_scope"]
            for file_name in ("contract.good.json", "contract.round2.json"):
                with self.subTest(case=name, contract=file_name):
                    want = exp[file_name]
                    j = S.judge(load_contract(name, file_name))
                    self.assertEqual({s["id"]: s["verdict"] for s in j["steps"]}, want["steps"])
                    self.assertEqual(j["held_tasks"], want["held_tasks"])
                    self.assertEqual(j["steps_ready"], want["ready"])
                    self.assertEqual(j["steps_judged"], want["judged"])
                    by = {s["id"]: s for s in j["steps"]}
                    for sid, ids in want["holding"].items():
                        got = [r["id"] for r in by[sid]["reasons"] if r["level"] == "answer"]
                        self.assertEqual(sorted(got), sorted(ids), sid)

    def test_held_tasks_are_the_checker_list(self):
        for name in case_names():
            for file_name in sorted(load_case(name)["contracts"]):
                c = load_contract(name, file_name)
                res = run(c, name)
                w = (res.get("summary") or {}).get("walk")
                if not w:
                    continue
                with self.subTest(case=name, contract=file_name):
                    self.assertEqual(S.judge(c)["held_tasks"], w["held_tasks"])

    def test_independent_steps_of_a_held_task_can_start(self):
        # In the eval contracts every step now has a reason of its own; a step of a held task that nothing
        # holds is shown on a copy where the steps before it and its own blanks are settled.
        j = S.judge(settled_copy("async-processing", ("OPEN-5", "OPEN-6")))
        t = [x for x in j["tasks"] if x["id"] == "TASK-1"][0]
        self.assertTrue(t["held"])
        self.assertEqual(t["steps_ready"], ["STEP-1", "STEP-2"])
        by = {s["id"]: s for s in j["steps"]}
        self.assertEqual(by["STEP-2"]["reasons"], [])

    def test_a_proposal_waiting_on_a_blocking_question_is_held_with_it(self):
        j = S.judge(load_contract("tool-lending-ko", "contract.good.json"))
        by = {s["id"]: s for s in j["steps"]}
        for sid, dec in (("STEP-10", "DEC-11"), ("STEP-11", "DEC-10")):
            r = [x for x in by[sid]["reasons"] if x["id"] == dec][0]
            self.assertEqual((r["level"], r["waits_on"]), ("answer", "OPEN-5"))
            self.assertEqual(by[sid]["verdict"], "answer")

    def test_every_reason_carries_its_display_number(self):
        for name in ROUND_CASES:
            c = load_contract(name, "contract.round2.json")
            nums = Q.display_numbers(c)
            for s in S.judge(c)["steps"]:
                for r in s["reasons"]:
                    if r["kind"] in ("blank", "step"):
                        continue    # a blank no question asks and an earlier step have no card and no number
                    space = {"question": "question", "proposal": "proposal", "hypothesis": "hypothesis"}[r["kind"]]
                    if r["kind"] != "question":
                        self.assertEqual(r["number"], nums[space][r["id"]])
                    self.assertIsInstance(r["number"], int)

    def test_same_contract_same_output(self):
        script = os.path.join(SCRIPTS, "start_scope.py")
        for name in ROUND_CASES:
            path = os.path.join(case_dir(name), "contract.round2.json")
            for extra in ([], ["--json"]):
                outs = [subprocess.run([sys.executable, script, path] + extra, stdout=subprocess.PIPE, cwd=ROOT).stdout
                        for _ in range(2)]
                self.assertEqual(hashlib.sha256(outs[0]).hexdigest(), hashlib.sha256(outs[1]).hexdigest())

    def test_runs_on_every_contract(self):
        for name in case_names():
            for file_name in sorted(load_case(name)["contracts"]):
                with self.subTest(case=name, contract=file_name):
                    j = S.scope(load_contract(name, file_name))
                    self.assertEqual(sum(j["verdicts"].values()), j["steps_judged"])


class E2Scope(unittest.TestCase):
    def test_scope_and_left_out_cover_every_step(self):
        for name in ROUND_CASES:
            j = S.scope(load_contract(name, "contract.round2.json"))
            scoped = [st["step"] for t in j["scope"] for st in t["steps"]]
            left = [e["step"] for e in j["excluded"]]
            self.assertEqual(sorted(scoped), sorted(j["ready_steps"]))
            judged = [s["id"] for s in j["steps"] if not s["outside"]]
            self.assertEqual(sorted(scoped + left), sorted(judged))
            for e in j["excluded"]:
                self.assertTrue(e["reasons"], e["step"])

    def test_verification_items_have_a_basis(self):
        for name in ROUND_CASES:
            j = S.scope(load_contract(name, "contract.round2.json"))
            kinds = set()
            for t in j["scope"]:
                for chk in t["verification"]:
                    kinds.add(chk["kind"])
                    self.assertIn("basis", chk)
                    self.assertIn("evidence", chk)
                    self.assertIsInstance(chk["now"], bool)
            self.assertEqual(kinds, {"done", "failure", "experience"})

    def test_held_task_checks_wait(self):
        j = S.scope(load_contract("tool-lending-ko", "contract.round2.json"))
        t = [x for x in j["scope"] if x["task"] == "TASK-1"][0]
        self.assertFalse(t["whole"])
        self.assertTrue(all(not c["now"] for c in t["verification"] if c["kind"] == "done"))


class E3Handoff(unittest.TestCase):
    def test_same_contract_same_files(self):
        script = os.path.join(SCRIPTS, "build_handoff.py")
        for name in ROUND_CASES:
            with tempfile.TemporaryDirectory() as d:
                fixture = probe_fixture(name, os.path.join(d, "case"))
                digests = []
                for index in range(2):
                    target = os.path.join(d, str(index))
                    subprocess.run([sys.executable, script, fixture, "-o", target], stdout=subprocess.PIPE, cwd=ROOT, check=True)
                    row = []
                    for f in ("handoff.json", "handoff.md"):
                        with open(os.path.join(target, f), "rb") as fh:
                            row.append(hashlib.sha256(fh.read()).hexdigest())
                    digests.append(row)
            self.assertEqual(digests[0], digests[1])

    def test_examples_are_current(self):
        for name in ROUND_CASES:
            h = B.build(load_contract(name, "contract.round2.json"))
            with open(os.path.join(ROOT, "examples", name + ".handoff.md"), encoding="utf-8") as f:
                self.assertEqual(f.read(), B.to_markdown(h))
            with open(os.path.join(ROOT, "examples", name + ".handoff.json"), encoding="utf-8") as f:
                self.assertEqual(f.read(), B.dumps(h))

    def test_markdown_has_rules_first_form_last_and_no_ids_in_the_text(self):
        for name in ROUND_CASES:
            md = B.to_markdown(B.build(load_contract(name, "contract.round2.json")))
            heads = re.findall(r"^## (.+)$", md, flags=re.M)
            L = B.T[load_case(name)["language"] if load_case(name).get("language") in B.T else "en"]
            self.assertEqual(heads[0], L["rules_h"])
            self.assertEqual(heads[-3:], [L["return_h"], L["chosen_h"], L["ids_h"]])
            body = md.split("## " + L["ids_h"])[0]
            self.assertEqual(ID.findall(body.replace(load_contract(name, "contract.round2.json")["project"]["name"],
                                                     "")), [])
            self.assertIn(L["verify_note"], md)
            for p in load_contract(name, "contract.round2.json")["decisions"]:
                if p["status"] == "proposed":
                    self.assertNotIn("**%s**" % B.clean(p["title"]), md)


class E4CheckHandoff(unittest.TestCase):
    def test_fresh_handoffs_pass(self):
        for name in ROUND_CASES:
            c = load_contract(name, "contract.round2.json")
            h = B.build(c)
            with self.subTest(case=name):
                self.assertEqual(CH.check(h, c, B.to_markdown(h))["violations"], [])

    def test_round_one_contracts_show_the_blanks_round_two_asks(self):
        # The round-1 contracts were written before the blank kinds. Their fresh hand-offs report only
        # blanks no question asks (HIDDEN_DECISION); round 2 (contract.round2.json) registers them as questions.
        for name in ROUND_CASES:
            c = load_contract(name, "contract.good.json")
            h = B.build(c)
            got = CH.check(h, c, B.to_markdown(h))["violations"]
            with self.subTest(case=name):
                self.assertTrue(got)
                self.assertEqual({v["code"] for v in got}, {"HIDDEN_DECISION"})

    def test_planted_defects_only(self):
        for name in ROUND_CASES:
            for file_name, spec in load_case(name)["handoff"].items():
                with open(os.path.join(case_dir(name), file_name), encoding="utf-8") as f:
                    h = json.load(f)
                res = CH.check(h, load_contract(name, spec["contract"]))
                found = sorted((v["code"], v["item"], v.get("field")) for v in res["violations"])
                with self.subTest(case=name):
                    for d in spec["planted_defects"]:
                        self.assertTrue([k for k in found if k[0] == d["code"] and k[1] == d["item"]
                                         and ("field" not in d or k[2] == d["field"])], (d, found))
                    self.assertEqual(len(found), len(spec["planted_defects"]), found)

    def test_blank_in_the_contract_is_a_hidden_decision(self):
        c = copy.deepcopy(load_contract("async-processing", "contract.round2.json"))
        for it in c["picture"]["structure"]["backend"]:
            if it["id"] == "PART-12":
                it["retention"] = {"text": "undecided", "refs": []}
        for mv in c["picture"]["data_flows"]:
            if mv["id"] == "MOVE-1":
                mv["refs"].append("TR-1")
        h = B.build(c)
        codes = [(v["code"], v["item"], v.get("field")) for v in CH.check(h, c)["violations"]]
        self.assertIn(("HIDDEN_DECISION", "STEP-2", "retention"), codes)

    def test_an_independent_step_left_out_on_a_copy(self):
        # No step of the round-2 contracts can be built now; with question 5 answered "Has a card photo" can.
        c = settled_copy("async-processing", ("OPEN-5",))
        h = B.build(c)
        self.assertEqual(CH.check(h, c)["violations"], [])
        for tk in h["scope"]:
            tk["steps"] = [st for st in tk["steps"] if st["step"] != "STEP-1"]
        h["excluded"].insert(0, {"step": "STEP-1", "label": "Has a card photo", "task": "TASK-1", "verdict": "answer",
                                 "held": True, "reasons": []})
        codes = [(v["code"], v["item"], v.get("field")) for v in CH.check(h, c)["violations"]]
        self.assertEqual(codes, [("INDEPENDENT_HELD", "STEP-1", "verdict")])

    def test_a_settled_part_left_empty_by_the_handoff_on_a_copy(self):
        c = settled_copy("async-processing", ("OPEN-5",))
        h = B.build(c)
        st = [x for tk in h["scope"] for x in tk["steps"] if x["step"] == "STEP-1"][0]
        for part in st["parts"]:
            if part["kind"] == "empty" and part["what"] == "Rules":
                part["text"] = "not decided"
        codes = [(v["code"], v["item"], v.get("field")) for v in CH.check(h, c)["violations"]]
        self.assertEqual(codes, [("HIDDEN_DECISION", "STEP-1", "empty")])

    def test_an_id_in_the_text_is_reported(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        h = B.build(c)
        md = B.to_markdown(h).replace("## 구현자 규칙", "## 구현자 규칙\n\nDEC-4 참고")
        self.assertIn("HANDOFF_HAS_ID", [v["code"] for v in CH.check(h, c, md)["violations"]])

    def test_command_line_exit_codes(self):
        script = os.path.join(SCRIPTS, "check_handoff.py")
        for name in ROUND_CASES:
            bad = subprocess.run([sys.executable, script, os.path.join(case_dir(name), "handoff.defective.json"),
                                  os.path.join(case_dir(name), "contract.round2.json")], stdout=subprocess.PIPE, cwd=ROOT)
            good = subprocess.run([sys.executable, script, os.path.join(ROOT, "examples", name + ".handoff.json"),
                                   os.path.join(case_dir(name), "contract.round2.json"), "--md",
                                   os.path.join(ROOT, "examples", name + ".handoff.md")], stdout=subprocess.PIPE, cwd=ROOT)
            self.assertEqual((bad.returncode, good.returncode), (1, 0))


class E5Page(unittest.TestCase):
    def test_section_counts_and_overview_line(self):
        for name in ROUND_CASES:
            for file_name in ("contract.good.json", "contract.round2.json"):
                c = load_contract(name, file_name)
                html = page(name, file_name)
                j = S.judge(c)
                sec = html.split('id="tasks"', 1)[1].split('id="fig-structure"', 1)[0]
                with self.subTest(case=name, contract=file_name):
                    self.assertIn(j["sentence"], visible(section(html, "overview")))
                    self.assertEqual(set(re.findall(r'<tr data-step="([^"]+)"', sec)), {s["id"] for s in j["steps"]})
                    for step in j["steps"]:
                        rows = re.findall(r'<tr data-step="%s"[^>]*>(.*?)</tr>' % step["id"], sec)
                        for row in rows:
                            self.assertIn('class="v %s"' % (step["verdict"] or "out"), row)
                    self.assertEqual(ID.findall(visible(sec)), [])

    def test_tags_link_to_the_cards(self):
        html = page("tool-lending-ko", "contract.round2.json")
        sec = html.split('id="tasks"', 1)[1].split('id="fig-structure"', 1)[0]
        for href in set(re.findall(r'href="#([qph]\d+)"', sec)):
            self.assertIn('id="%s"' % href, html)

    def test_narrow_screens_get_cards_not_a_wide_table(self):
        self.assertIn("@media (max-width:800px){table.sc", R.render_scope.CSS)

    def test_hashed_script_no_external_request(self):
        html = page("async-processing", "contract.round2.json")
        self.assertIn("script-src 'sha256-", html)
        self.assertNotRegex(html, r'(src|href)="https?:')


class E6Release(unittest.TestCase):
    def test_an_answer_leaves_the_reasons(self):
        for name in ROUND_CASES:
            a = {s["id"]: s for s in S.judge(load_contract(name, "contract.good.json"))["steps"]}
            b = {s["id"]: s for s in S.judge(load_contract(name, "contract.round2.json"))["steps"]}
            for ans in load_case(name)["start_scope"]["answered"]:
                with self.subTest(case=name, step=ans["step"]):
                    self.assertIn(ans["by"], [r["id"] for r in a[ans["step"]]["reasons"]])
                    self.assertNotIn(ans["by"], [r["id"] for r in b[ans["step"]]["reasons"]])

    def test_an_answer_releases_a_held_step(self):
        for name in ROUND_CASES:
            for rel in load_case(name)["start_scope"]["released"]:
                a = {s["id"]: s for s in S.judge(load_contract(name, "contract.good.json"))["steps"]}
                b = {s["id"]: s for s in S.judge(load_contract(name, "contract.round2.json"))["steps"]}
                with self.subTest(case=name, step=rel["step"]):
                    self.assertEqual(a[rel["step"]]["verdict"], rel["round1"])
                    self.assertEqual(b[rel["step"]]["verdict"], rel["round2"])
                    self.assertTrue(a[rel["step"]]["held"])
                    self.assertFalse(b[rel["step"]]["held"])
                    self.assertIn(rel["by"], [r["id"] for r in a[rel["step"]]["reasons"]])
                    self.assertNotIn(rel["by"], [r["id"] for r in b[rel["step"]]["reasons"]])

    def test_probe_exists_and_asks_for_hidden_decisions(self):
        with open(os.path.join(ROOT, "evals", "implementer-probe.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("스스로 정해야 하는 결정을 모두 적어라", text)


def step_of(j, sid):
    return [s for s in j["steps"] if s["id"] == sid][0]


class X1EarlierSteps(unittest.TestCase):
    def test_a_step_with_nothing_of_its_own_waits_for_a_held_earlier_step(self):
        j = S.judge(settled_copy("async-processing", ("OPEN-6",)))
        s = step_of(j, "STEP-2")
        self.assertEqual((s["own"], s["verdict"], s["held"]), ("ready", "after", False))
        self.assertEqual([(r["kind"], r["id"], r["via"]) for r in s["reasons"]], [("step", "STEP-1", ["flow"])])
        self.assertEqual(j["verdicts"]["after"], 1)
        self.assertIn(S.WORDS["en"]["after"], S.as_text(j))

    def test_waiting_follows_the_chain(self):
        j = S.judge(settled_copy("async-processing", ("OPEN-5",)))
        self.assertEqual(step_of(j, "STEP-1")["verdict"], "ready")
        j = S.judge(settled_copy("async-processing", ("OPEN-6",)))
        self.assertEqual(step_of(j, "STEP-1")["verdict"], "answer")
        self.assertEqual(step_of(j, "STEP-2")["verdict"], "after")

    def test_inputs_are_lines_screens_and_stores(self):
        j = S.judge(load_contract("async-processing", "contract.round2.json"))
        ins = {s["id"]: dict(s["inputs"]) for s in j["steps"] if not s["outside"]}
        # F0: the open page switches to the edit screen of the later step "Correct the text"; a later step is
        # never an earlier step, so only the line from "Recognize the text" counts.
        self.assertEqual(ins["STEP-4"], {"STEP-3": ["flow"]})
        self.assertEqual(ins["STEP-10"]["STEP-3"], ["store"])        # the shared page reads the recognized text
        self.assertEqual(ins["STEP-5"], {"STEP-3": ["store"], "STEP-4": ["flow"]})   # the normal path wins
        self.assertEqual(ins["STEP-1"], {})

    def test_a_step_outside_the_service_is_looked_through(self):
        j = S.judge(load_contract("tool-lending-ko", "contract.round2.json"))
        self.assertEqual(dict(step_of(j, "STEP-9")["inputs"]), {"STEP-7": ["flow"]})
        self.assertEqual(step_of(j, "STEP-2")["inputs"], [])         # a line back (return) is not an input

    def test_no_step_can_start_and_the_documents_say_so(self):
        for name in ROUND_CASES:
            c = load_contract(name, "contract.round2.json")
            j = S.judge(c)
            self.assertEqual(j["steps_ready"], 0)
            L = B.T[j["lang"]]
            md = B.to_markdown(B.build(c))
            scope = md.split("## " + L["scope_h"])[1].split("\n## ")[0]
            self.assertIn(L["scope_none"], scope)
            self.assertIn(j["unlock_sentence"], scope)
            sec = visible(section(page(name, "contract.round2.json"), "scope"))
            self.assertIn(j["sentence"], sec)
            self.assertIn(R.html.escape(j["unlock_sentence"], quote=False), sec)
        self.assertIn("지금 착수할 수 있는 단계가 없습니다",
                      S.judge(load_contract("tool-lending-ko", "contract.round2.json"))["sentence"])


class X2BlankKinds(unittest.TestCase):
    def kinds(self, c, sid):
        return {(b["kind"], b["status"]) for b in step_of(S.judge(c), sid)["blanks"]}

    def test_a_branch_needs_what_decides_it(self):
        c = copy.deepcopy(load_contract("tool-lending-ko", "contract.round2.json"))
        self.assertIn(("criterion", "registered"), self.kinds(c, "STEP-11"))
        self.assertIn(("criterion", "settled"), self.kinds(c, "STEP-6"))        # the volunteer decides
        for st in c["picture"]["service_flow"]["steps"]:
            if st["id"] == "STEP-11":
                del st["criterion"]
        self.assertIn(("criterion", "blank"), self.kinds(c, "STEP-11"))
        h = B.build(c)
        codes = [(v["code"], v["item"], v.get("field")) for v in CH.check(h, c)["violations"]]
        self.assertIn(("HIDDEN_DECISION", "STEP-11", "criterion"), codes)

    def test_an_end_needs_how_the_user_learns_it(self):
        c = copy.deepcopy(load_contract("tool-lending-ko", "contract.round2.json"))
        self.assertIn(("result", "registered"), self.kinds(c, "STEP-14"))       # the extension screen, a proposal
        self.assertIn(("result", "registered"), self.kinds(c, "STEP-9"))        # asked by question 13
        for st in c["picture"]["service_flow"]["steps"]:
            if st["id"] == "STEP-9":
                del st["notify"]
        self.assertIn(("result", "blank"), self.kinds(c, "STEP-9"))
        self.assertIn(("result", "settled"), self.kinds(load_contract("async-processing", "contract.round2.json"),
                                                     "STEP-10"))

    def test_a_line_in_on_a_proposal_is_a_blank_of_the_way_in(self):
        b = [x for x in step_of(S.judge(load_contract("tool-lending-ko", "contract.round2.json")), "STEP-11")["blanks"]
             if x["kind"] == "entry"]
        self.assertEqual([(x["edge"], x["status"], x["refs"]) for x in b], [("FLOW-11", "registered", ["DEC-10"])])

    def test_none_is_told_apart_from_not_decided(self):
        c = settled_copy("async-processing", ("OPEN-5", "OPEN-6"))
        st = [x for x in c["picture"]["service_flow"]["steps"] if x["id"] == "STEP-2"][0]
        st["empty"] = {"notices": ["DEC-1"]}
        ix = S.Index(c)
        j = S.judge(c)
        d = S.step_detail(ix, step_of(j, "STEP-2"), "en")
        self.assertEqual(d["empty"]["notices"]["text"], S.WORDS["en"]["none_set"])
        self.assertIn("What the user is told: decided: none", "\n".join(B.step_md(d, "en")))
        del st["empty"]
        j = S.judge(c)
        r = [x for x in step_of(j, "STEP-2")["reasons"] if x["kind"] == "blank"]
        self.assertEqual([(x["text"], x["level"]) for x in r], [("What the user is told", "answer")])
        codes = [(v["code"], v["item"], v.get("field")) for v in CH.check(B.build(c), c)["violations"]]
        self.assertIn(("HIDDEN_DECISION", "STEP-2", "empty"), codes)

    def test_retention_of_a_store_the_step_reads(self):
        b = [x for x in step_of(S.judge(load_contract("async-processing", "contract.round2.json")), "STEP-10")["blanks"]
             if x["kind"] == "retention"]
        self.assertEqual([(x["store"], x["use"], x["status"], x["refs"]) for x in b],
                         [("PART-13", "read", "registered", ["OPEN-4"])])
        r = [x["id"] for x in step_of(S.judge(load_contract("async-processing", "contract.round2.json")),
                                      "STEP-10")["reasons"]]
        self.assertIn("OPEN-4", r)

    def test_the_new_questions_take_the_next_numbers(self):
        for name, first, last in (("tool-lending-ko", 10, 14), ("async-processing", 5, 9)):
            c = load_contract(name, "contract.round2.json")
            nums = Q.display_numbers(c)["question"]
            new = [o["id"] for o in c["open_items"] if nums[o["id"]] >= first]
            self.assertEqual([nums[x] for x in new], list(range(first, last + 1)))
            self.assertEqual(run(c, name)["violations"], [])
            old = Q.display_numbers(load_contract(name, "contract.good.json"))["question"]
            self.assertTrue(all(nums[k] == v for k, v in old.items()))

    def test_skill_asks_the_agent_to_register_these_blanks(self):
        with open(os.path.join(ROOT, "docs", "procedure.md"), encoding="utf-8") as f:
            text = f.read()
        for word in ("criterion", "notify", "empty"):
            self.assertIn("`%s`" % word, text)


class X3Discretion(unittest.TestCase):
    def test_handoff_says_what_the_implementer_may_and_may_not_decide(self):
        for name in ROUND_CASES:
            h = B.build(load_contract(name, "contract.round2.json"))
            L = B.T[h["lang"]]
            md = B.to_markdown(h)
            self.assertIn("## " + L["may_h"], md)
            for x in L["may_not"]:
                self.assertIn("- " + x, md)
            self.assertIn("## " + L["chosen_h"], md)
            self.assertEqual(h["discretion"]["may_not"], L["may_not"])
            self.assertEqual(h["discretion"]["form"][1].split(": ")[1], str(h["contract"]["version"]))

    def test_probe_leaves_out_what_the_implementer_may_decide(self):
        with open(os.path.join(ROOT, "evals", "implementer-probe.md"), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("\"구현자가 정해도 되는 것\"에 드는 항목은 적지 않습니다", text)

    def test_probe_results_are_classified(self):
        causes = {"앞 단계 의존", "빈칸 종류", "재량 범위", "문서 정합성", "그 밖"}
        handled = {"범위에서 빠짐", "질문으로 등록됨", "재량 범위로 문서에 적힘", "본문 수정", "처리하지 못함"}
        total = 0
        for name, n in (("tool-lending-ko", 16), ("async-processing", 29)):
            with open(os.path.join(ROOT, "evals", "probe-results", name + ".md"), encoding="utf-8") as f:
                rows = [ln.split("|")[1:-1] for ln in f.read().split("\n") if re.match(r"^\| \d+ \|", ln)]
            with self.subTest(case=name):
                self.assertEqual(len(rows), n)
                for r in rows:
                    self.assertIn(r[3].strip(), causes, r)
                    self.assertIn(r[4].strip(), handled, r)
            total += len(rows)
        self.assertEqual(total, 45)


class X4Counts(unittest.TestCase):
    def test_every_step_is_written_once(self):
        for name in ROUND_CASES:
            c = load_contract(name, "contract.round2.json")
            h = B.build(c)
            md = B.to_markdown(h)
            n = len(c["picture"]["service_flow"]["steps"])
            self.assertEqual(CH.md_steps(md, h["lang"]), n)
            self.assertEqual(h["steps_total"], n)
        md = B.to_markdown(B.build(load_contract("tool-lending-ko", "contract.round2.json")))
        self.assertIn("- 단계 \"공구 받으러 옴\": 서비스 밖, 만들지 않음.", md)
        self.assertIn("서비스 안 12단계와 서비스 밖 1단계, 모두 13단계", md)

    def test_a_dropped_step_is_reported(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        h = B.build(c)
        md = B.to_markdown(h).replace("- 단계 \"공구 받으러 옴\": 서비스 밖, 만들지 않음.\n", "")
        codes = [(v["code"], v["item"]) for v in CH.check(h, c, md)["violations"]]
        self.assertEqual(codes, [("HANDOFF_COUNT_MISMATCH", "markdown")])

    def test_work_of_an_earlier_step_is_not_this_steps_storage(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        ix = S.Index(c)
        d = S.step_detail(ix, step_of(S.judge(c), "STEP-12"), "ko")
        self.assertEqual(d["storage"], [])
        self.assertEqual([(x["item"], x["steps"]) for x in d["others_work"]], [("PART-19", ["STEP-7", "STEP-10"])])
        self.assertIn("결과 문자 발송 (단계 \"승인 문자 발송\", \"거절 사유 문자 발송\"의 일. 이 단계에서 만들지 않음)",
                      "\n".join(B.step_md(d, "ko")))


class X5Unlock(unittest.TestCase):
    def test_counts_come_from_answering_one_question(self):
        c = load_contract("async-processing", "contract.round2.json")
        j = S.judge(c)
        best = j["unlock"][0]
        self.assertEqual((best["question"], best["number"], best["releases"], best["steps_released"]),
                         ("OPEN-5", 5, 1, ["STEP-1"]))
        self.assertEqual(best["touches"], 10)
        after = S.judge(settled_copy("async-processing", ("OPEN-5",)))
        self.assertEqual(after["ready_steps"], best["steps_released"])
        self.assertEqual(j["unlock_sentence"], "Answering question 5 lets 1 step be built now. The question touches "
                                               "10 steps.")

    def test_no_single_answer_and_the_sentence_is_computed(self):
        j = S.judge(load_contract("tool-lending-ko", "contract.round2.json"))
        self.assertTrue(all(r["releases"] == 0 for r in j["unlock"]))
        top = j["unlock"][0]
        self.assertEqual(j["unlock_sentence"], S.WORDS["ko"]["unlock_zero"].format(n=top["number"], m=top["touches"]))
        self.assertEqual(top["touches"], max(r["touches"] for r in j["unlock"]))

    def test_glance_and_page_carry_the_sentence(self):
        for name in ROUND_CASES:
            c = load_contract(name, "contract.round2.json")
            j = S.judge(c)
            L = B.T[j["lang"]]
            md = B.to_markdown(B.build(c))
            glance = md.split("## " + L["glance_h"])[1].split("\n## ")[0]
            self.assertIn(j["unlock_sentence"], glance)

    def test_question_order_is_unchanged(self):
        for name in ROUND_CASES:
            c = load_contract(name, "contract.round2.json")
            self.assertEqual([x["id"] for x in Q.plan(c)["ask"]], load_case(name)["rounds"]["round2"]["ask"])



if __name__ == "__main__":
    unittest.main()
