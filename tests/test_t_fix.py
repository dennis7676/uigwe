"""Regression contracts for eight fixes of the question page."""
import copy
import json
import re
import shutil
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path
from types import SimpleNamespace

from helpers import ROOT
import answer_application
import apply_answers
import check_contract as C
import question_round as Q
import record_answers
import render_contract as R
import start_scope as S


class Element:
    def __init__(self, tag='', attrs=()):
        self.tag, self.attrs, self.children = tag, dict(attrs), []

    def descendants(self, tag=None, cls=None):
        result = []
        for child in self.children:
            if isinstance(child, Element):
                if (tag is None or child.tag == tag) and (cls is None or cls in child.attrs.get('class', '').split()):
                    result.append(child)
                result.extend(child.descendants(tag, cls))
        return result

    def text(self):
        return ''.join(c.text() if isinstance(c, Element) else c for c in self.children)


class Tree(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.root = Element()
        self.stack = [self.root]
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        node = Element(tag, attrs)
        self.stack[-1].children.append(node)
        if tag not in ('area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'):
            self.stack.append(node)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                break

    def handle_data(self, text):
        self.stack[-1].children.append(text)


class FixRegressions(unittest.TestCase):
    def setUp(self):
        self.base = Path(ROOT, 'examples/pet-vaccination-ko')
        self.contract = json.loads((self.base / 'contract.option-outcomes.json').read_text())

    def test_f1_each_option_contains_its_five_outcomes(self):
        root = Tree(R.render(self.contract, str(self.base))).root
        lists = root.descendants('ul', 'option-effects')
        self.assertTrue(lists)
        for group in lists:
            items = [n for n in group.children if isinstance(n, Element) and n.tag == 'li']
            self.assertEqual(len(items), len(self.contract['open_items'][0]['options']))
            for item, outcome in zip(items, self.contract['open_items'][0]['option_outcomes']):
                panels = item.descendants(cls='option-outcome')
                self.assertEqual(len(panels), 1)
                self.assertEqual(len(panels[0].descendants('dt')), 5)
                self.assertIn(outcome['storage'], panels[0].text())
                self.assertIn(outcome['screens'], panels[0].text())
        self.assertEqual(root.descendants('li', 'option-outcome'), [])

    def test_f2_self_and_same_unit_followups_are_rejected(self):
        import option_outcomes
        mismatch = dict(id='MIS-1', status='open', kind='options', severity='critical',
                        handling={'planning': {'open_item': 'OPEN-1'}})
        self.contract['walk']['mismatches'] = [mismatch]
        for origin, target in [('OPEN-1', 'OPEN-1'), ('OPEN-1', 'MIS-1'), ('MIS-1', 'OPEN-1')]:
            with self.subTest(origin=origin, target=target):
                c = copy.deepcopy(self.contract)
                obj = Q.index(c)[origin]
                obj['option_outcomes'] = copy.deepcopy(c['open_items'][0]['option_outcomes'])
                if origin.startswith('MIS-'):
                    obj['handling']['small_test'] = {'options': ['A', 'B']}
                obj['option_outcomes'][0]['raises'] = [target]
                issues = option_outcomes.errors(c)
                self.assertTrue(any(v['item'] == origin and v['code'] == 'OPTION_OUTCOMES_INVALID' for v in issues))

    def test_f2_reopening_previous_or_current_decision_requests_review(self):
        for same_round in (False, True):
            with self.subTest(same_round=same_round):
                c = copy.deepcopy(self.contract)
                target = c['open_items'][1]
                if same_round:
                    target.pop('default_proposal', None)
                    target.update(kind='options', options=['Send once', 'Send twice'],
                                  option_effects=['One reminder', 'Two reminders'], recommendation='Send once',
                                  severity='critical', start_impact={'level': 'core', 'reason': 'Reminder choice'})
                    asked = Q.plan(c)['ask']
                    self.assertEqual(len(asked), 2)
                    first, later = [Q.index(c)[q['id']] for q in asked]
                    later['option_outcomes'] = [dict(storage='Unchanged', screens='Unchanged',
                        raises=[first['id']], adds_steps=[]) for _ in later['options']]
                    first.pop('option_outcomes', None)
                    target = first
                else:
                    target.update(status='resolved', resolved_by='DEC-9')
                    c['open_items'][0]['option_outcomes'][0]['raises'] = [target['id']]
                form = Q.form_text(c, Q.plan(c)).replace('고른 안:', '고른 안: 1')
                record = record_answers.record(c, form, 'answers-round-1.md')
                updated, _, review = answer_application.build(c, record)
                reopened = Q.index(updated)[target['id']]
                decision = (updated['rounds'][-1]['changes'][0]['decisions'][0] if same_round else 'DEC-9')
                self.assertEqual(reopened['status'], 'open')
                self.assertNotIn('resolved_by', reopened)
                self.assertTrue(any(line.startswith(decision + ':') for line in review), review)
                self.assertEqual(updated['rounds'][-1]['agent_review'], review)
                expected_status = 'decided' if same_round else Q.index(c)[decision]['status']
                self.assertEqual(Q.index(updated)[decision]['status'], expected_status)

    def test_f5_summary_counts_match_scope_for_all_valid_contracts(self):
        paths = sorted(Path(ROOT, 'examples').rglob('contract*.json'))
        paths += sorted(Path(ROOT, 'evals/cases').glob('*/contract*.json'))
        checked = 0
        for path in paths:
            c = json.loads(path.read_text())
            if C.check(c, str(path.parent))['exit_code']:
                continue
            checked += 1
            for lang in ('ko', 'en'):
                with self.subTest(path=str(path.relative_to(ROOT)), lang=lang):
                    ctx = R.Ctx(c, str(path.parent), lang, C.check(c, str(path.parent)))
                    summary = R.agg_flow(ctx, SimpleNamespace(parts=[]))
                    judgment = S.judge(c)
                    match = re.match(r'단계 (\d+)개' if lang == 'ko' else r'(\d+) steps', summary)
                    self.assertEqual(int(match[1]), judgment['steps_judged'])
                    outside = len(judgment['outside'])
                    phrase = ('서비스 밖 단계 %d개' if lang == 'ko' else '%d steps outside the service') % outside
                    if outside:
                        self.assertIn(phrase, summary)
                    else:
                        self.assertNotIn('서비스 밖' if lang == 'ko' else 'outside', summary)
        self.assertGreater(checked, 0)

    def test_f6_one_ledger_link_and_no_colon_after_radio(self):
        root = Tree(R.render(self.contract, str(self.base))).root
        cards = root.descendants('article', 'exec-decision')
        self.assertTrue(cards)
        for card in cards:
            target = '#' + card.attrs['id'].removeprefix('brief-')
            links = card.descendants('a')
            self.assertEqual(sum(a.attrs.get('href') == target for a in links), 1)
            self.assertEqual(sum(a.attrs.get('href') == '#round-form' for a in links), 1)
        for item in root.descendants('li'):
            for i, child in enumerate(item.children[:-1]):
                if isinstance(child, Element) and child.attrs.get('class') == 'answer-choice':
                    following = item.children[i + 1]
                    self.assertFalse(isinstance(following, str) and following.lstrip().startswith(':'))

    def test_f7_visual_pins_show_question_prefix(self):
        root = Tree(R.render(self.contract, str(self.base))).root
        pins = root.descendants(cls='exec-pin')
        self.assertTrue(pins)
        for pin in pins:
            visible = ''.join(c for c in pin.children if isinstance(c, str)).strip()
            self.assertEqual(visible, pin.attrs['for'].removeprefix('select-').upper())
            self.assertRegex(visible, r'^Q\d+$')
            flow = next(label for label in root.descendants(cls='flow-pin')
                        if label.attrs['for'] == pin.attrs['for'])
            self.assertEqual(pin.descendants(cls='visually-hidden')[0].text(),
                             flow.descendants(cls='visually-hidden')[0].text())

    def test_f8_empty_application_writes_nothing_and_allows_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            shutil.copyfile(self.base / 'prd.md', base / 'prd.md')
            path, reply = base / 'contract.json', base / 'reply.txt'
            path.write_text(json.dumps(self.contract, ensure_ascii=False))
            empty = Q.form_text(self.contract, Q.plan(self.contract))
            reply.write_text(empty)
            before = {p.name: p.read_bytes() for p in base.iterdir()}
            with self.assertRaisesRegex(ValueError, 'No answered items'):
                apply_answers.apply(path, reply)
            self.assertEqual({p.name: p.read_bytes() for p in base.iterdir()}, before)
            reply.write_text(empty.replace('고른 안:', '고른 안: 1'))
            updated, _, _ = apply_answers.apply(path, reply)
            self.assertEqual(updated['version']['number'], 2)
