"""The remade page: proposals, orange marks and counts, picture 1
lines and order, line and shape meanings, narrow screens, data links, page links, missing content and words."""
import copy
import html as htmllib
import os
import re
import unittest

from helpers import ROOT, case_dir, case_names, check_contract, keys, load_contract, run

import render_contract as R  # noqa: E402

EXAMPLES = os.path.join(ROOT, "examples")
KO = "tool-lending-ko"


def good(name=KO):
    return copy.deepcopy(load_contract(name, "contract.good.json"))


def by(items, oid):
    return [x for x in items if x["id"] == oid][0]


def codes(c, name=KO):
    return keys(run(c, name)["violations"])


def warns(c, name=KO):
    return [(w["code"], w["item"]) for w in run(c, name)["warnings"]]


def page(name, c=None):
    c = c if c is not None else load_contract(name, "contract.good.json")
    return R.render(c, case_dir(name))


def body(html):
    return html.split("<body>", 1)[1]


def visible(fragment):
    fragment = re.sub(r"<style>.*?</style>", " ", fragment, flags=re.S)
    return htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment))


def section(html, sid):
    start = html.index('id="%s"' % sid)
    end = html.find("<section", start + 1)
    return html[start:end if end > 0 else len(html)]


def ctx_of(name, c=None):
    c = c if c is not None else load_contract(name, "contract.good.json")
    return R.Ctx(c, case_dir(name), R.detect_lang(c), check_contract.check(c, case_dir(name)))


def wide_layout(name):
    ctx = ctx_of(name)
    m = R.flow_model(ctx)
    lay = R.WideFlow(ctx, m, R.step_marks(ctx, m))
    lay.solve()
    return lay


def orange_links(html):
    """Every orange mark of the page (svg text of class w, tag spans and orange links), with the link it sits in.
    Returns (marks without a link, set of link targets)."""
    unlinked, targets = [], set()
    stack = []
    # the cards are what the marks point at; their own kind words are not marks
    html = re.sub(r'<div class="q" id="[qhp]\d+">.*?</div>', "", html, flags=re.S)
    for m in re.finditer(r'<a href="([^"]*)"[^>]*>|<a class="(?:w|tag|intent-reference)" href="([^"]*)">|</a>|'
                         r'<text class="w"[^>]*>([^<]*)</text>|<span class="(?:w|tag)">([^<]*)</span>|'
                         r'<p class="w">([^<]*)</p>', html):
        tok = m.group(0)
        if tok.startswith("<a"):
            href = m.group(1) or m.group(2)
            if m.group(2):
                targets.add(href)
                stack.append(None)
            else:
                stack.append(href)
        elif tok == "</a>":
            if stack:
                stack.pop()
        else:
            text = m.group(3) or m.group(4) or m.group(5) or ""
            href = next((h for h in reversed(stack) if h), None)
            if href:
                targets.add(href)
            else:
                unlinked.append(text)
    return unlinked, targets


