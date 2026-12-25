"""The decision sheet uses contract numbers, readiness and the existing flow targets."""

import re
import unittest
from xml.etree import ElementTree

from helpers import case_dir, load_contract
import question_round as Q
import render_contract as R
import start_scope as S


TOOL = "tool-lending-ko"
PHOTO = "async-processing"


def render(name, filename="contract.good.json", contract=None):
    return R.render(contract if contract is not None else load_contract(name, filename), case_dir(name))


def briefing(page):
    return page.split('<header id="top">', 1)[1].split("</header>", 1)[0]


class DecisionSheet(unittest.TestCase):
    def test_question_without_situation_keeps_title_and_options_summary_on_card(self):
        contract = load_contract(PHOTO, "contract.good.json")
        question = Q.plan(contract)["ask"][0]
        self.assertIsNone(question["situation"])

        sheet = briefing(render(PHOTO, contract=contract))
        card = sheet.split('id="brief-q1"', 1)[1].split("</article>", 1)[0]

        self.assertIn(f'<h2 tabindex="-1" id="question-title">{R.esc(question["question"])}</h2>', card)
        for option in question["options"]:
            self.assertIn(R.esc(option), card)

    def test_questions_match_each_round_and_keep_question_and_proposal_numbers_distinct(self):
        for name in (TOOL, PHOTO):
            for filename in ("contract.good.json", "contract.information-model.json"):
                with self.subTest(case=name, contract=filename):
                    contract = load_contract(name, filename)
                    page = render(name, contract=contract)
                    asked = Q.plan(contract)["ask"]
                    expected = [f"{kind[0]}{number}" for kind, number in
                                (Q.page_number(contract, c) for c in asked)]
                    sheet = briefing(page)
                    cards = re.findall(r'<article class="exec-decision" id="brief-([qp]\d+)"', sheet)
                    self.assertEqual(cards, expected)
                    index = sheet.split('class="question-tabs"', 1)[1].split("</div>", 1)[0]
                    self.assertEqual(re.findall(r'for="select-([qp]\d+)"', index), expected)
                    for key in cards:
                        self.assertIn(f'href="#{key}"', sheet)
                        self.assertIn(f'id="{key}"', page)
                    self.assertEqual(sheet.count(' checked'), 2)
                    self.assertRegex(sheet, r'id="mode-flow"[^>]* checked>')
                    self.assertRegex(sheet, f'id="select-{expected[0]}"[^>]* checked>')

    def test_warning_and_flow_pin_open_the_same_contract_question(self):
        sheet = briefing(render(TOOL))
        warning = sheet.split('class="brief-warnings"', 1)[1].split("</ul>", 1)[0]
        flow = sheet.split('id="view-flow"', 1)[1].split("</ol>", 1)[0]
        alerted = re.findall(r'<label for="select-(q\d+)"', warning)
        pinned = re.findall(r'class="flow-pin" for="select-(q\d+)"', flow)
        self.assertEqual(alerted, ["q3"])
        self.assertCountEqual(pinned, ["q3", "q5", "q1"])
        self.assertEqual(flow.count('class="flow-step"'), 4)

    def test_overview_and_details_have_one_service_intro_and_keep_source_facts(self):
        contract = load_contract(TOOL, "contract.good.json")
        page = render(TOOL, contract=contract)
        sheet = briefing(page)
        intro = R.esc(contract["project"]["summary"])
        overview = page.split('id="overview"', 1)[1].split("</section>", 1)[0]
        self.assertIn(intro, sheet)
        self.assertNotIn(intro, overview)
        for fact in contract["picture"]["facts"]:
            self.assertIn(R.esc(fact["label"]), overview)
        self.assertEqual(page.count('<details class="brief-drawer">'), 9)
        self.assertEqual(page.count('<section id="questions">'), 1)
        self.assertNotIn("exec-format", sheet)
        self.assertIn('class="exec-format"', page.split('id="evidence"', 1)[1])

    def test_audience_shortcuts_keep_role_and_task_membership(self):
        contract = load_contract(TOOL, "contract.good.json")
        page = render(TOOL, contract=contract)
        sheet = briefing(page)
        self.assertIn('href="#role-UT-1">휴대폰으로 신청하는 주민</a>', sheet)
        groups = {user["id"]: [task["id"] for task in contract["walk"]["tasks"] if any(
            condition["id"] in task["user_conditions"] and condition["user_type"] == user["id"]
            for condition in contract["walk"]["user_conditions"])] for user in contract["user_types"]}
        for uid, members in groups.items():
            group = page.split(f'id="role-{uid}"', 1)[1].split("</div>", 1)[0]
            self.assertEqual(re.findall(r'href="#(TASK-\d+)"', group), members)
        self.assertIn('href="#TASK-3">봉사자가 신청을 확인하고 결정하기</a>', sheet)
        ready = S.judge(contract)
        self.assertIn(f'{ready["steps_ready"]}/{ready["steps_judged"]}', sheet)


