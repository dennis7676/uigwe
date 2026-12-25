"""Round presentation keeps navigation, provenance and step counts coherent."""
import json
import re
import unittest
from pathlib import Path
from helpers import ROOT, SCRIPTS
import sys
sys.path.insert(0, SCRIPTS)
import render_contract as R
import question_round as Q


class Presentation(unittest.TestCase):
    def setUp(self):
        self.base = Path(ROOT, 'examples/pet-vaccination-ko')
        self.contract = json.loads((self.base / 'contract.json').read_text())

    def test_round_navigation_and_full_options_are_outside_closed_details(self):
        page = R.render(self.contract, str(self.base))
        cards = re.findall(r'<article class="exec-decision".*?</article>', page, re.S)
        self.assertEqual(len(cards), len(Q.plan(self.contract)['ask']))
        for card, question in zip(cards, Q.plan(self.contract)['ask']):
            self.assertIn(R.esc(question['question']), card)
            self.assertIn('<fieldset class="choices">', card)
            self.assertNotIn('<details><summary>선택지', card)
            for option in question['options']:
                self.assertIn(R.esc(option), card)
        self.assertIn('id="round-prev"', page)
        self.assertIn('id="round-next"', page)
        self.assertIn('class="map-assumption"', cards[0])

    def test_round_delta_uses_snapshot_and_never_guesses_missing_history(self):
        import start_scope as S
        import round_history as H
        judgment = S.judge(self.contract)
        steps = [s for s in judgment['steps'] if not s['outside']]
        prior = [dict(id=s['id'], label=s['label'], verdict=s['verdict'], reasons=[]) for s in steps]
        ready = next(s for s in steps if s['verdict'] in S.STARTABLE)
        held = next(s for s in steps if s['verdict'] not in S.STARTABLE)
        next(s for s in prior if s['id'] == ready['id'])['verdict'] = 'answer'
        next(s for s in prior if s['id'] == held['id'])['verdict'] = 'ready'
        rnd = dict(number=1, asked_version=1, version=2, asked=[], changes=[], previous_scope=prior,
                   previous_questions=['OPEN-1'])
        self.contract['rounds'] = [rnd]
        summary = H.summary(self.contract, judgment, 'ko')
        self.assertIn(ready['label'], summary)
        self.assertIn(held['label'], summary)
        self.assertIn(held['reasons'][0]['text'], summary)
        self.assertEqual(H.question_origin(self.contract, 'OPEN-1', 'ko'), '이월 질문')
        self.assertEqual(H.question_origin(self.contract, 'OPEN-3', 'ko'), '새 질문')
        del rnd['previous_scope']
        self.assertNotIn('새로 착수 가능', H.summary(self.contract, judgment, 'ko'))
        page = R.render(self.contract, str(self.base))
        self.assertIn('round-continuity', page.split('</header>', 1)[0])

    def test_question_markers_form_mapping_and_in_service_count(self):
        import start_scope as S
        page = R.render(self.contract, str(self.base))
        asked = Q.plan(self.contract)['ask']
        for candidate in asked:
            kind, number = Q.page_number(self.contract, candidate)
            key = ('P' if kind == 'proposal' else 'Q') + str(number)
            self.assertIn('for="select-' + key.lower() + '"', page)
            self.assertIn(('질문 ' if kind == 'question' else '제안 ') + str(number), page)
            self.assertIn('답안 항목 %d' % candidate['n'], page)
        count = S.judge(self.contract)['steps_judged']
        self.assertIn('%d단계 상세 판정표' % count, page)
        self.assertIn('찬 막대는 기획 필요, 빈 막대는 선택 필요', page)
        self.assertIn('이번 회차는 중요도 순', page)

    def test_figures_have_independent_drawers_and_defaults_are_not_waits(self):
        from html.parser import HTMLParser
        class Drawers(HTMLParser):
            def __init__(self):
                super().__init__()
                self.stack = []
                self.parents = {}
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag == 'details':
                    self.stack.append(attrs.get('class', ''))
                if attrs.get('id') in ('fig-flow', 'fig-structure', 'fig-data', 'fig-intent'):
                    self.parents[attrs['id']] = self.stack.count('brief-drawer')
            def handle_endtag(self, tag):
                if tag == 'details':
                    self.stack.pop()
        page = R.render(self.contract, str(self.base))
        parser = Drawers()
        parser.feed(page)
        self.assertEqual(list(parser.parents.values()), [1, 1, 1, 1])
        self.assertIn('<summary>회차 기록</summary>', page)
        self.assertIn('<summary>원문 근거</summary>', page)
        self.assertIn('기본값: 제안', page)
        self.assertNotIn('임원 30초 요약', page)
        self.assertNotIn('대장 보기', page)
