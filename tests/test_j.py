import re
import unittest
from xml.etree import ElementTree

from helpers import case_dir, load_contract
import render_contract as R
from test_render import rendered, section, visible_text


EXAMPLES = ("tool-lending-ko", "async-processing")
REVISION = "contract.start-scope.json"


class WholeServiceFlow(unittest.TestCase):
    def test_briefing_links_to_the_only_whole_flow_in_the_diagrams_drawer(self):
        for name in EXAMPLES:
            with self.subTest(name=name):
                page = rendered(name, REVISION)
                header, detail = page.split("</header>", 1)
                self.assertIn('href="#fig-flow"', header)
                self.assertRegex(detail, r'<details class="brief-drawer"><summary>[^<]+</summary>\s*'
                                         r'<section id="overview">')
                self.assertIn('<section class="figsec" id="fig-flow">', detail)
                self.assertEqual(page.count('id="fig-flow"'), 1)
                self.assertLess(page.index('id="tasks"'), page.index('id="backend-map"'))
                scope = section(page, "scope")
                self.assertIn('class="proposal-groups"', scope)
                self.assertLess(page.index('id="tasks"'), page.index('id="evidence"'))

    def test_each_step_and_edge_has_one_shape_or_arrow_per_layout(self):
        shape = {"start": "rect", "end": "rect", "action": "rect", "wait": "rect", "outside": "rect",
                 "decision": "path"}
        for name in EXAMPLES:
            flow = load_contract(name, REVISION)["picture"]["service_flow"]
            page = rendered(name, REVISION)
            graph = section(page, "fig-flow")
            svg_fragments = re.findall(r'<svg class="fig flow1 [^"]+"[^>]*>.*?</svg>', graph)
            self.assertEqual(len(svg_fragments), 2)
            for fragment in svg_fragments:
                with self.subTest(name=name, mode=fragment.split('"')[1]):
                    svg = ElementTree.fromstring(fragment)
                    nodes = svg.findall("./g[@class='flow-step']")
                    self.assertCountEqual([n.attrib["data-step"] for n in nodes], [st["id"] for st in flow["steps"]])
                    for step in flow["steps"]:
                        node = svg.find("./g[@data-step='%s']/a" % step["id"])
                        self.assertIn('id="%s"' % node.attrib["href"][1:], section(page, "tasks"))
                        mark = node.find(shape[step["kind"]])
                        self.assertIsNotNone(mark)
                        if step["kind"] in ("start", "end"):
                            self.assertGreater(float(mark.attrib["rx"]), 2)
                        if step["kind"] == "outside":
                            self.assertIn("out", mark.attrib["class"].split())
                    arrows = [g for g in svg.findall("./g") if "data-edge" in g.attrib]
                    self.assertCountEqual([g.attrib["data-edge"] for g in arrows], [e["id"] for e in flow["edges"]])
                    self.assertTrue(all(any(path.attrib["class"].startswith("ah") for path in g) for g in arrows))
                    diagram_text = " ".join(text.text for text in svg.iter("text"))
                    for edge in flow["edges"]:
                        if edge.get("label"):
                            self.assertIn(edge["label"], diagram_text)

    def test_long_flow_uses_the_vertical_layout_without_dropping_steps(self):
        name = "async-processing"
        contract = load_contract(name, REVISION)
        flow = contract["picture"]["service_flow"]
        for i in range(20, 28):
            flow["steps"].append({"id": f"STEP-{i}", "label": f"Process {i}", "lane": "LANE-2",
                                  "kind": "action", "refs": ["EX-5"]})
            previous = 7 if i == 20 else i - 1
            flow["edges"].append({"id": f"FLOW-{i}", "from": f"STEP-{previous}", "to": f"STEP-{i}", "kind": "main"})
        ctx = R.Ctx(contract, case_dir(name), "en", {})
        svg, layout = R.flow_wide(ctx)
        self.assertLessEqual(layout.width, R.WIDE)
        self.assertEqual(svg.count('class="flow-step"'), len(flow["steps"]))
        self.assertEqual(svg.count("data-edge="), len(flow["edges"]))
        self.assertGreater(layout.bottom, layout.width)

    def test_return_arrow_reaches_the_destination_past_its_question_tags(self):
        graph = section(rendered("async-processing", REVISION), "fig-flow")
        markup = re.search(r'<svg class="fig flow1 wide"[^>]*>.*?</svg>', graph)[0]
        svg = ElementTree.fromstring(markup)
        box = svg.find("./g[@data-step='STEP-5']").find("a/rect").attrib
        arrow = svg.find("./g[@data-edge='FLOW-8']/path[@class='ah warn']").attrib
        tip_x, tip_y = map(float, arrow["d"].split(" L")[1].split())
        self.assertAlmostEqual(tip_y, float(box["y"]) + float(box["height"]))
        self.assertLess(float(box["x"]), tip_x)
        self.assertLess(tip_x, float(box["x"]) + float(box["width"]))


