"""Option simulations reopen follow-ups and never change the current verdicts."""
import copy
import json
import unittest
from pathlib import Path
from helpers import ROOT, SCRIPTS
import sys
sys.path.insert(0, SCRIPTS)
import check_contract as C
import start_scope as S
import render_contract as R


class Outcomes(unittest.TestCase):
    def setUp(self):
        self.base = Path(ROOT, 'examples/pet-vaccination-ko')
        self.contract = json.loads((self.base / 'contract.option-outcomes.json').read_text())

    def test_option_specific_follow_up_holds_released_steps(self):
        before = copy.deepcopy(self.contract)
        results = S.option_judgments(self.contract, 'OPEN-1')
        self.assertGreater(results[0]['releases'], results[1]['releases'])
        self.assertEqual(self.contract, before)
        original = copy.deepcopy(before)
        del original['open_items'][0]['option_outcomes']
        self.assertEqual(S.judge(original)['steps'], S.judge(before)['steps'])
        self.assertEqual(C.check(before, str(self.base))['violations'], [])
        page = R.render(before, str(self.base))
        for row in results:
            self.assertIn(str(row['releases']) + '단계', page)

    def test_invalid_lengths_types_and_references_are_rejected(self):
        mutations = [lambda q: q['option_outcomes'].pop(),
                     lambda q: q['option_outcomes'][0].update(storage=' '),
                     lambda q: q['option_outcomes'][0].update(screens='x' * 1001),
                     lambda q: q['option_outcomes'][0].update(raises=['OPEN-999']),
                     lambda q: q['option_outcomes'][0].update(raises=['DEC-1']),
                     lambda q: q['option_outcomes'][0].update(adds_steps=['x'] * 31),
                     lambda q: q['option_outcomes'][0].update(raises=1)]
        for mutate in mutations:
            c = copy.deepcopy(self.contract)
            mutate(c['open_items'][0])
            self.assertNotEqual(C.check(c, str(self.base))['exit_code'], 0)

    def test_existing_closed_question_is_reopened(self):
        c = self.contract
        q = c['open_items'][1]
        q.update(status='resolved', resolved_by='DEC-9', severity='critical',
                 start_impact={'level': 'core', 'reason': '새 답이 필요합니다.'})
        c['open_items'][0]['option_outcomes'][1]['raises'] = [q['id']]
        results = S.option_judgments(c, 'OPEN-1')
        self.assertGreater(results[0]['releases'], results[1]['releases'])
