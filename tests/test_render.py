"""The Illustrate page: structure, the four pictures, readable text and picture layout."""
import copy
import html as htmllib
import os
import re
import subprocess
import sys
import unittest

from helpers import ROOT, SCRIPTS, case_dir, case_names, check_contract, load_contract, unseen

import render_contract as R  # noqa: E402

KINDS = ("contract.good.json", "contract.walk-defective.json")
EXAMPLES = os.path.join(ROOT, "examples")
SECTIONS = ["top", "questions", "overview", "fig-flow", "tasks", "fig-structure", "fig-data", "fig-intent",
            "screens", "evidence", "scope"]
FIGS = ["fig-flow", "fig-structure", "fig-data", "fig-intent"]


def rendered(name, file_name="contract.good.json", contract=None, layout=False):
    c = contract if contract is not None else load_contract(name, file_name)
    return R.render(c, case_dir(name), with_layout=layout)


def section(page, sid):
    start = page.index('id="%s"' % sid)
    nxt = [page.index('id="%s"' % s, start + 1) for s in SECTIONS
           if 'id="%s"' % s in page and page.index('id="%s"' % s) > start]
    end = min(nxt) if nxt else len(page)
    return page[start:end]


def visible_text(fragment):
    fragment = re.sub(r"<style>.*?</style>", " ", fragment, flags=re.S)
    fragment = re.sub(r"<title>.*?</title>", " ", fragment, flags=re.S)
    return htmllib.unescape(re.sub(r"<[^>]+>", " ", fragment))


def body_without_evidence(page):
    head, _, _ = page.partition('<section id="evidence">')
    head = head.split("<body>", 1)[1]
    return visible_text(head)


def good_cases():
    return case_names()


