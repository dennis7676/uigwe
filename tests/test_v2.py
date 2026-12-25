"""Three defects a review found. The order of the step list does not move a
store dependency between the paths of two roles, and inputs that wait on each other are judged explicitly; the
severity examples agree with the core definition; every consumer of picture 1 shows every role's normal path."""
import copy
import glob
import json
import os
import re
import unittest

from helpers import ROOT, check_contract

import render_architecture
import render_briefing
import render_contract
import render_executive
import start_scope

EXAMPLE_DIR = os.path.join(ROOT, "examples", "pet-vaccination-ko")
EXAMPLE = os.path.join(EXAMPLE_DIR, "contract.json")
CLINIC = ["STEP-1", "STEP-2", "STEP-3"]
OWNER = ["STEP-4", "STEP-5", "STEP-6", "STEP-7"]


def example():
    with open(EXAMPLE, encoding="utf-8") as f:
        return json.load(f)


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def with_clinic_question(c):
    """A core question on the clinic's first step, the step that makes the vaccination record."""
    q = copy.deepcopy(c["open_items"][0])
    q.update(id="OPEN-3", question="병원 직원은 접종 기록 화면에 어떻게 들어갑니까?", anchor="STEP-1", affects=["REQ-1"],
             options=["병원 비밀번호를 입력합니다", "직원 계정으로 로그인합니다"],
             option_effects=["공용 비밀번호로 접근합니다.", "직원마다 계정으로 접근합니다."],
             recommendation="공용 비밀번호를 먼저 제안합니다.",
             start_impact={"level": "core", "reason": "직원이 들어오는 인증 화면과 접근 구조를 결정합니다."})
    q.pop("probe_sources", None)
    c["open_items"].append(q)
    return c


def owner_first(c):
    d = copy.deepcopy(c)
    steps = d["picture"]["service_flow"]["steps"]
    d["picture"]["service_flow"]["steps"] = steps[3:] + steps[:3]
    return d


def signature(c):
    """What the judgment says about every step and task, without the display numbers and list order."""
    j = start_scope.judge(c)
    steps = {s["id"]: (s["verdict"], s["held"], sorted((r["kind"], r["id"], r["level"]) for r in s["reasons"]),
                       sorted((f, tuple(sorted(v))) for f, v in s["inputs"])) for s in j["steps"]}
    tasks = {t["id"]: (t["verdict"], sorted(t["steps_ready"]), sorted(t["steps_held"])) for t in j["tasks"]}
    return steps, tasks, j["input_cycles"], sorted(j["ready_steps"]), sorted(j["held_steps"])


def inputs(c, sid):
    return dict((f, v) for f, v in next(s for s in start_scope.judge(c)["steps"] if s["id"] == sid)["inputs"])


class StoreDependencyIgnoresListOrder(unittest.TestCase):
    """A store one role makes and another reads stays an input whatever the order of the step list."""

    def test_review_counterexample_is_after_in_both_orders(self):
        c = with_clinic_question(example())
        for d in (c, owner_first(c)):
            self.assertEqual(check_contract.check(d, EXAMPLE_DIR)["exit_code"], 0)
            verdicts = {s["id"]: s["verdict"] for s in start_scope.judge(d)["steps"]}
            self.assertEqual(verdicts["STEP-1"], "answer")
            self.assertEqual(verdicts["STEP-4"], "after")
            self.assertEqual(inputs(d, "STEP-4"), {"STEP-1": ["store"]})

    def test_moving_the_paths_keeps_the_judgment(self):
        for c in (example(), with_clinic_question(example())):
            self.assertEqual(signature(owner_first(c)), signature(c))

    def test_reordered_lists_keep_the_judgment_of_every_contract(self):
        files = sorted(glob.glob(os.path.join(ROOT, "evals", "cases", "*", "contract*.json"))) + [EXAMPLE]
        checked = 0
        for path in files:
            with open(path, encoding="utf-8") as f:
                c = json.load(f)
            if not (c.get("picture") or {}).get("service_flow"):
                continue
            base = signature(c)
            d = copy.deepcopy(c)
            flow = d["picture"]["service_flow"]
            for key in ("steps", "edges", "lanes"):
                flow[key] = flow[key][::-1]
            d["picture"]["data_flows"] = (d["picture"].get("data_flows") or [])[::-1]
            self.assertEqual(signature(d), base, path)
            checked += 1
        self.assertGreater(checked, 20)

    def test_a_later_writer_on_the_same_path_is_still_not_an_input(self):
        # STEP-3 uses the screen of STEP-1 and STEP-5 reads the record STEP-1 makes; no step waits on a later one
        c = example()
        self.assertEqual(inputs(c, "STEP-1"), {})
        self.assertEqual(inputs(c, "STEP-5"), {"STEP-4": ["flow"], "STEP-1": ["store"]})

    def test_existing_contracts_have_no_cycle(self):
        for path in sorted(glob.glob(os.path.join(ROOT, "evals", "cases", "*", "contract*.json"))) + [EXAMPLE]:
            with open(path, encoding="utf-8") as f:
                self.assertEqual(start_scope.judge(json.load(f))["input_cycles"], [], path)


