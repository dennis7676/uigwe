"""Summaries per section and an easier picture page: section summaries and the overview,
numbers on the normal path, lines that differ from the intent first, the two kinds of question tag, a shorter
section of questions, and type sizes and shapes."""
import copy
import html as htmllib
import re
import unittest

from helpers import case_dir, case_names, check_contract, keys, load_contract, run

import render_contract as R  # noqa: E402

KO = "tool-lending-ko"


def good(name=KO):
    return copy.deepcopy(load_contract(name, "contract.good.json"))


def codes(c, name=KO):
    return keys(run(c, name)["violations"])


def page(name, c=None):
    c = c if c is not None else load_contract(name, "contract.good.json")
    return R.render(c, case_dir(name))


def visible(fragment):
    fragment = re.sub(r"<style>.*?</style>", " ", fragment, flags=re.S)
    return " ".join(htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def section(html, sid):
    start = html.index('id="%s"' % sid)
    end = html.find("<section", start + 1)
    return html[start:end if end > 0 else len(html)]


def ctx_of(name, c=None):
    c = c if c is not None else load_contract(name, "contract.good.json")
    return R.Ctx(c, case_dir(name), R.detect_lang(c), check_contract.check(c, case_dir(name)))


def svg_of(sec, cls):
    return re.search(r'<svg class="fig %s".*?</svg>' % cls, sec, flags=re.S).group(0)


FIG_SUMMARY = {"fig-flow": "service_flow", "fig-structure": "structure", "fig-data": "data_flows",
               "fig-intent": "intent_links"}


def luminance(hexc):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(hexc[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def css_var(name, dark=False):
    css = R.CSS
    part = css[css.index("prefers-color-scheme: dark"):] if dark else css[:css.index("prefers-color-scheme")]
    return re.search(r"--%s:(#[0-9a-f]{6})" % name, part).group(1)


class S1Summaries(unittest.TestCase):
    def test_good_summaries_are_short_and_plain(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            for key in R.check_contract.SUMMARY_KEYS:
                sents = c["picture"]["summaries"][key]
                with self.subTest(case=name, picture=key):
                    self.assertTrue(1 <= len(sents) <= 2)
                    for s in sents:
                        self.assertLessEqual(len(s["text"]), 60)
                        self.assertIsNone(re.search(r"\b[A-Z]+-\d+\b", s["text"]))
                        self.assertTrue(s["refs"])
            self.assertEqual(run(c, name)["violations"], [], name)

    def test_missing_summary_is_an_error(self):
        c = good()
        del c["picture"]["summaries"]["data_flows"]
        self.assertIn(("SUMMARY_MISSING", "picture.summaries.data_flows", None), codes(c))
        c = good()
        del c["picture"]["summaries"]
        self.assertEqual(len([k for k in codes(c) if k[0] == "SUMMARY_MISSING"]), 4)

    def test_long_or_many_sentences_are_errors(self):
        c = good()
        c["picture"]["summaries"]["structure"][0]["text"] = "가" * 61 + "."
        self.assertIn(("SUMMARY_TOO_LONG", "picture.summaries.structure[0]", "text"), codes(c))
        c = good()
        c["picture"]["summaries"]["structure"].append({"text": "세 번째 문장입니다.", "refs": ["DEC-1"]})
        self.assertIn(("SUMMARY_TOO_LONG", "picture.summaries.structure", None), codes(c))
        c = good()
        c["picture"]["summaries"]["structure"][0]["text"] = "한 문장입니다. 두 문장입니다."
        self.assertIn(("SUMMARY_TOO_LONG", "picture.summaries.structure[0]", "text"), codes(c))

    def test_internal_id_is_an_error(self):
        c = good()
        c["picture"]["summaries"]["service_flow"][0]["text"] = "DEC-1 순서로 신청합니다."
        self.assertIn(("SUMMARY_HAS_ID", "picture.summaries.service_flow[0]", "text"), codes(c))

    def test_proposal_must_be_named_as_one(self):
        c = good()
        c["picture"]["summaries"]["structure"][1]["text"] = "승인 대기 화면을 보여 줍니다."
        self.assertIn(("PROPOSAL_SHOWN_AS_DECIDED", "picture.summaries.structure[1]", "text"), codes(c))

    def test_summaries_counts_and_reading_notes_remain_in_each_figure(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            html = page(name, c)
            for sid, key in FIG_SUMMARY.items():
                sec = section(html, sid)
                sentences = [s["text"] for s in c["picture"]["summaries"][key]]
                text = " ".join(sentences)
                with self.subTest(case=name, section=sid):
                    after_h2 = sec[sec.index("</h2>") + 5:].lstrip()
                    if sid == "fig-data":
                        first, rest = R.first_sentence(sentences[0])
                        self.assertTrue(after_h2.startswith('<p class="sum">%s</p>' % R.esc(first)))
                        detail = sec.split('<details class="data-sequence">', 1)[1]
                        for sentence in [rest] + sentences[1:]:
                            self.assertIn(R.esc(sentence), detail)
                    elif sid == "fig-intent":
                        self.assertTrue(after_h2.startswith('<svg class="fig bar'))
                        detail = sec.split('<details class="intent-details">', 1)[1]
                        self.assertIn('<p class="sum">%s</p>' % R.esc(text), detail)
                    else:
                        self.assertTrue(after_h2.startswith('<p class="sum">%s</p>' % R.esc(text)))
                    self.assertLess(sec.index('class="sum"'), sec.index('class="agg"'))
                    self.assertLess(sec.index('class="agg"'), sec.index('class="note'))
                    if sid == "fig-intent":
                        self.assertLess(sec.index("<svg"), sec.index('<details class="intent-details">'))
                        self.assertLess(sec.index('<details class="intent-details">'), sec.index('class="note'))
                    else:
                        self.assertLess(sec.index('class="note'), sec.index("<svg"))

    def test_counts_are_computed_from_the_contract(self):
        html = page(KO)
        self.assertIn("단계 12개, 서비스 밖 단계 1개, 분기 3곳, 정할 일 8건", visible(section(html, "fig-flow")))
        self.assertIn("일치 1줄, 의도와 다름 1줄, 정해지지 않음 6줄", visible(section(html, "fig-intent")))
        self.assertIn("항목 25개: 확정 12개, 제안 6개, 정해지지 않음 7개", visible(section(html, "fig-structure")))
        self.assertIn("정보 이동 8개, 저장 자리 1곳, 보존 기간 정해지지 않음 1곳", visible(section(html, "fig-data")))
        # the counts follow the contract: one more step, one more counted
        c = good()
        c["picture"]["service_flow"]["steps"].append(
            {"id": "STEP-99", "lane": "LANE-1", "kind": "end", "label": "끝", "refs": ["EX-8"]})
        c["picture"]["service_flow"]["edges"].append(
            {"id": "FLOW-99", "from": "STEP-13", "to": "STEP-99", "kind": "branch"})
        self.assertIn("단계 13개, 서비스 밖 단계 1개", visible(section(page(KO, c), "fig-flow")))

    def test_questions_summary_is_made_by_the_renderer(self):
        sec = section(page(KO), "questions")
        text = visible(sec)
        self.assertIn("질문 8건(기획 필요 5건, 선택 필요 3건), 확인할 가설 1건, 확인할 제안 6건이 있습니다.", text)
        self.assertIn("답이 없으면 착수 범위가 막히는 질문: 질문 1, 질문 3, 질문 5.", re.sub(r" ([,.])", r"\1", text))
        for n in (1, 3, 5):
            self.assertIn('<a href="#q%d">질문 %d</a>' % (n, n), sec)
        self.assertLess(sec.index('class="sum"'), sec.index('class="ql"'))

    def test_overview_replaces_counts_and_contents(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            html = page(name, c)
            head = section(html, "overview")
            with self.subTest(case=name):
                self.assertNotIn('class="toc"', head)
                self.assertNotIn('<p class="counts">', head)
                rows = re.findall(r'<li><a href="#([^"]+)"><span class="ovn">([^<]*)</span><span class="ovs">([^<]*)'
                                  r'</span><span class="ovc">([^<]*)</span>', head)
                # the build result line is there only for a contract with observations
                self.assertEqual([r[0] for r in rows], [s for s, _ in R.SECTIONS if s != "build"])
                for sid, _, sent, _ in rows:
                    if sid in FIG_SUMMARY:
                        self.assertEqual(htmllib.unescape(sent), c["picture"]["summaries"][FIG_SUMMARY[sid]][0]["text"])
                ctx = ctx_of(name, c)
                q_row = [r for r in rows if r[0] == "questions"][0]
                self.assertIn(str(len(ctx.units())), q_row[3])

    def test_documents_have_the_writing_rule(self):
        import os
        from helpers import ROOT
        for path in (os.path.join("docs", "procedure.md"), os.path.join("docs", "contract-format.md")):
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                doc = f.read()
            with self.subTest(doc=path):
                self.assertIn("summaries", doc)
                self.assertIn("60 characters", doc)
        with open(os.path.join(ROOT, "docs", "contract-format.md"), encoding="utf-8") as f:
            doc = f.read()
        for code in ("SUMMARY_MISSING", "SUMMARY_TOO_LONG", "SUMMARY_HAS_ID"):
            self.assertIn(code, doc)


class S2Numbers(unittest.TestCase):
    def test_normal_path_is_numbered_in_both_widths(self):
        for name in case_names():
            ctx = ctx_of(name)
            chain = R.flow_model(ctx)["chain"]
            sec = section(page(name), "fig-flow")
            with self.subTest(case=name):
                for cls in ("flow1 wide", "flow1 narrow"):
                    svg = svg_of(sec, cls)
                    self.assertEqual(svg.count('<circle class="num"'), len(chain))
                    nums = re.findall(r'<text class="nt"[^>]*>(\d+)</text>', svg)
                    self.assertEqual(nums, [str(i) for i in range(1, len(chain) + 1)])
                chain_p = re.search(r'<p class="chain only-narrow">(.*?)</p>', sec).group(1)
                self.assertEqual(re.findall(r'<span class="nb">(\d+)</span>', chain_p),
                                 [str(i) for i in range(1, len(chain) + 1)])
                self.assertIn("정상 경로의 순서" if R.detect_lang(ctx.c) == "ko" else "Order on the normal path", visible(sec))

    def test_number_sits_on_its_step_and_differs_from_the_tags(self):
        ctx = ctx_of(KO)
        m = R.flow_model(ctx)
        lay = R.WideFlow(ctx, m, R.step_marks(ctx, m))
        lay.solve()
        f = lay.draw(ctx)
        circles = re.findall(r'<circle class="num" cx="([\d.]+)" cy="([\d.]+)"', "".join(f.parts))
        for (cx, cy), sid in zip(circles, m["chain"]):
            x, y = lay.geo["pos"][sid]
            self.assertAlmostEqual(float(cx), x + 1)
            self.assertAlmostEqual(float(cy), y + 1)
        css = R.CSS
        self.assertIn("svg circle.num{fill:var(--line)", css)
        self.assertNotIn("circle", " ".join(re.findall(r"svg \.bx\.mark[^}]*}", css)))

    def test_numbers_are_kept_clear_by_the_lines(self):
        for name in case_names():
            ctx = ctx_of(name)
            m = R.flow_model(ctx)
            lay = R.WideFlow(ctx, m, R.step_marks(ctx, m))
            lay.solve()
            g = lay.geo
            with self.subTest(case=name):
                for sid in m["chain"]:
                    box = R.num_box(*g["pos"][sid])
                    for eid, pts in g["paths"].items():
                        for seg in R.seg_list(pts):
                            self.assertFalse(R.rect_hit(seg, box, 0.0), (sid, eid))


class S3Intent(unittest.TestCase):
    def test_three_kinds_and_their_order(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            ctx = ctx_of(name, c)
            order = [R.align_kind(ln["alignment"]) for ln in R.intent_lines(ctx)]
            with self.subTest(case=name):
                self.assertEqual(order, sorted(order, key=R.KIND_ORDER.index))
                # inside a kind the contract order stays
                for k in R.KIND_ORDER:
                    ids = [ln["id"] for ln in R.intent_lines(ctx) if R.align_kind(ln["alignment"]) == k]
                    want = [ln["id"] for ln in c["picture"]["intent_links"] if R.align_kind(ln["alignment"]) == k]
                    self.assertEqual(ids, want)

    def test_differs_is_red_with_a_triangle(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            n = sum(1 for ln in c["picture"]["intent_links"] if ln["alignment"] == "conflict")
            sec = section(page(name, c), "fig-intent")
            with self.subTest(case=name):
                self.assertEqual(sec.count('data-alignment="conflict"'), n)
                self.assertEqual(sec.count('<span aria-hidden="true">&#9651;</span>'), n)
                blank = sum(1 for ln in c["picture"]["intent_links"] if ln["alignment"] in ("blank", "unverified"))
                self.assertEqual(len(re.findall(r'data-alignment="(?:blank|unverified)"', sec)), blank)
        self.assertGreaterEqual(contrast(css_var("risk"), css_var("bg")), 4.5)
        self.assertGreaterEqual(contrast(css_var("risk", True), css_var("bg", True)), 4.5)
        self.assertGreaterEqual(contrast(css_var("risk"), css_var("band")), 4.5)
        self.assertGreaterEqual(contrast(css_var("risk", True), css_var("band", True)), 4.5)

    def test_bar_over_picture_4(self):
        for name in case_names():
            ctx = ctx_of(name)
            n = R.intent_counts(ctx)
            sec = section(page(name), "fig-intent")
            with self.subTest(case=name):
                bar = svg_of(sec, "bar wide")
                self.assertLess(sec.index("bar wide"), sec.index('class="intent-row"'))
                self.assertLess(sec.index("bar narrow"), sec.index('class="intent-row"'))
                L = ctx.L
                for k in R.KIND_ORDER:
                    self.assertIn(R.esc(L["bar_item"].format(w=L["al_" + k], n=n[k])), bar)

    def test_briefing_shows_each_line_that_differs_before_the_flow(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            markup = page(name, c)
            head = markup.split('<header id="top">', 1)[1].split('</header>', 1)[0]
            confl = [ln for ln in c["picture"]["intent_links"] if ln["alignment"] == "conflict"]
            alerts = re.findall(r'<span class="warning-text">(.*?)</span>', head)
            with self.subTest(case=name):
                self.assertEqual(alerts, [R.esc(R.first_sentence(ln["note"])[0]) for ln in confl])
                if alerts:
                    self.assertLess(head.index('class="brief-warnings"'), head.index('class="exec-flow"'))


class S4Tags(unittest.TestCase):
    def test_planning_is_filled_and_choice_is_outlined(self):
        for name in case_names():
            ctx = ctx_of(name)
            sec = section(page(name), "fig-flow")
            wide = svg_of(sec, "flow1 wide")
            plan = {u["n"] for u in ctx.units() if u["kind"] != "options"}
            choice = {u["n"] for u in ctx.units() if u["kind"] == "options"}
            with self.subTest(case=name):
                # each tag box is followed by the links of its numbers
                for m in re.finditer(r'<rect class="bx (mark[^"]*)"[^>]*/>((?:<a href="#q\d+">.*?</a>)+)', wide):
                    nums = {int(x) for x in re.findall(r'href="#q(\d+)"', m.group(2))}
                    if m.group(1) == "mark fill":
                        self.assertTrue(nums <= plan, nums)
                    elif m.group(1) == "mark":
                        self.assertTrue(nums <= choice, nums)
                if plan:
                    self.assertIn("bx mark fill", wide)
                if choice:
                    self.assertIn('class="bx mark"', wide)
                key = sec[sec.index('<ul class="key"'):]
                self.assertEqual("bx mark fill" in key, bool(plan))
                self.assertEqual('class="bx mark"' in key, bool(choice))

    def test_same_shapes_in_the_list_and_cards(self):
        ctx = ctx_of(KO)
        sec = section(page(KO), "questions")
        for u in ctx.units():
            cls = "tagf" if u["kind"] != "options" else "tago"
            self.assertRegex(sec, r'<a href="#q%d"><span class="tag %s">' % (u["n"], cls))
        self.assertIn(".tagf{background:var(--warn)", R.CSS)
        self.assertIn(".tagd{border-style:dashed}", R.CSS)
        self.assertGreaterEqual(contrast(css_var("bg"), css_var("warn")), 4.5)
        self.assertGreaterEqual(contrast(css_var("bg", True), css_var("warn", True)), 4.5)


class S5Questions(unittest.TestCase):
    def test_one_line_list_first_then_folded_cards(self):
        for name in case_names():
            ctx = ctx_of(name)
            sec = section(page(name), "questions")
            n = len(ctx.units()) + len(ctx.hyp_cards()) + len(ctx.proposals())
            with self.subTest(case=name):
                ql = re.search(r'<ol class="ql".*?</ol>', sec, flags=re.S).group(0)
                self.assertEqual(ql.count("<li>"), n)
                self.assertLess(sec.index('class="ql"'), sec.index('<details class="cards">'))
                folded = sec[sec.index('<details class="cards">'):]
                self.assertEqual(len(re.findall(r'<div class="q" id="[qhp]\d+">', folded)), n)
                self.assertNotRegex(sec, r"<details[^>]* open")
                # long explanations sit under "more" inside each card
                for word in (ctx.L["situation"], ctx.L["prop_why"], ctx.L["hyp_why"]):
                    for m in re.finditer(r"<b>%s</b>" % re.escape(R.esc(word)), sec):
                        self.assertGreater(sec.rfind('<details class="more">', 0, m.start()),
                                           sec.rfind("</details>", 0, m.start()))

    def test_list_row_names_kind_sentence_and_place(self):
        ctx = ctx_of(KO)
        sec = section(page(KO), "questions")
        rows = re.findall(r'<li><a href="#q(\d+)"><span class="[^"]*">([^<]*)</span><span class="qt">(.*?)</span>'
                          r'<span class="qw">([^<]*)</span>', sec)
        self.assertEqual(len(rows), len(ctx.units()))
        for (n, tag, text, where), u in zip(rows, ctx.units()):
            self.assertEqual(int(n), u["n"])
            self.assertIn(ctx.need(u["kind"]), tag)
            self.assertIn(R.esc(R.unit_title(u)[0]), text)
            self.assertIn(ctx.where(u["anchor"]), htmllib.unescape(where))

    def test_retention_question_sits_where_the_record_is_saved(self):
        c = load_contract(KO, "contract.good.json")
        o7 = [o for o in c["open_items"] if o["id"] == "OPEN-7"][0]
        self.assertEqual(o7["anchor"], "STEP-4")
        ctx = ctx_of(KO, c)
        u = ctx.unit("OPEN-7")
        marks = R.step_marks(ctx, R.flow_model(ctx))
        self.assertTrue(any(it[1] == "#q%d" % u["n"] for _, v in marks["STEP-4"] for it in v["items"]))
        self.assertFalse(any(it[1] == "#q%d" % u["n"] for _, v in marks["STEP-9"] for it in v["items"]))


class S6TypeAndShapes(unittest.TestCase):
    def test_type_sizes(self):
        css = R.CSS
        sizes = [int(x) for x in re.findall(r"font(?:-size)?:\s*(\d+)px", css)]
        self.assertEqual(min(sizes), 13)
        self.assertIn("svg text{font-size:13px", css)
        # every size below 14 px is the picture text
        for m in re.finditer(r"([^{}]+)\{[^}]*font(?:-size)?:\s*(\d+)px", css):
            if int(m.group(2)) < 14:
                self.assertEqual(m.group(1).strip(), "svg text")
        for sel in (r"\.sum", r"\.ovs", r"nav\.ov li\.alert a"):
            rule = re.search(r"(?:^|[}\n])%s\{([^}]*)\}" % sel, css).group(1)
            self.assertIn("font-size:16px", rule)
        self.assertEqual(R.FS, 13)

    def test_one_shape_one_meaning_in_picture_1(self):
        for name in case_names():
            sec = section(page(name), "fig-flow")
            wide = svg_of(sec, "flow1 wide")
            with self.subTest(case=name):
                # plain rectangles are steps; tags carry the class mark; order numbers are circles
                ctx = ctx_of(name)
                steps = [s for s in R.flow_model(ctx)["steps"] if s.get("kind") in ("action", "wait", "outside")]
                plain = re.findall(r'<rect class="bx(?: out)?" [^>]*rx="2"/>', wide)
                self.assertEqual(len(plain), len(steps))
                self.assertNotIn("<circle", re.sub(r'<circle class="num"', "", wide))


if __name__ == "__main__":
    unittest.main()