class FlowDetail(unittest.TestCase):
    def test_walk_tasks_own_their_detail_and_linked_steps(self):
        earlier_or_shared = {"tool-lending-ko": {"TASK-1": {"STEP-6", "STEP-8", "STEP-9"}, "TASK-3": {"STEP-6"}},
                             "async-processing": {"TASK-1": {"STEP-6", "STEP-7", "STEP-9"}, "TASK-2": {"STEP-10"}}}
        for name in EXAMPLES:
            with self.subTest(name=name):
                contract = load_contract(name, REVISION)
                html = rendered(name, REVISION)
                sections = dict(re.findall(r'<section class="flow-detail[^"]*" id="([^"]+)">(.*?)</section>', html, re.S))
                self.assertEqual(list(sections), [task["id"] for task in contract["walk"]["tasks"]])
                for tid, body in sections.items():
                    rows = set(re.findall(r'<tr data-step="([^"]+)"', body))
                    self.assertLessEqual(earlier_or_shared[name].get(tid, set()), rows)
                    self.assertIn(f"{len(rows)}", visible_text(body.split("</h3>", 1)[0]))
                    self.assertIn('class="sc"', body)
                    self.assertIn('class="v ', body)
                self.assertEqual(
                    {sid for body in sections.values() for sid in re.findall(r'<tr data-step="([^"]+)"', body)},
                    {s["id"] for s in contract["picture"]["service_flow"]["steps"]},
                )
                self.assertIn('class="blocks"', sections["TASK-1"])
                if name == "tool-lending-ko":
                    self.assertIn("<h3>결과 화면</h3>", sections["TASK-3"])
                    self.assertEqual(html.count('id="SCR-4"'), 1)

    def test_disconnected_step_still_has_a_visible_link_target(self):
        name = "tool-lending-ko"
        contract = load_contract(name, REVISION)
        contract["picture"]["service_flow"]["steps"].append(
            {"id": "STEP-99", "label": "독립 단계", "lane": "LANE-1", "kind": "end", "refs": ["EX-8"]})
        html = rendered(name, contract=contract)
        step_link = re.search(r'data-step="STEP-99" data-kind="end"><a href="#([^"]+)"', section(html, "fig-flow"))
        target = html.split('id="%s">' % step_link[1], 1)[1].split("</section>", 1)[0]
        self.assertIn('data-step="STEP-99"', target)


class BriefingProposals(unittest.TestCase):
    def test_blank_question_uses_only_a_registered_open_proposal(self):
        name = "tool-lending-ko"
        contract = load_contract(name, REVISION)
        question = next(o for o in contract["open_items"] if o["id"] == "OPEN-5")
        choice = next(d for d in contract["decisions"] if d["id"] == "DEC-17")
        self.assertFalse(question.get("options"))
        for status in ("proposed", "decided"):
            with self.subTest(status=status):
                question["default_proposal"] = choice["id"]
                choice["status"] = status
                page = rendered(name, contract=contract)
                card = page.split('id="brief-q5"', 1)[1].split("</article>", 1)[0]
                if status == "proposed":
                    self.assertIn('class="exec-proposal"', card)
                    self.assertIn(R.esc(choice["choice"]), card)
                    href = re.search(r'href="#(p\d+)"', card)[1]
                    self.assertIn('id="%s"' % href, page)
                else:
                    self.assertIn("제안 없음, 답이 필요합니다", card)
                    self.assertNotIn(R.esc(choice["choice"]), card)