def with_cycle(c):
    """The owner's step writes a store the clinic's first step reads: the two paths take each other's output."""
    pic = c["picture"]
    pic["structure"]["backend"].append({"id": "PART-9", "label": "보호자 연락처 확인", "status": "decided", "kind": "store",
                                        "refs": ["DEC-1"],
                                        "retention": {"text": "병원 직원이 지울 때까지 (제안)", "refs": ["DEC-10"]}})
    pic["data_flows"].append({"id": "MOVE-6", "from": "LANE-3", "to": "PART-9", "label": "확인한 연락처",
                              "refs": ["TR-5"], "data": "DATA-1"})
    pic["data_flows"].append({"id": "MOVE-7", "from": "PART-9", "to": "LANE-1", "label": "확인한 연락처",
                              "refs": ["TR-1"], "data": "DATA-1"})
    return c


class InputsThatWaitOnEachOther(unittest.TestCase):
    """A circle of inputs is found and judged as one group."""

    def test_cycle_is_listed(self):
        c = with_cycle(example())
        self.assertEqual(check_contract.check(c, EXAMPLE_DIR)["exit_code"], 0)
        j = start_scope.judge(c)
        self.assertEqual(j["input_cycles"], [["STEP-1", "STEP-4", "STEP-5"]])
        self.assertEqual(signature(owner_first(c)), signature(c))

    def test_group_waits_together_and_the_held_step_does_not_list_its_group(self):
        j = start_scope.judge(with_cycle(example()))
        by = {s["id"]: s for s in j["steps"]}
        self.assertEqual(by["STEP-5"]["verdict"], "answer")
        self.assertEqual([r for r in by["STEP-5"]["reasons"] if r["kind"] == "step"], [])
        self.assertEqual(by["STEP-1"]["verdict"], "after")
        self.assertEqual(by["STEP-4"]["verdict"], "after")
        self.assertEqual(by["STEP-1"]["cycle"], ["STEP-1", "STEP-4", "STEP-5"])

    def test_answering_the_question_frees_the_group(self):
        c = with_cycle(example())
        rows = {r["question"]: r for r in start_scope.judge(c)["unlock"]}
        self.assertIn("STEP-1", rows["OPEN-1"]["steps_released"])
        self.assertIn("STEP-4", rows["OPEN-1"]["steps_released"])

    def test_text_names_the_group(self):
        c = with_cycle(example())
        text = start_scope.as_text(start_scope.judge(c), c)
        self.assertIn("서로의 결과를 기다리는 단계: 접종 기록 올리기, 알림 문자 보내기, 다음 접종일 확인.", text)

    def test_documented(self):
        fmt = read("docs", "contract-format.md")
        self.assertIn("The order of `service_flow.steps`, `edges` and `lanes` takes no part in it", fmt)
        self.assertIn("`input_cycles`", fmt)
        self.assertIn("whichever path comes first in `service_flow.steps`", read("docs", "procedure.md"))


class SeverityExamplesAgree(unittest.TestCase):
    """Every example row agrees with the core definition."""

    def setUp(self):
        text = read("docs", "procedure.md")
        section = text[text.index("### Severity and core questions"):text.index("## Step 2. Walk")]
        self.rows = []
        for line in section.splitlines():
            m = re.match(r"\| `([^`]+)` \(([^)]*)\) \| `(critical|minor)`, `(core|other)` \| (.+) \|$", line)
            if m:
                self.rows.append(m.groups())

    def test_rows_are_read(self):
        self.assertEqual(len(self.rows), 6)

    def test_an_other_row_names_no_new_field_or_state(self):
        for question, meaning, sev, level, why in self.rows:
            if level == "other" and re.search(r"\bfield\b|\bstate\b", why):
                self.assertIn("already has", why, question)
                self.assertIn("No field, state", why, question)

    def test_a_row_that_adds_a_field_or_state_is_core(self):
        for question, meaning, sev, level, why in self.rows:
            if re.search(r"adds (a|an) [^.]*(field|state)", why):
                self.assertEqual(level, "core", question)

    def test_failure_log_rows(self):
        by = {q: (sev, level, why) for q, meaning, sev, level, why in self.rows}
        value = by["알림 발송 기록의 실패 칸에 무엇을 적고, 병원은 그 기록을 언제 확인합니까?"]
        self.assertEqual(value[:2], ("minor", "other"))
        self.assertIn("Premise: the send record is stored already and already has its failure field", value[2])
        structure = by["알림 발송 실패를 따로 저장해야 합니까?"]
        self.assertEqual(structure[:2], ("minor", "core"))
        self.assertIn("a change of the storage structure", structure[2])


