import re
import unittest
from pathlib import Path

from helpers import ROOT, case_dir, load_contract
import check_contract
import render_contract as R
import question_round as Q


TOOL = "tool-lending-ko"
A = "contract.no-screens.json"


def render(case=TOOL, contract=None, filename="contract.good.json", lang=None):
    c = contract if contract is not None else load_contract(case, filename)
    return R.render(c, case_dir(case), lang=lang)


def briefing(page):
    return page.split('<header id="top">', 1)[1].split('</header>', 1)[0]


def architecture(page):
    return page.split('id="backend-map"', 1)[1].split("</figure>", 1)[0]


def boxes(diagram):
    return re.findall(r'<article class="arch-node ([^"]+)">(.*?)</article>', diagram)


class ExecutiveBriefing(unittest.TestCase):
    def test_a_screen_record_without_blocks_still_uses_scenes(self):
        c = load_contract(TOOL, A)
        c["walk"]["components"]["screens"].append({"id": "SCR-80", "name": "Placeholder", "basis": ["EX-1"]})
        self.assertIn("기록된 화면 모형이 없습니다.", briefing(render(contract=c)))
        c["walk"]["components"]["screens"][0]["blocks"] = [{"kind": "input", "label": "New input label"}]
        brief = briefing(render(contract=c))
        self.assertIn("New input label", brief)

    def test_f_pins_share_the_questions_number_and_distinguish_channel(self):
        page = render()
        brief = briefing(page)
        c = load_contract(TOOL, "contract.good.json")
        displayed = [str(Q.page_number(c, cand)[1]) for cand in Q.plan(c)["ask"]]
        self.assertEqual(re.findall(r'<article class="exec-decision" id="brief-q(\d+)"', brief), displayed)
        pins = re.findall(r'class="exec-pin" for="select-q(\d+)"[^>]*><span[^>]*>[^<]*</span>Q(\d+)</label>', brief)
        self.assertTrue(pins)
        for target, text in pins:
            self.assertIn(target, displayed)
            self.assertEqual(target, text)
        block = brief.split("공구 목록, 전동 공구", 1)[1].split("</li>", 1)[0]
        self.assertIn('for="select-q3"', block)
        self.assertRegex(brief, r'주민 / 문자.*?for="select-q5"')
        self.assertIn('href="#q3"', brief)

    def test_model_uses_block_labels_and_empty_slots(self):
        c = load_contract(TOOL, "contract.good.json")
        brief = briefing(render(contract=c))
        self.assertIn("자원봉사자 / 봉사자 확인 목록", brief)
        self.assertIn("주민 / 신청 화면", brief)
        for user in c["user_types"]:
            self.assertIn(user["name"], brief)
        for content in re.findall(r'<span class="exec-slot"[^>]*>(.*?)</span>', brief):
            self.assertEqual(content, "")
        self.assertIn('class="exec-slot"', brief)
        for invented in ("김주민", "010-0000-0000", "12월 7일", "전동 드릴"):
            self.assertNotIn(invented, brief)

    def test_options_and_blank_remain_different(self):
        c = load_contract("async-processing", "contract.good.json")
        brief = briefing(render("async-processing", c))
        first = brief.split('id="brief-q1"', 1)[1].split("</article>", 1)[0]
        for value in c["open_items"][0]["options"] + [c["open_items"][0]["recommendation"]]:
            self.assertIn(value, first)
        self.assertIn("recommended", first)
        self.assertIn("Options", first)
        blank = brief.split('id="brief-q2"', 1)[1].split("</article>", 1)[0]
        self.assertIn("No proposal, an answer is needed", blank)
        self.assertIn('href="#q2"', blank)
        self.assertNotIn('class="opts"', blank)

    def test_storyboard_fixture_has_no_screens_and_matches_published_html(self):
        c = load_contract(TOOL, A)
        self.assertEqual(c["walk"]["components"]["screens"], [])
        self.assertEqual(check_contract.check(c, case_dir(TOOL))["status"], "pass")
        page = render(filename=A)
        published = Path(ROOT, "examples", TOOL + ".no-screens.html").read_text(encoding="utf-8")
        self.assertEqual(published, page)
        brief = briefing(page)
        self.assertIn("기록된 화면 모형이 없습니다.", brief)
        self.assertIn("블록이 기록된 화면이 없어", page.split('id="evidence"', 1)[1])
        self.assertEqual(brief.count('<article class="exec-scene">'), 4)
        self.assertNotIn("<blockquote>", brief)
        self.assertNotIn("exec-model", brief)
        self.assertEqual(set(re.findall(r'class="exec-pin" for="select-q(\d+)"', brief)), {"1", "3", "5"})

    def test_storyboard_only_quotes_explicit_dialogue(self):
        c = load_contract(TOOL, A)
        quote = next(e for e in c["excerpts"] if e["id"] == "EX-22")
        c["picture"]["service_flow"]["steps"][0]["dialogue"] = quote["id"]
        self.assertEqual(check_contract.check(c, case_dir(TOOL))["status"], "pass")
        self.assertIn("<blockquote>%s</blockquote>" % quote["quote"], briefing(render(contract=c)))