class DetailedDrawers(unittest.TestCase):
    def test_backend_view_is_default_and_surrounding_nodes_are_folded(self):
        page = render(TOOL)
        diagram = page.split('id="fig-structure"', 1)[1].split("</section>", 1)[0]
        radios = re.findall(r'<input[^>]+name="structure-view"[^>]*>', diagram)
        self.assertEqual(len(radios), 3)
        self.assertIn('id="show-backend"', radios[0])
        self.assertEqual([" checked" in radio for radio in radios], [True, False, False])
        path, surrounding = diagram.split('<details class="arch-surroundings">', 1)
        self.assertIn('class="arch-chain"', path)
        self.assertIn('class="arch-extras"', surrounding.split('</details>', 1)[0])

    def test_components_and_relations_have_separate_frames_in_both_diagrams(self):
        contract = load_contract(TOOL, "contract.good.json")
        page = render(TOOL, contract=contract)
        diagram = page.split('id="fig-structure"', 1)[1].split("</section>", 1)[0]
        relations = contract["picture"]["structure"]["relations"]

        for mode in ("wide", "narrow"):
            with self.subTest(mode=mode):
                svgs = re.findall(rf'<svg class="fig struct {mode}"[^>]*>.*?</svg>', diagram)
                components, relation_map = map(ElementTree.fromstring, svgs)
                self.assertEqual(len(components.findall("./rect[@class='band']")), 4)
                self.assertIsNone(components.find("./rect[@class='band structure-relations']"))
                self.assertIsNotNone(relation_map.find("./rect[@class='band structure-relations']"))
                self.assertEqual(len(relation_map.findall("./path[@class='ln']")), len(relations))

    def test_copyable_form_describes_only_the_fields_in_its_round(self):
        contract = load_contract(TOOL, "contract.good.json")
        page = render(TOOL, contract=contract)
        section = page.split('id="round"', 1)[1].split("</section>", 1)[0]
        self.assertRegex(section, r'<details><summary>답안 양식</summary>.*?id="round-form"')
        form = section.split('id="round-form">', 1)[1].split('</pre>', 1)[0]
        self.assertIn("이번 회차에는 선택지가 없습니다", form)
        self.assertNotIn("고른 안 줄", form)
        self.assertIn("\n답:\n", form)

        plan = Q.plan(contract)
        free = plan["ask"][0]
        choice = dict(free, kind="options", options=["1", "2"])
        for asked, guide in (([choice], "how_choice"), ([choice, free], "how")):
            with self.subTest(guide=guide):
                form = Q.form_text(contract, dict(plan, ask=asked), "ko")
                self.assertIn(Q.FORM["ko"][guide], form)
                self.assertIn("\n고른 안:\n", form)
                self.assertIn("(추천)", form)

    def test_only_intent_conflicts_are_outside_the_comparison_drawer(self):
        page = render(TOOL)
        sec = page.split('id="fig-intent"', 1)[1].split("</section>", 1)[0]
        visible, details = sec.split('<details class="intent-details">', 1)
        self.assertIn('class="fig bar wide"', visible)
        self.assertNotIn('class="sum"', visible)
        self.assertIn('class="sum"', details)
        self.assertNotIn('class="fig intent', sec)
        self.assertEqual(re.findall('data-alignment="([^"]+)"', visible), ["conflict"])
        self.assertEqual(visible.count('<dd>'), 3)
        self.assertIn('data-alignment="aligned"', details)
        self.assertIn('data-alignment="blank"', details)
        ledger = page.split('id="questions"', 1)[1].split('</section>', 1)[0]
        self.assertIn("자리: 그림 4에 표시", ledger)

    def test_data_summary_warns_about_undecided_retention_before_sequence(self):
        page = render(TOOL)
        sec = page.split('id="fig-data"', 1)[1].split("</section>", 1)[0]
        visible, details = sec.split('<details class="data-sequence">', 1)
        self.assertIn('class="sum"', visible)
        self.assertIn('<p class="data-retention">보존 기간 미정 1곳</p>', visible)
        self.assertNotIn('<svg', visible)
        self.assertIn('<svg', details)

        contract = load_contract(TOOL, "contract.good.json")
        structure = contract["picture"]["structure"]
        store = next(item for item in structure["backend"] if item.get("kind") == "store")
        structure["backend"].remove(store)
        structure["ui"].append(store)
        self.assertIn('<p class="data-retention">보존 기간 미정 1곳</p>', render(TOOL, contract=contract))

    def test_flow_mini_key_shows_only_orange_marks_and_keeps_the_full_key(self):
        page = render(TOOL)
        sec = page.split('id="fig-flow"', 1)[1].split("</section>", 1)[0]
        mini = sec.split('<ul class="key-mini"', 1)[1].split('</ul>', 1)[0]
        details = sec.split('<details class="key-details">', 1)[1]
        self.assertEqual(re.findall(r'<span>([^<]+)</span>', mini), ["기획 필요", "선택 필요", "확인 필요"])
        self.assertIn("그림 읽는 법", details)
        self.assertIn("시작과 끝", details)

    def test_sticky_nav_links_resolve_and_reflect_build_readiness(self):
        contract = load_contract(TOOL, "contract.good.json")
        page = render(TOOL, contract=contract)
        nav = page.split('<nav class="page-nav"', 1)[1].split('</nav>', 1)[0]
        self.assertIn(R.esc(contract["project"]["name"]), nav)
        ready = S.judge(contract)
        self.assertIn(f'착수 {ready["steps_ready"]}/{ready["steps_judged"]}', nav)
        targets = re.findall(r'href="#([^"]+)"', nav)
        self.assertEqual(targets, ["top", "brief-decisions", "overview", "scope"])
        for target in targets:
            self.assertIn(f'id="{target}"', page)

        contract.pop("picture")
        page = render(TOOL, contract=contract)
        nav = page.split('<nav class="page-nav"', 1)[1].split('</nav>', 1)[0]
        self.assertIn('href="#evidence"', nav)
        self.assertIn('id="evidence"', page)

    def test_empty_architecture_modes_leave_no_columns_and_routes_use_the_remaining_centers(self):
        contract = load_contract(TOOL, "contract.good.json")
        for item in contract["picture"]["architecture"]:
            item["mode"] = "online"
        page = render(TOOL, contract=contract)
        arch = page.split('id="backend-map"', 1)[1].split("</figure>", 1)[0]
        columns = arch.split('class="arch-columns"', 1)[1].split("</div>", 1)[0]
        self.assertIn("온라인 구성", columns)
        self.assertIn("기기와 서버의 화면, 자동 처리, 저장, 디지털 통로입니다.", columns)
        self.assertNotIn("오프라인 운영", arch)
        self.assertEqual(columns.count('class="arch-mode-meaning"'), 1)
        self.assertRegex(arch, r'data-end="online"[^>]*--arch-x:50\.000000%')

    def test_scope_drawer_keeps_every_step_and_hides_zero_tallies(self):
        contract = load_contract(TOOL, "contract.good.json")
        page = render(TOOL, contract=contract)
        scope = page.split('id="scope"', 1)[1].split("</section>", 1)[0]
        summary, detail = scope.split('<details class="scope-details">', 1)
        result = S.judge(contract)
        self.assertIn(R.esc(result["sentence"]), summary)
        self.assertNotIn('class="sc"', summary)
        self.assertNotRegex(detail, r'>0단계<')
        self.assertCountEqual(re.findall(r'<tr data-step="([^"]+)"', detail),
                              [s["id"] for s in result["steps"]])