class EveryPathIsShown(unittest.TestCase):
    """The briefing, the storyboard, the narrow flowchart, the normal path list and the backend map use every
    role's normal path; only a step no start leads to is shown as not reached."""

    def ctx(self, c):
        return render_contract.Ctx(c, EXAMPLE_DIR, "ko", check_contract.check(c, EXAMPLE_DIR))

    def test_flow_model_lists_both_paths(self):
        flow = render_contract.flow_model(self.ctx(example()))
        self.assertEqual(flow["chains"], [CLINIC, OWNER])
        self.assertEqual(flow["chain"], CLINIC + OWNER)

    def test_briefing_and_storyboard_show_both_paths(self):
        ctx = self.ctx(example())
        flow = render_contract.flow_model(ctx)
        stages = render_briefing.flow_stages(flow)
        self.assertEqual([s["id"] for st in stages for s in st], CLINIC + OWNER)
        self.assertLessEqual(len(stages), 4)
        scenes = render_executive.storyboard(ctx, flow, [])
        self.assertEqual([s["id"] for st, pins in scenes for s in st], CLINIC + OWNER)
        for stage in stages + [st for st, pins in scenes]:  # no stage or scene mixes the two paths
            ids = {s["id"] for s in stage}
            self.assertTrue(ids <= set(CLINIC) or ids <= set(OWNER), ids)

    def test_narrow_flowchart_has_no_unreached_step(self):
        svg, fig = render_contract.flow_narrow(self.ctx(example()))
        self.assertIn("알림 문자 보내기", svg)
        self.assertNotIn("시작에서 닿지 않는 단계", svg)
        self.assertNotIn("어느 시작에서도 닿지 않는 단계", svg)

    def test_a_step_no_start_reaches_is_unreached(self):
        c = example()
        c["picture"]["service_flow"]["steps"].append(
            {"id": "STEP-8", "lane": "LANE-3", "kind": "action", "label": "아무 데서도 오지 않는 단계", "refs": ["DEC-4"]})
        svg, fig = render_contract.flow_narrow(self.ctx(c))
        self.assertIn("어느 시작에서도 닿지 않는 단계", svg)
        self.assertLess(svg.index("접종 예약함"), svg.index("어느 시작에서도 닿지 않는 단계"))
        self.assertLess(svg.index("어느 시작에서도 닿지 않는 단계"), svg.index("아무 데서도 오지 않는 단계"))

    def test_page_lists_and_numbers_both_paths(self):
        page = read("examples", "pet-vaccination-ko", "contract.html")
        lists = re.findall(r'<p class="chain only-narrow"><b>([^<]*)</b>: (.*?)</p>', page)
        self.assertEqual([t for t, _ in lists], ["정상 경로 (병원 직원)", "정상 경로 (보호자)"])
        self.assertEqual(re.findall(r'<span class="nb">(\d+)</span>', lists[1][1]), ["4", "5", "6", "7"])

    def test_backend_map_shows_both_paths(self):
        ctx = self.ctx(example())
        html = render_architecture.render(ctx, render_contract.flow_model(ctx))
        self.assertIn("역할마다 정상 경로가 따로 있습니다: 접종 기록 올리기", html)
        self.assertIn("보호자의 정상 경로", html)
        self.assertIn('<span class="arch-step">7</span>', html)

    def test_numbers_match_start_scope(self):
        c = example()
        numbers = {s["id"]: s["number"] for s in start_scope.judge(c)["steps"]}
        flow = render_contract.flow_model(self.ctx(c))
        self.assertEqual({sid: n for n, sid in enumerate(flow["chain"], 1)}, numbers)


if __name__ == "__main__":
    unittest.main()