class F1Proposals(unittest.TestCase):
    """What the sources say, what the agent filled in (a proposal) and what is not decided (a question)."""

    def test_named_items_are_proposals_or_questions(self):
        c = good()
        dec = {d["id"]: d for d in c["decisions"]}
        for oid, words in (("DEC-10", "연장 신청 링크"), ("DEC-11", "결과 화면 링크"), ("DEC-12", "로그인"),
                           ("DEC-4", "승인 대기")):
            self.assertEqual(dec[oid]["status"], "proposed", oid)
            self.assertIn(words, dec[oid]["choice"])
            self.assertTrue(dec[oid]["rationale"])
        self.assertNotIn("링크", dec["DEC-3"]["choice"])
        self.assertNotIn("링크", dec["DEC-7"]["choice"])
        self.assertNotIn("로그인", dec["DEC-8"]["choice"])
        cancel = by(c["open_items"], "OPEN-6")
        self.assertIn("취소", cancel["question"])
        self.assertEqual(by(c["walk"]["components"]["recoveries"], "REC-4")["kind"], "undecided")
        a = good("async-processing")
        self.assertEqual(by(a["decisions"], "DEC-8")["status"], "proposed")
        self.assertNotIn("daily", by(a["decisions"], "DEC-5")["choice"])
        self.assertIsNone(a["design"]["asset_source"]["bundle"])
        mu = good("multi-step-application")
        labels = [it["label"] for part in R.STRUCTURE_PARTS for it in mu["picture"]["structure"][part]]
        self.assertNotIn("Answers in progress", labels)
        self.assertEqual(by(c["picture"]["structure"]["backend"], "PART-18").get("kind", "part"), "part")
        self.assertEqual(by(c["picture"]["structure"]["backend"], "PART-18")["status"], "open")

    def test_proposal_needs_a_reason(self):
        c = good()
        del by(c["decisions"], "DEC-10")["rationale"]
        self.assertEqual(codes(c), [("PROPOSAL_WITHOUT_REASON", "DEC-10", "rationale")])

    def test_proposal_needs_no_quote(self):
        c = good()
        by(c["decisions"], "DEC-10")["evidence"] = []
        self.assertEqual(codes(c), [])

    def test_proposal_shown_as_decided(self):
        c = good()
        by(c["picture"]["structure"]["structure"], "PART-23")["status"] = "decided"
        self.assertEqual(codes(c), [("PROPOSAL_SHOWN_AS_DECIDED", "PART-23", "status")])
        c = good()
        c["picture"]["facts"][0]["refs"].append("DEC-12")
        self.assertEqual(codes(c), [("PROPOSAL_SHOWN_AS_DECIDED", "picture.facts[0]", "refs")])
        c = good()
        by(c["walk"]["components"]["screens"], "SCR-5")["blocks"][0]["open"] = "DEC-7"
        self.assertEqual(codes(c), [("PROPOSAL_SHOWN_AS_DECIDED", "SCR-5", "blocks.open")])

    def test_proposal_must_be_pictured(self):
        c = good()
        c["picture"]["structure"]["design"] = [it for it in c["picture"]["structure"]["design"]
                                               if it["id"] != "PART-8"]
        self.assertEqual(codes(c), [("PROPOSAL_NOT_PICTURED", "DEC-14", None)])

    def test_matching_line_may_not_rest_on_what_is_not_settled(self):
        """Picture 4: a line marked 'matches' that cites an open question, a proposal or an unchecked hypothesis,
        or whose prediction rests on an open question, is an error."""
        for refs_place, ref in (("rule", "OPEN-6"), ("rule", "DEC-10"), ("refs", "HYP-1")):
            with self.subTest(ref=ref):
                c = good()
                ln = by(c["picture"]["intent_links"], "LINE-1")
                (ln["rule"]["refs"] if refs_place == "rule" else ln["refs"]).append(ref)
                self.assertEqual(codes(c), [("ALIGNED_ON_UNSETTLED", "LINE-1", "alignment")])
        c = good()
        ln = by(c["picture"]["intent_links"], "LINE-8")
        ln["alignment"], ln["refs"] = "aligned", []
        self.assertEqual(codes(c), [("ALIGNED_ON_UNSETTLED", "LINE-8", "alignment")])  # XP-8 rests on OPEN-6

    def test_unverified_line_names_what_is_checked(self):
        c = good()
        ln = by(c["picture"]["intent_links"], "LINE-1")
        ln["alignment"] = "unverified"
        self.assertEqual(codes(c), [("INTENT_LINK_UNEXPLAINED", "LINE-1", "refs")])

    def test_good_lines_never_match_on_open_things(self):
        for name in case_names():
            c = good(name)
            ck = check_contract._Checker(c, case_dir(name))
            ck.build_index()
            for ln in c["picture"]["intent_links"]:
                if ln["alignment"] == "aligned":
                    with self.subTest(case=name, line=ln["id"]):
                        self.assertFalse([r for r in ck._line_refs(ln, True) if ck._unsettled(r)])

    def test_page_marks_proposals_and_counts_them(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            props = [d for d in c["decisions"] if d["status"] == "proposed"]
            html = page(name)
            text = visible(body(html))
            ko = R.detect_lang(c) == "ko"
            word = "확인 필요" if ko else "needs checking"
            pn = "제안" if ko else "Proposal"
            with self.subTest(case=name):
                self.assertTrue(props)
                head = visible(section(html, "overview"))
                self.assertIn(("확인할 제안 %d건" if ko else "proposals %d.") % len(props), head)
                for n in range(1, len(props) + 1):
                    self.assertIn("%s %d, %s" % (pn, n, word), text)
                    self.assertIn('id="p%d"' % n, section(html, "questions"))

    def test_goal_and_measurement_are_apart(self):
        text = visible(section(page("async-processing"), "fig-intent"))
        self.assertIn("Target kept: 95% accuracy", text)
        self.assertIn("measured", text)

    def test_writing_rule_is_documented(self):
        for path in (os.path.join("docs", "procedure.md"), os.path.join("docs", "contract-format.md")):
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                doc = f.read()
            with self.subTest(doc=path):
                self.assertIn("proposed", doc)
                self.assertIn("not in the source", doc)
                for code in ("PROPOSAL_WITHOUT_REASON", "PROPOSAL_SHOWN_AS_DECIDED", "PROPOSAL_NOT_PICTURED",
                             "ALIGNED_ON_UNSETTLED"):
                    if path.endswith("contract-format.md"):
                        self.assertIn(code, doc)


class F2OrangeAndCounts(unittest.TestCase):
    def test_every_orange_mark_links_to_a_card_and_matches_the_head(self):
        """Each orange mark names a question, an assumption or a proposal, and the page points at exactly as many
        of them as the head counts."""
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            html = page(name, c)
            ctx = ctx_of(name, c)
            unlinked, targets = orange_links(body(html))
            want = {"#q%d" % u["n"] for u in ctx.units()} | {"#h%d" % i for i in range(1, len(ctx.hyp_cards()) + 1)} \
                | {"#p%d" % i for i in range(1, len(ctx.proposals()) + 1)}
            with self.subTest(case=name):
                self.assertEqual(unlinked, [])
                self.assertEqual({t for t in targets if re.match(r"#[qhp]\d+$", t)}, want)
                head = visible(section(html, "overview"))
                nums = [int(x) for x in re.findall(r"(\d+)", head.split("\n")[-1] if False else head)]
                self.assertIn(len(ctx.units()), nums)
                self.assertEqual(len(want), len(ctx.units()) + len(ctx.hyp_cards()) + len(ctx.proposals()))

    def test_retention_once_per_store_not_on_lines(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            for mv in c["picture"]["data_flows"]:
                self.assertNotIn("retention", mv)
            f = [x for p, m, x in R.render(c, case_dir(name), with_layout=True)[1]
                 if p == "fig-data" and m == "wide"][0]
            word = R.LABELS[R.detect_lang(c)]["kept_undecided"]
            undecided = [it for it in c["picture"]["structure"]["backend"] if it.get("kind") == "store"
                         and it["retention"]["text"] == "undecided"]
            with self.subTest(case=name):
                self.assertEqual(" ".join(t[4] for t in f.texts).count(word), len(undecided))
                for it in undecided:
                    self.assertTrue(any(r.startswith("OPEN-") for r in it["retention"]["refs"]))

    def test_undecided_needs_its_question(self):
        c = good()
        by(c["picture"]["structure"]["backend"], "PART-17")["retention"]["refs"] = []
        self.assertEqual(codes(c), [("UNDECIDED_WITHOUT_QUESTION", "PART-17", "retention")])
        c = good()
        del by(c["picture"]["structure"]["backend"], "PART-17")["retention"]
        self.assertEqual(codes(c), [("RETENTION_UNSTATED", "PART-17", "retention")])
        c = good()
        scr = by(c["walk"]["components"]["screens"], "SCR-6")
        scr["basis"] = ["DEC-1"]
        self.assertIn(("UNDECIDED_WITHOUT_QUESTION", "SCR-6", "blocks"), codes(c))

    def test_retention_questions_are_cards(self):
        html = page(KO)
        q = visible(section(html, "questions"))
        self.assertIn("신청 기록은 얼마나 보관하나요?", q)
        self.assertIn("정할 일 8건", visible(section(html, "overview")))


class F3FlowLines(unittest.TestCase):
    def test_no_crossing_and_parallel_lines_keep_apart(self):
        for name in case_names():
            lay = wide_layout(name)
            segs = {k: R.seg_list(v) for k, v in lay.geo["paths"].items()}
            cross, close = R.line_conflicts(segs)
            with self.subTest(case=name):
                self.assertEqual(cross, [])
                self.assertEqual(close, [])
                self.assertEqual(lay.failed, [])

    def test_drawn_lines_are_the_routed_lines(self):
        for name in case_names():
            lay = wide_layout(name)
            f = [x for p, m, x in R.render(load_contract(name, "contract.good.json"), case_dir(name),
                                           with_layout=True)[1] if p == "fig-flow" and m == "wide"][0]
            drawn = {(round(s[0], 1), round(s[1], 1), round(s[2], 1), round(s[3], 1)) for s in f.segs}
            with self.subTest(case=name):
                for edge in lay.edges:
                    p = list(lay.geo["paths"][edge["id"]])
                    lay.connect_decisions(p, edge)
                    for s in R.seg_list(p):
                        self.assertIn(tuple(round(v, 1) for v in s), drawn)

    def test_lines_back_go_round_the_outside(self):
        for name in case_names():
            lay = wide_layout(name)
            g = lay.geo
            top = g["row_y"][0]
            last = len(lay.rows) - 1
            bottom = g["row_y"][last] + g["row_h"][last]
            for e in lay.edges:
                if e.get("kind") != "return":
                    continue
                with self.subTest(case=name, edge=e["id"]):
                    hs = [s for s in R.seg_list(g["paths"][e["id"]]) if s[1] == s[3]]
                    self.assertTrue(any(s[1] < top or s[1] > bottom for s in hs))

    def test_condition_labels_sit_near_the_start(self):
        for name in case_names():
            lay = wide_layout(name)
            for eid, ((x, y), lines) in lay.labels.items():
                path = lay.geo["paths"][eid]
                total = sum(abs(s[2] - s[0]) + abs(s[3] - s[1]) for s in R.seg_list(path))
                w = max(R.text_width(t) for t in lines)
                h = len(lines) * R.LH
                run_len, near = 0, None
                for s in R.seg_list(path):
                    seglen = abs(s[2] - s[0]) + abs(s[3] - s[1])
                    if R.rect_hit(s, (x - 9, y - 9, w + 18, h + 18), 0.0):
                        near = run_len
                        break
                    run_len += seglen
                with self.subTest(case=name, edge=eid):
                    self.assertIsNotNone(near)
                    self.assertLessEqual(near, max(total * 0.5, 60))

    def test_order_the_sources_give(self):
        c = good()
        edges = {e["id"]: e for e in c["picture"]["service_flow"]["edges"]}
        steps = {s["id"]: s for s in c["picture"]["service_flow"]["steps"]}
        self.assertEqual(edges["FLOW-11"]["from"], "STEP-9")          # extension after the tool is picked up
        self.assertEqual(steps["STEP-9"]["kind"], "end")
        self.assertTrue(any(r.startswith("DEC-") and by(c["decisions"], r)["status"] == "proposed"
                            for r in edges["FLOW-11"]["refs"]))         # how one gets there is a proposal
        self.assertIn("예약자가 있을 때", edges["FLOW-14"]["label"])
        self.assertEqual(steps[edges["FLOW-12"]["to"]]["kind"], "end")  # rejected, no other date
        a = good("async-processing")
        self.assertEqual(by(a["picture"]["service_flow"]["edges"], "FLOW-9")["from"], "STEP-5")
        lay = wide_layout(KO)
        self.assertGreater(lay.rank["STEP-14"], lay.rank["STEP-9"])
        self.assertEqual(lay.rank["STEP-11"], lay.rank["STEP-9"])

    def test_first_screen_height_proxy(self):
        """Head, picture 1 and key in 800 px: the picture's own height. A look at the page in a browser is the real check."""
        for name in case_names():
            with self.subTest(case=name):
                self.assertLessEqual(wide_layout(name).total, 540)


class F4Meanings(unittest.TestCase):
    def test_no_thick_dashed_line_and_task_lines_are_not_dashed(self):
        for name in case_names():
            html = page(name)
            with self.subTest(case=name):
                self.assertNotIn("ln main dash", html)
                self.assertNotIn("ln dash", section(html, "tasks"))

    def test_key_lists_only_what_picture_1_draws(self):
        for name in case_names():
            sec = section(page(name), "fig-flow")
            key = sec[sec.index('<ul class="key"'):]
            c = load_contract(name, "contract.good.json")
            outside = any(s["kind"] == "outside" for s in c["picture"]["service_flow"]["steps"])
            with self.subTest(case=name):
                self.assertEqual("bx out" in key, outside)
                self.assertNotIn("A10 3", key)  # no cylinder: picture 1 stores nothing
                self.assertEqual("ln dash" in key, "ln dash" in sec[:sec.index('<ul class="key"')])

    def test_every_end_is_a_rounded_box(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            steps = c["picture"]["service_flow"]["steps"]
            f = [x for p, m, x in R.render(c, case_dir(name), with_layout=True)[1]
                 if p == "fig-flow" and m == "wide"][0]
            out = set()
            for s in c["picture"]["service_flow"]["steps"]:
                if not [e for e in c["picture"]["service_flow"]["edges"] if e["from"] == s["id"]]:
                    out.add(s["id"])
            with self.subTest(case=name):
                for sid in out:
                    self.assertEqual(by(steps, sid)["kind"], "end", sid)
                pills = sum(1 for b in f.boxes if b[0] == "pill")
                self.assertEqual(pills, sum(1 for s in steps if s["kind"] in ("start", "end")))


class F5Narrow(unittest.TestCase):
    def test_reading_direction_and_normal_path(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            html = page(name, c)
            sec = section(html, "fig-flow")
            L = R.LABELS[R.detect_lang(c)]
            ctx = ctx_of(name, c)
            chain = R.flow_model(ctx)["chain"]
            with self.subTest(case=name):
                self.assertIn('<span class="note in">%s</span>' % R.esc(L["fig1_note_narrow"]), sec)
                self.assertIn('<span class="note iw">%s</span>' % R.esc(L["fig1_note"]), sec)
                m = re.search(r'<p class="chain only-narrow"><b>[^<]*</b>: (.*?)</p>', sec)
                self.assertTrue(m)
                steps = [re.sub(r'<span class="nb">\d+</span>', "", x)
                         for x in htmllib.unescape(m.group(1)).split(" \u2192 ")]
                self.assertEqual(steps, [ctx.step_label(s) for s in chain])
                self.assertLess(sec.index("chain only-narrow"), sec.index("<svg"))
        self.assertIn("위에서 아래로 읽습니다", R.LABELS["ko"]["fig1_note_narrow"])


class F6DataLinks(unittest.TestCase):
    def test_results_corrections_and_deletions_are_drawn(self):
        mv = good()["picture"]["data_flows"]
        self.assertTrue(any(m["from"] == "LANE-3" and m["to"] == "PART-17" for m in mv))
        a = good("async-processing")["picture"]["data_flows"]
        self.assertTrue(any(m["from"] == "LANE-1" and m["to"] == "PART-13" and "Corrected" in m["label"] for m in a))
        deletes = [m["to"] for m in a if "DEC-6" in m["refs"]]
        self.assertEqual(sorted(deletes), ["PART-12", "PART-13"])
        mu = good("multi-step-application")["picture"]["data_flows"]
        self.assertTrue(any(m["to"] == "PART-17" for m in mu))

    def test_store_without_input_and_unconnected_participant(self):
        c = good()
        c["picture"]["data_flows"] = [m for m in c["picture"]["data_flows"] if m["to"] != "PART-17"]
        self.assertIn(("STORE_WITHOUT_INPUT", "PART-17"), warns(c))
        c = good()
        c["picture"]["data_flows"] = [m for m in c["picture"]["data_flows"] if "LANE-3" not in (m["from"], m["to"])]
        self.assertIn(("PARTICIPANT_UNCONNECTED", "LANE-3"), warns(c))
        for name in case_names():
            self.assertEqual(warns(good(name), name), [])

    def test_list_held_by_a_person_is_not_a_store(self):
        f = [x for p, m, x in R.render(good(), case_dir(KO), with_layout=True)[1]
             if p == "fig-data" and m == "wide"][0]
        self.assertEqual(sum(1 for b in f.boxes if b[0] == "cyl"), 1)
        self.assertIn("질문 8, 기획 필요", " ".join(t[4] for t in f.texts))


class F7Links(unittest.TestCase):
    def test_every_link_has_a_target(self):
        for path in sorted(os.listdir(EXAMPLES)):
            if os.path.isdir(os.path.join(EXAMPLES, path)):
                continue  # a finished example in its own folder (examples/pet-vaccination-ko, tests/test_v.py)
            with open(os.path.join(EXAMPLES, path), encoding="utf-8") as f:
                html = f.read()
            ids = set(re.findall(r' id="([^"]+)"', html))
            hrefs = set(re.findall(r'href="#([^"]+)"', html))
            with self.subTest(example=path):
                self.assertEqual(sorted(hrefs - ids), [])
        # 8 pages of the good and Walk-defective contracts, and 2 round-2 pages. The rest are the
        # hand-offs (.md and .json), which are not pages, and 2 pages with observations.
        self.assertEqual(len([f for f in os.listdir(EXAMPLES) if f.endswith(".html")]), 17)

    def test_id_table_has_no_empty_description(self):
        for name in case_names():
            html = page(name)
            table = html[html.index('id="ids"'):html.index("</table>", html.index('id="ids"'))]
            with self.subTest(case=name):
                self.assertNotRegex(table, r"<td>[^<]*: </td>")

    def test_step_opens_the_task_of_its_role(self):
        sec = section(page(KO), "fig-flow")
        sec = sec[sec.index('class="fig flow1 wide"'):]
        i = sec.index("승인할지")
        self.assertEqual(re.findall(r'<a href="([^"]+)">', sec[:i])[-1], "#TASK-3")

    def test_task_target_is_the_detail_section(self):
        html = page(KO)
        for t in ("TASK-1", "TASK-2", "TASK-3"):
            self.assertRegex(html, r'<section class="flow-detail" id="%s"><h3>' % t)

    def test_hand_off_only_on_its_screens(self):
        for name in case_names():
            c = load_contract(name, "contract.good.json")
            html = page(name, c)
            for h in c["design"]["handoff_points"]:
                for scr in c["walk"]["components"]["screens"]:
                    card = html.split('<div class="card" id="%s">' % scr["id"], 1)[1].split("</div>", 1)[0]
                    with self.subTest(case=name, screen=scr["id"]):
                        self.assertEqual(R.esc(h["description"]) in card, scr["id"] in h["screens"])


class F8ContentAndWords(unittest.TestCase):
    def test_every_counted_hypothesis_is_in_picture_4(self):
        for name in case_names():
            ctx = ctx_of(name)
            sec = section(page(name), "fig-intent")
            with self.subTest(case=name):
                for i in range(1, len(ctx.hyp_cards()) + 1):
                    self.assertIn('href="#h%d"' % i, sec)
        c = good("multi-step-application")
        by(c["picture"]["intent_links"], "LINE-9")["rule"]["refs"] = ["DEC-1"]
        by(c["picture"]["intent_links"], "LINE-9")["refs"] = []
        by(c["picture"]["intent_links"], "LINE-9")["alignment"] = "aligned"
        self.assertEqual(codes(c, "multi-step-application"), [("HYPOTHESIS_NOT_PICTURED", "HYP-1", None)])

    def test_named_gaps_are_filled(self):
        mu = good("multi-step-application")
        backend = [it["label"] for it in mu["picture"]["structure"]["backend"]]
        self.assertIn("Other gardens on file", backend)
        self.assertIn("5 minutes", visible(section(page("multi-step-application"), "fig-intent")))
        self.assertEqual(by(good()["decisions"], "DEC-4")["status"], "proposed")

    def test_hard_words_are_gone(self):
        for name in case_names():
            text = visible(body(page(name)))
            with self.subTest(case=name):
                for w in ("디자인 자산 묶음", "기본 최소 토큰", "가설에 기댐", "과업별 상세", "Design asset bundle",
                          "minimal default tokens", "rests on an assumption"):
                    self.assertNotIn(w, text)

    def test_question_titles_are_one_sentence(self):
        for name in case_names():
            q = section(page(name), "questions")
            for title in re.findall(r'<div class="q" id="[qhp]\d+"><h3>([^<]*)</h3>', q):
                with self.subTest(case=name, title=title):
                    t = re.sub(r"^(\S+ )?\d+\. ", "", htmllib.unescape(title))
                    self.assertLessEqual(len(re.findall(r"[.?!\u3002](\s|$)", t)), 1, t)
        mis = by(good("multi-step-application")["walk"]["mismatches"], "MIS-4")
        self.assertTrue(mis["question"].endswith("?"))


if __name__ == "__main__":
    unittest.main()