class Determinism(unittest.TestCase):
    def test_same_bytes_twice(self):
        for name in good_cases():
            with self.subTest(case=name):
                self.assertEqual(rendered(name), rendered(name))

    def test_examples_are_current(self):
        for name in good_cases():
            if unseen(name):
                # An unseen case has no example page, so a first-time run cannot read its sentences there.
                self.assertFalse([f for f in os.listdir(EXAMPLES) if f.startswith(name + ".")], name)
                continue
            for k in KINDS:
                path = os.path.join(EXAMPLES, "%s.%s.html" % (name, k.split(".")[1]))
                with self.subTest(example=path):
                    with open(path, encoding="utf-8") as f:
                        self.assertEqual(f.read(), rendered(name, k))

    def test_command_line(self):
        script = os.path.join(SCRIPTS, "render_contract.py")
        path = os.path.join(case_dir("tool-lending-ko"), "contract.good.json")
        proc = subprocess.run([sys.executable, script, path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(proc.stdout.decode("utf-8"), rendered("tool-lending-ko"))


class SelfContained(unittest.TestCase):
    def test_hashed_script_and_no_outside_request(self):
        for name in good_cases():
            for k in KINDS:
                with self.subTest(case=name, contract=k):
                    page = rendered(name, k)
                    self.assertIn("connect-src 'none'", page)
                    self.assertIn("script-src 'sha256-", page)
                    self.assertNotRegex(page, r"(src|href)=\"(https?:)?//")
                    self.assertNotIn("@import", page)
                    self.assertNotRegex(page, r"url\(")

    def test_light_and_dark(self):
        self.assertIn("prefers-color-scheme: dark", R.CSS)
        self.assertIn('content="light dark"', rendered("explainer-page"))

    def test_no_shadow_and_no_animation(self):
        for word in ("shadow", "filter", "animation", "transition", "@keyframes"):
            self.assertNotIn(word, R.CSS)

    def test_language(self):
        ko = rendered("tool-lending-ko")
        self.assertIn('<html lang="ko">', ko)
        self.assertIn("서비스 전체 흐름", ko)
        for name in ("async-processing", "explainer-page", "multi-step-application"):
            with self.subTest(case=name):
                page = rendered(name)
                self.assertIn('<html lang="en">', page)
                self.assertIsNone(R.HANGUL.search(page))

    def test_old_format_is_rejected(self):
        c = load_contract("explainer-page", "contract.good.json")
        self.assertEqual(c["contract_format"], "uigwe-contract/0.3")
        for old in ("uigwe-contract/0.1", "uigwe-contract/0.2"):
            c["contract_format"] = old
            r = check_contract.check(c, case_dir("explainer-page"))
            self.assertEqual([v["code"] for v in r["violations"]], ["SCHEMA_ERROR"])


class PageOrder(unittest.TestCase):
    def test_sections_in_order(self):
        for name in good_cases():
            with self.subTest(case=name):
                page = rendered(name)
                pos = [page.index('id="%s"' % s) for s in SECTIONS]
                self.assertEqual(pos, sorted(pos))

    def test_overview_and_figure_details_folded(self):
        page = rendered("tool-lending-ko")
        drawers = {"fig-flow": ("key-details",), "fig-structure": ("arch-surroundings", "arch-routes"),
                   "fig-data": ("data-sequence",), "fig-intent": ("intent-details",)}
        for sid, expected in drawers.items():
            figure = section(page, sid).split("</section>", 1)[0]
            self.assertEqual(tuple(re.findall(r'<details class="([^"]+)">', figure)), expected)
        # the cards of the questions are folded under the one-line list
        self.assertIn('<details class="cards">', section(page, "questions"))
        self.assertRegex(section(page, "tasks"), r'<section class="flow-detail" id="TASK-1"><h3>')
        for sid in ("screens", "evidence"):
            sec = section(page, sid)
            self.assertTrue(sec.split(">", 1)[1].startswith('<details class="sec">'), sid)
        self.assertNotRegex(page, r"<details[^>]* open")

    def test_contents_links(self):
        page = rendered("tool-lending-ko")
        nav = page.split('<nav class="ov"', 1)[1].split('</nav>', 1)[0]
        # the overview links every picture section and the questions; the folded sections follow them
        for sid in ("fig-flow", "tasks", "questions", "fig-structure", "fig-data", "fig-intent"):
            self.assertIn('href="#%s"' % sid, nav)

    def test_head_marks_and_counts(self):
        c = load_contract("tool-lending-ko", "contract.good.json")
        head = section(rendered("tool-lending-ko"), "overview")
        for fact in c["picture"]["facts"]:
            self.assertIn("<li>%s</li>" % R.esc(fact["label"]), head)
        self.assertIn("질문 8건(기획 필요 5건, 선택 필요 3건), 확인할 가설 1건, 확인할 제안 6건이 있습니다.",
                      visible_text(head))

    def test_failing_contract_says_so_in_the_head(self):
        head = visible_text(section(rendered("tool-lending-ko", "contract.walk-defective.json"), "overview"))
        self.assertIn("계약 검사에서 문제", head)


class ReadableText(unittest.TestCase):
    """V2: no internal id, prefix legend or checker code outside the evidence section."""

    def test_no_ids_or_codes_in_the_body(self):
        for name in good_cases():
            for k in KINDS:
                with self.subTest(case=name, contract=k):
                    text = body_without_evidence(rendered(name, k))
                    self.assertEqual(re.findall(r"\b[A-Z]{2,5}-\d+\b", text), [])
                    self.assertEqual(re.findall(r"\b[A-Z]+(?:_[A-Z]+)+\b", text), [])
                    for prefix in ("REQ", "DEC", "OPEN", "HYP", "MIS", "TASK", "STEP", "XP"):
                        self.assertNotRegex(text, r"\b%s\b" % prefix)

    def test_ids_are_kept_in_the_evidence(self):
        page = rendered("tool-lending-ko")
        ev = visible_text(page[page.index('<section id="evidence">'):])
        for oid in ("REQ-1", "DEC-9", "EX-1", "OPEN-3", "STEP-6"):
            self.assertIn(oid, ev)
        self.assertIn("sha256:", ev)

    def test_no_long_dash_or_middle_dot(self):
        for name in good_cases():
            with self.subTest(case=name):
                text = body_without_evidence(rendered(name))
                for ch in ("\u00b7", "\u2014", "\u2013"):
                    self.assertNotIn(ch, text)
        for lang in R.LABELS.values():
            for v in lang.values():
                if isinstance(v, str):
                    for ch in ("\u00b7", "\u2014", "\u2013"):
                        self.assertNotIn(ch, v)


def figs(name, file_name="contract.good.json", contract=None):
    _, fs = rendered(name, file_name, contract, layout=True)
    return fs


def fig_of(name, place, mode):
    return [f for p, m, f in figs(name) if p == place and m == mode][0]


class Picture1(unittest.TestCase):
    def test_every_question_is_placed_in_the_flow(self):
        """V6: every open question has a badge in picture 1 that links to its card, in both widths."""
        for name in good_cases():
            with self.subTest(case=name):
                c = load_contract(name, "contract.good.json")
                page = rendered(name)
                sec = section(page, "fig-flow")
                ctx = R.Ctx(c, case_dir(name), R.detect_lang(c), check_contract.check(c, case_dir(name)))
                units = ctx.units()
                self.assertTrue(units)
                svgs = re.findall(r"<svg class=\"fig flow1 (?:wide|narrow)\".*?</svg>", sec, flags=re.S)
                self.assertEqual(len(svgs), 2)
                for u in units:
                    # a tag shared by several numbers links its words to its first number, so count per picture
                    for svg in svgs:
                        self.assertIn('href="#q%d"' % u["n"], svg, u["id"])
                    self.assertIn('id="q%d"' % u["n"], section(page, "questions"))

    def test_badges_say_choice_or_planning(self):
        raw = section(rendered("tool-lending-ko"), "fig-flow")
        sec = visible_text(raw)
        # one tag per kind under a step; the shape tells the kind and the key spells it out
        self.assertRegex(sec, r"4\s+선택")
        self.assertIn("기획", sec)
        self.assertIn("기획 필요", visible_text(raw[raw.index('<ul class="key"'):]))
        self.assertIn("선택 필요", visible_text(raw[raw.index('<ul class="key"'):]))

    def test_cards_put_critical_first_and_link_back(self):
        q = section(rendered("tool-lending-ko"), "questions")
        cards = re.findall(r'<div class="q" id="q(\d+)">(.*?)</div>', q, flags=re.S)
        # Display numbers follow the ledger: the critical questions 1, 3 and 5 come first.
        self.assertEqual([n for n, _ in cards], ["1", "3", "5", "2", "4", "6", "7", "8"])
        for n, body in cards:
            self.assertIn('href="#fig-flow"', body)
        crit = [i for i, (_, body) in enumerate(cards) if "먼저 정할 일" in body]
        self.assertEqual(crit, [0, 1, 2])  # the three critical questions come first

    def test_option_effects_are_shown_per_option(self):
        c = load_contract("tool-lending-ko", "contract.good.json")
        q = visible_text(section(rendered("tool-lending-ko"), "questions"))
        for o in c["open_items"]:
            for opt, eff in zip(o.get("options") or [], o.get("option_effects") or []):
                self.assertIn(opt, q)
                self.assertIn(eff, q)

    def test_steps_lanes_and_conditions_are_drawn(self):
        for name in good_cases():
            c = load_contract(name, "contract.good.json")
            flow = c["picture"]["service_flow"]
            for mode in ("wide", "narrow"):
                with self.subTest(case=name, mode=mode):
                    f = fig_of(name, "fig-flow", mode)
                    text = " ".join(t[4] for t in f.texts).replace("- ", "-")
                    for st in flow["steps"]:
                        self.assertIn(st["label"].split()[0], text)
                    for ln in flow["lanes"]:
                        self.assertIn(ln["label"].split()[0], text)
                    for e in flow["edges"]:
                        if e.get("label"):
                            self.assertIn(e["label"].split()[0], text)

    def test_main_path_is_one_thick_line(self):
        for name in good_cases():
            with self.subTest(case=name):
                m = R.flow_model(R.Ctx(load_contract(name, "contract.good.json"), case_dir(name), "en",
                                       {"violations": []}))
                f = fig_of(name, "fig-flow", "wide")
                mains = [p for p in f.parts if p.startswith('<path class="ln main')]
                self.assertEqual(len(mains), len(m["main"]))
                self.assertEqual(len(m["chain"]), len(m["main"]) + 1)

    def test_decision_has_a_diamond_and_outside_step_is_marked(self):
        f = fig_of("tool-lending-ko", "fig-flow", "wide")
        self.assertEqual(sum(1 for b in f.boxes if b[0] == "diamond"), 3)
        self.assertIn("서비스 밖", [t[4] for t in f.texts])
        # the start and the five ends (received, no other date, extended, cannot extend, normal end)
        self.assertEqual(sum(1 for b in f.boxes if b[0] == "pill"), 5)

    def test_nodes_hold_at_most_three_lines(self):
        for name in good_cases():
            for mode in ("wide", "narrow"):
                with self.subTest(case=name, mode=mode):
                    f = fig_of(name, "fig-flow", mode)
                    for kind, x, y, w, h in f.boxes:
                        if kind not in ("rect", "pill") or h < R.NODE_H - 1:
                            continue
                        inside = [t for t in f.texts if x <= t[0] and t[0] + t[2] <= x + w and y <= t[1]
                                  and t[1] + t[3] <= y + h]
                        self.assertLessEqual(len(inside), 3, [t[4] for t in inside])
                        self.assertFalse(any(t[4].endswith(R.ELLIPSIS) for t in inside), [t[4] for t in inside])

    def test_first_screen_height_estimate(self):
        """V1 proxy: head and picture 1 fit 800 px. A look at the page in a browser is the real check."""
        f = fig_of("tool-lending-ko", "fig-flow", "wide")
        self.assertLess(f.bottom, 560)


class Picture2(unittest.TestCase):
    def test_four_components_items_and_relations(self):
        for name in good_cases():
            c = load_contract(name, "contract.good.json")
            st = c["picture"]["structure"]
            for mode in ("wide", "narrow"):
                with self.subTest(case=name, mode=mode):
                    f = fig_of(name, "fig-structure", mode)
                    text = " ".join(t[4] for t in f.texts)
                    lang = R.detect_lang(c)
                    for part in R.STRUCTURE_PARTS:
                        self.assertIn(R.LABELS[lang]["zone"][part], text)
                        for it in st[part]:
                            self.assertIn(it["label"].split()[0], text)
                    if st["relations"]:
                        relations = fig_of(name, "fig-structure-relations", mode)
                        relation_text = " ".join(t[4] for t in relations.texts)
                        for rel in st["relations"]:
                            self.assertIn(rel["label"].split()[0], relation_text)

    def test_open_items_are_orange_with_words(self):
        page = rendered("tool-lending-ko")
        sec = section(page, "fig-structure")
        self.assertIn("질문 3, 기획 필요", visible_text(sec))
        self.assertIn('class="bx warn"', sec)
        self.assertIn("디자인 스튜디오가 맡는 범위", visible_text(sec))
        self.assertIn("제안 6, 확인 필요", visible_text(sec))

    def test_stores_are_cylinders(self):
        f = fig_of("tool-lending-ko", "fig-structure", "wide")
        stores = [it for it in load_contract("tool-lending-ko", "contract.good.json")["picture"]["structure"]["backend"]
                  if it.get("kind") == "store"]
        self.assertEqual(sum(1 for b in f.boxes if b[0] == "cyl"), len(stores))


class Picture3(unittest.TestCase):
    def test_every_movement_and_retention(self):
        """V4: what each movement carries, and how long each store keeps it, once per store."""
        for name in good_cases():
            c = load_contract(name, "contract.good.json")
            lang = R.detect_lang(c)
            stores = [it for part in R.STRUCTURE_PARTS for it in c["picture"]["structure"][part]
                      if it.get("kind") == "store" and any(it["id"] in (mv["from"], mv["to"])
                                                           for mv in c["picture"]["data_flows"])]
            for mode in ("wide", "narrow"):
                with self.subTest(case=name, mode=mode):
                    f = fig_of(name, "fig-data", mode)
                    text = " ".join(t[4] for t in f.texts)
                    for mv in c["picture"]["data_flows"]:
                        self.assertIn(mv["label"].split()[0], text)
                    undecided = [st for st in stores if st["retention"]["text"] == "undecided"]
                    for st in stores:
                        if st["retention"]["text"] != "undecided":
                            self.assertIn(st["retention"]["text"].split()[0], text)
                    word = R.LABELS[lang]["kept_undecided"]
                    self.assertEqual(text.count(word), len(undecided))

    def test_photo_and_text_are_traceable(self):
        text = " ".join(t[4] for t in fig_of("async-processing", "fig-data", "wide").texts)
        for word in ("Card photo", "Recognized text", "Corrected text", "Deleted 30 days"):
            self.assertIn(word.split()[0], text)


class Picture4(unittest.TestCase):
    def test_lines_by_alignment(self):
        for name in good_cases():
            with self.subTest(case=name):
                c = load_contract(name, "contract.good.json")
                sec = section(rendered(name), "fig-intent")
                text = visible_text(sec)
                links = c["picture"]["intent_links"]
                for ln in links:
                    self.assertIn(ln["note"].split()[0], text)
                order = [ln["alignment"] for ln in R.intent_lines(R.Ctx(c, case_dir(name), "en", {"violations": []}))]
                self.assertEqual(order, sorted(order, key=lambda a: R.ALIGN_ORDER[a]))
                self.assertEqual(re.findall(r'class="intent-row" data-alignment="([^"]+)"', sec), order)
                self.assertEqual(sec.count('<dd>'), 3 * len(links))
                for ln in links:
                    for key in ("intent", "rule", "experience"):
                        self.assertIn(ln[key]["label"], text)


class Screens(unittest.TestCase):
    def test_screens_are_block_lists_not_mockups(self):
        """V8: no boxes drawn for screens; screens without blocks say so in one line."""
        for name in good_cases():
            with self.subTest(case=name):
                c = load_contract(name, "contract.good.json")
                page = rendered(name)
                lang = R.detect_lang(c)
                for scr in c["walk"]["components"]["screens"]:
                    card = page.split('<div class="card" id="%s">' % scr["id"], 1)[1].split("</div>", 1)[0]
                    self.assertNotIn("<svg", card)
                    self.assertIn(R.esc(scr["name"]), card)
                    for b in scr.get("blocks") or []:
                        self.assertIn(R.esc(b["label"]), card)
                    if not scr.get("blocks"):
                        self.assertIn(R.LABELS[lang]["screen_none"], card)

    def test_undecided_block_names_its_question(self):
        page = rendered("tool-lending-ko")
        card = page.split('<div class="card" id="SCR-1">', 1)[1].split("</div>", 1)[0]
        self.assertIn('href="#q3"', card)


class WithoutPicture(unittest.TestCase):
    def test_each_picture_says_it_has_no_material(self):
        c = copy.deepcopy(load_contract("tool-lending-ko", "contract.good.json"))
        del c["picture"]
        for scr in c["walk"]["components"]["screens"]:
            scr.pop("step", None)
        page = rendered("tool-lending-ko", contract=c)
        for sid in FIGS:
            self.assertIn("이 계약에는 그림 재료가 없습니다.", section(page, sid))
            self.assertNotIn("<svg", section(page, sid))
        for sid in ("tasks", "screens", "evidence"):
            self.assertIn('id="%s"' % sid, page)
        self.assertIn("<svg", section(page, "tasks"))


def segment_hits_box(seg, box, pad=0.5):
    x1, y1, x2, y2 = seg[:4]
    bx, by, bw, bh = box
    lo_x, hi_x = min(x1, x2), max(x1, x2)
    lo_y, hi_y = min(y1, y2), max(y1, y2)
    return lo_x < bx + bw - pad and hi_x > bx + pad and lo_y < by + bh - pad and hi_y > by + pad


def overlap(a, b, pad=1.0):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return min(ax + aw, bx + bw) - max(ax, bx) > pad and min(ay + ah, by + bh) - max(ay, by) > pad


class Layout(unittest.TestCase):
    """V7 and V10: orthogonal lines, no text over text or lines, inside the picture, narrow fits a phone."""

    def all_figs(self):
        for name in good_cases():
            for place, mode, f in figs(name):
                yield name, place, mode, f
        for place, mode, f in figs("tool-lending-ko", "contract.walk-defective.json"):
            yield "tool-lending-ko walk-defective", place, mode, f

    def test_lines_are_horizontal_or_vertical(self):
        for name, place, mode, f in self.all_figs():
            with self.subTest(case=name, place=place, mode=mode):
                diag = [s for s in f.segs if s[0] != s[2] and s[1] != s[3]]
                self.assertEqual(diag, [])

    def test_text_does_not_overlap_text(self):
        for name, place, mode, f in self.all_figs():
            with self.subTest(case=name, place=place, mode=mode):
                hits = []
                ts = f.texts
                for i in range(len(ts)):
                    for j in range(i + 1, len(ts)):
                        if overlap(ts[i][:4], ts[j][:4], 2):
                            hits.append((ts[i][4], ts[j][4]))
                self.assertEqual(hits, [])

    def test_text_does_not_sit_on_lines(self):
        for name, place, mode, f in self.all_figs():
            with self.subTest(case=name, place=place, mode=mode):
                hits = []
                for t in f.texts:
                    box = (t[0], t[1] + 3, t[2], t[3] - 6)
                    for s in f.segs:
                        if segment_hits_box(s, box):
                            hits.append((t[4], s))
                self.assertEqual(hits, [])

    def test_text_inside_the_picture(self):
        for name, place, mode, f in self.all_figs():
            with self.subTest(case=name, place=place, mode=mode):
                out = [t[4] for t in f.texts if t[0] < -0.5 or t[0] + t[2] > f.width + 0.5]
                self.assertEqual(out, [])

    def test_narrow_pictures_fit_a_phone(self):
        for name, place, mode, f in self.all_figs():
            if mode == "narrow":
                with self.subTest(case=name, place=place):
                    self.assertLessEqual(f.width, 358)

    def test_wide_pictures_fit_the_page(self):
        for name, place, mode, f in self.all_figs():
            if mode == "wide":
                with self.subTest(case=name, place=place):
                    self.assertLessEqual(f.width, R.WIDE)

    def test_picture_text_size(self):
        self.assertIn("svgtext{font-size:13px", R.CSS.replace(" ", ""))
        self.assertEqual(R.FS, 13)
        for name in good_cases():
            self.assertNotRegex(rendered(name), r'font-size="(\d|1[0-2])"')


if __name__ == "__main__":
    unittest.main()