class BackendArchitecture(unittest.TestCase):
    def test_tools_show_digital_service_and_manual_operations_together(self):
        diagram = architecture(render())
        online = "".join(body for classes, body in boxes(diagram) if "arch-online" in classes)
        offline = "".join(body for classes, body in boxes(diagram) if "arch-offline" in classes)
        for label in ("온라인 구성", "신청 화면", "신청 저장", "신청 기록", "결과 문자 발송", "외부 통로"):
            self.assertIn(label, online)
        for label in ("오프라인 운영", "자원봉사자", "승인할지 판단", "안전 교육 명단", "도서관 방문 수령"):
            self.assertIn(label, offline)
        self.assertRegex(offline, r'<span class="arch-status"><a href="#q\d+">열림</a></span>')
        self.assertRegex(diagram, r'<span class="arch-status"><a href="#p\d+">제안</a></span>')
        self.assertIn('href="#fig-data"', diagram)
        self.assertGreaterEqual(diagram.count(' 인계</span>'), 3)

    def test_legacy_contract_passes_and_places_unclassified_items_under_confirmation(self):
        c = load_contract(TOOL, "contract.good.json")
        del c["picture"]["architecture"]
        self.assertEqual(check_contract.check(c, case_dir(TOOL))["status"], "pass")
        diagram = architecture(render(contract=c))
        unknown = "".join(body for classes, body in boxes(diagram) if "arch-unknown" in classes)
        self.assertIn("신청 기록", unknown)
        self.assertIn("온라인, 오프라인 구분 미기록", unknown)
        self.assertNotIn(' 인계</span>', diagram)
        self.assertIn('class="arch-wire"', diagram)

    def test_movement_counts_include_every_resolved_and_unresolved_endpoint(self):
        with_screens = architecture(render())
        without_screens = architecture(render(filename=A))
        self.assertIn("정보 이동 표시 8건, 연결 확인 필요 0건.", with_screens)
        self.assertIn("정보 이동 표시 5건, 연결 확인 필요 3건.", without_screens)
        unresolved = without_screens.split('<ul class="arch-unresolved">')[1].split("</ul>")[0]
        for label in ("이름, 휴대폰 번호, 공구, 날짜", "전동 공구를 보여 줄지", "연장 신청"):
            self.assertIn(label, unresolved)
        for diagram in (with_screens, without_screens):
            in_drawing = set(re.findall(r'data-link="(\d+)"', diagram))
            in_details = set(re.findall(r'<li value="(\d+)"', diagram))
            self.assertEqual(in_drawing, in_details)

    def test_duplicate_send_and_pickup_have_one_box_each_in_normal_order(self):
        diagram = architecture(render())
        titles = [re.search(r'<strong>(.*?)</strong>', body)[1] for _, body in boxes(diagram)]
        self.assertEqual(titles[:8], ["신청 화면", "신청 저장", "신청 기록", "봉사자 확인 목록", "승인할지 판단",
                                      "결과 문자 발송", "문자", "도서관 방문 수령"])
        self.assertEqual(titles.count("결과 문자 발송"), 1)
        self.assertEqual(titles.count("도서관 방문 수령"), 1)
        self.assertNotIn("승인 문자 발송", titles)
        self.assertNotIn("공구를 받음", titles)

    def test_open_roster_connection_has_dotted_ports_and_does_not_imply_approval_use(self):
        diagram = architecture(render())
        match = re.search(r'<li value="(\d+)">안전 교육 명단[^<]+전동 공구를 보여 줄지[^<]+확인 필요', diagram)
        self.assertIsNotNone(match)
        number = match[1]
        self.assertIn('class="arch-port arch-check arch-outgoing" data-link="%s"' % number, diagram)
        self.assertIn('class="arch-port arch-check arch-incoming" data-link="%s"' % number, diagram)
        self.assertNotRegex(diagram, r'<li value="\d+">안전 교육 명단[^<]+승인할지 판단')

    def test_missing_mode_has_its_own_notice_and_each_box_has_one_status(self):
        diagram = architecture(render())
        for classes, body in boxes(diagram):
            marks = re.findall(r'<span class="arch-status">(.*?)</span>', body)
            self.assertEqual(len(marks), 1)
            self.assertIn(re.sub('<[^>]+>', '', marks[0]), ("정해짐", "제안", "열림", "원문에 없음"))
            self.assertEqual('class="arch-mode-note"' in body, "arch-unknown" in classes)

    def test_group_relation_does_not_assign_approval_storage_to_the_application_screen(self):
        diagram = architecture(render())
        self.assertNotIn("신청과 결정을 저장", diagram)
        self.assertIn("신청 화면 &#8594; 신청 기록 (이름, 휴대폰 번호, 공구, 날짜)", diagram)
        self.assertIn("봉사자 확인 목록 &#8594; 신청 기록 (승인 또는 거절, 거절 사유)", diagram)

    def test_architecture_checks_unique_targets_and_verified_evidence(self):
        c = load_contract(TOOL, "contract.good.json")
        c["picture"]["architecture"] += [
            {"id": "SCR-1", "mode": "offline", "refs": ["EX-1"]},
            {"id": "PART-1", "mode": "online", "refs": ["EX-1"]},
            {"id": "PART-20", "mode": "online", "refs": ["DEC-4"]},
            {"id": "PART-999", "mode": "online", "refs": ["EX-999"]},
        ]
        result = check_contract.check(c, case_dir(TOOL))
        codes = [v["code"] for v in result["violations"]]
        self.assertCountEqual(codes, ["ARCHITECTURE_TARGET", "ARCHITECTURE_TARGET", "ARCHITECTURE_UNSOURCED",
                                      "DANGLING_REF", "DANGLING_REF"])
