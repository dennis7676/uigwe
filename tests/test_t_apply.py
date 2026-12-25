"""Answer application is atomic at the contract boundary and preserves evidence."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from helpers import ROOT, SCRIPTS
import sys
sys.path.insert(0, SCRIPTS)
import apply_answers as A
import canonicalize
import check_contract as C
import question_round as Q


class ApplyAnswers(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        source = Path(ROOT, 'examples/pet-vaccination-ko')
        shutil.copyfile(source / 'prd.md', self.base / 'prd.md')
        self.contract = json.loads((source / 'contract.json').read_text())
        self.path = self.base / 'contract.json'
        self.path.write_text(json.dumps(self.contract, ensure_ascii=False))
        self.answers = self.base / 'filled.txt'

    def form(self, value):
        form = Q.form_text(self.contract, Q.plan(self.contract))
        self.answers.write_text(form.replace('고른 안:', '고른 안: ' + value))

    def test_choice_records_evidence_and_replaces_contract_after_validation(self):
        self.form('1')
        original = self.path.read_bytes()
        updated, pending, review = A.apply(self.path, self.answers)
        readback = json.loads(self.path.read_text())
        self.assertEqual(readback, updated)
        self.assertEqual(readback['version']['previous_hash'], canonicalize.contract_hash(self.contract))
        self.assertEqual(readback['version']['number'], 2)
        self.assertEqual(C.check(readback, str(self.base))['violations'], [])
        q = readback['open_items'][0]
        decision = next(d for d in readback['decisions'] if d['id'] == q['resolved_by'])
        self.assertEqual(decision['choice'], self.contract['open_items'][0]['options'][0])
        self.assertEqual(q['status'], 'resolved')
        self.assertEqual((self.base / 'contract-before-round-1.json').read_bytes(), original)
        self.assertEqual((self.base / 'answers-round-1.md').read_text(), self.answers.read_text())
        self.assertTrue((self.base / 'contract.html').exists())
        self.assertEqual((self.base / 'answer-form-round-2.txt').read_text(), Q.form_text(readback, Q.plan(readback)))
        self.assertFalse(pending)
        self.assertIn('picture.summaries: summary text', review)

    def test_comments_and_none_fit_stay_open(self):
        for value in ('맞는 안 없음', '1\n의견: 조건을 먼저 확인하십시오.'):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as folder:
                base = Path(folder)
                shutil.copyfile(self.base / 'prd.md', base / 'prd.md')
                path = base / 'contract.json'
                path.write_text(json.dumps(self.contract, ensure_ascii=False))
                form = Q.form_text(self.contract, Q.plan(self.contract))
                if value.startswith('1'):
                    form = form.replace('고른 안:\n의견:', value.replace('1\n', '고른 안: 1\n'))
                else:
                    form = form.replace('고른 안:', '고른 안: ' + value)
                reply = base / 'reply.txt'
                reply.write_text(form)
                result, pending, _ = A.apply(path, reply)
                self.assertEqual(result['open_items'][0]['status'], 'open')
                self.assertEqual(pending, ['OPEN-1'])
                self.assertEqual(C.check(result, str(base))['exit_code'], 0)

    def test_validation_failure_keeps_original_bytes(self):
        self.form('1')
        self.contract['sources'][0]['path'] = 'missing.md'
        self.path.write_text(json.dumps(self.contract))
        original = self.path.read_bytes()
        with self.assertRaises(ValueError):
            A.apply(self.path, self.answers)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertTrue((self.base / 'answers-round-1.md').exists())
        self.assertFalse((self.base / 'contract.html').exists())

    def test_outcome_follow_up_remains_open_after_selection(self):
        source = Path(ROOT, 'examples/pet-vaccination-ko/contract.option-outcomes.json')
        self.contract = json.loads(source.read_text())
        self.path.write_text(source.read_text())
        self.form('2')
        updated, pending, review = A.apply(self.path, self.answers)
        self.assertEqual(updated['open_items'][0]['status'], 'resolved')
        self.assertEqual(len(updated['open_items']), len(self.contract['open_items']))
        self.assertFalse(pending)
        self.assertEqual(updated['rounds'][-1]['pending_followups'], ['번호 조회 기록을 얼마나 보관합니까?'])
        self.assertEqual(updated['rounds'][-1]['pending_work'], ['번호 조회 화면 만들기'])
        self.assertIn('OPEN-1: author follow-up question: 번호 조회 기록을 얼마나 보관합니까?', review)
        self.assertIn('미판정 후속 질문', (self.base / 'contract.html').read_text())
        self.assertEqual(C.check(updated, str(self.base))['exit_code'], 0)

    def test_stale_retry_does_not_poison_next_round_and_pending_can_close(self):
        self.form('맞는 안 없음')
        A.apply(self.path, self.answers)
        with self.assertRaises(ValueError):
            A.apply(self.path, self.answers)
        self.assertFalse((self.base / 'answers-round-2.original.txt').exists())
        self.contract = json.loads(self.path.read_text())
        self.form('1')
        updated, pending, _ = A.apply(self.path, self.answers)
        self.assertEqual(updated['version']['number'], 3)
        self.assertEqual(updated['open_items'][0]['status'], 'resolved')
        self.assertFalse(pending)

    def test_indented_multiline_comment_cannot_become_silent_approval(self):
        self.form('1')
        text = self.answers.read_text().replace('의견:', '의견: \n  \n  조건입니다.\n  고른 안: 2\n  [답할 것 2] 의견입니다.')
        self.answers.write_text(text)
        updated, pending, _ = A.apply(self.path, self.answers)
        self.assertEqual(updated['open_items'][0]['status'], 'open')
        self.assertEqual(pending, ['OPEN-1'])
        record = json.loads((self.base / 'answers-round-1.json').read_text())
        comment = next(f for f in record['answers'][0]['fields'] if f['field'] == 'comment')
        self.assertIn('조건입니다.', comment['value'])
        self.assertIn('고른 안: 2', comment['value'])
        self.assertIn('[답할 것 2]', comment['quote'])

    def test_confirmed_proposals_update_their_picture_status(self):
        from helpers import case_dir
        source = Path(case_dir('tool-lending-ko'))
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            shutil.copytree(source, base, dirs_exist_ok=True)
            path = base / 'contract.round2.json'
            contract = json.loads(path.read_text())
            form = Q.form_text(contract, Q.plan(contract)).replace('고른 안:', '고른 안: 1')
            reply = base / 'selected.txt'
            reply.write_text(form)
            result, _, _ = A.apply(path, reply)
            self.assertEqual(C.check(result, str(base))['exit_code'], 0)
            confirmed = {d['id'] for d in result['decisions'] if d['status'] == 'decided'}
            for part in result['picture']['structure'].values():
                for item in part:
                    if item.get('status') == 'proposed':
                        self.assertTrue(set(item.get('refs', [])) - confirmed)

    def test_screen_placement_references_follow_the_decision(self):
        screen = self.contract['walk']['components']['screens'][0]
        screen['placement_refs'] = ['OPEN-1']
        self.path.write_text(json.dumps(self.contract, ensure_ascii=False))
        self.form('1')
        result, _, _ = A.apply(self.path, self.answers)
        current = result['walk']['components']['screens'][0]
        self.assertEqual(current['placement_refs'], [result['open_items'][0]['resolved_by']])
