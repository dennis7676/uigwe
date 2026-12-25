import base64
import copy
import functools
import hashlib
import json
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from helpers import ROOT
from test_t_fix import Tree
import question_round as Q
import render_contract as R
import start_scope as S
from question_map import QuestionMap
from korean_particles import attach

BASE = Path(ROOT, 'examples/pet-vaccination-ko')


def contract() -> dict:
    return json.loads((BASE / 'contract.option-outcomes.json').read_text())


def large_contract() -> dict:
    c = contract()
    c['walk']['tasks'] = [dict(id='TASK-%d' % i, name='예방접종 기록과 알림 확인 과업 ' + str(i) * 12,
                             states=[], transitions=[], user_conditions=[], done=[])
                         for i in range(1, 9)]
    steps = []
    for i in range(1, 31):
        task = 1 if i <= 16 else 2 + (i - 17) % 7
        steps.append(dict(id='STEP-%d' % i, label='접종 기록 확인 단계 ' + str(i) * 12,
                          lane='LANE-1', kind='process', refs=['TASK-%d' % task, 'OPEN-1']))
    c['picture']['service_flow'].update(steps=steps, edges=[], normal_path=[s['id'] for s in steps])
    c['picture']['data_flows'] = []
    return c


def second_question_contract() -> dict:
    c = contract()
    other = copy.deepcopy(c['open_items'][0])
    other.update(id='OPEN-90', question='접종 예약 완료를 누가 확인합니까?', anchor='STEP-7', depends_on=[])
    other.pop('option_outcomes')
    c['open_items'].append(other)
    c['picture']['service_flow']['steps'][-1]['refs'].append('OPEN-90')
    return c


class QuestionOpening(unittest.TestCase):
    def render(self, c: dict, lang: str = 'ko'):
        self.page = R.render(c, str(BASE), lang)
        return Tree(self.page).root

    def test_cells_partition_judged_steps_by_primary_task_and_state(self):
        for c in (contract(), large_contract()):
            with self.subTest(steps=len(c['picture']['service_flow']['steps'])):
                root = self.render(c)
                j = S.judge(c)
                rows = root.descendants('div', 'task-row')
                cells = root.descendants('span', 'step-cell')
                asked = Q.plan(c)['ask']
                self.assertEqual(len(rows), (len(c['walk']['tasks']) + int(any(
                    not s['task'] and not s['outside'] for s in j['steps']))) * len(asked))
                self.assertEqual(len(cells), j['steps_judged'] * len(asked))
                released = j['question_impact'][0]['steps_released']
                by = {s['id']: s for s in j['steps']}
                for cell in cells:
                    step = by[cell.attrs['data-step']]
                    direct = any(r['id'] == asked[0]['id'] for r in step['reasons'])
                    expected = 'ready' if step['verdict'] in S.STARTABLE else 'this' if direct or step['id'] in released else 'other'
                    self.assertEqual(cell.attrs['data-state'], expected)
                    self.assertIn(step['label'], cell.attrs['aria-label'])
                    self.assertEqual(cell.attrs['title'], cell.attrs['aria-label'])
                for row in rows:
                    for cell in row.descendants('span', 'step-cell'):
                        self.assertEqual(row.attrs['data-task'], by[cell.attrs['data-step']]['task'] or 'unassigned')

    def test_titles_defaults_outside_count_and_option_condition(self):
        root = self.render(contract())
        self.assertIn('전체 6단계 가운데 4단계를 지금 만들 수 있습니다', root.text())
        self.assertIn('4단계 모두 제안된 기본값으로 시작합니다', root.text())
        self.assertIn('서비스 밖 1단계는 세지 않았습니다', root.text())
        self.assertIn('4개에서 6개로 늘어납니다', root.text())
        boxes = root.descendants('div', 'flow-card')
        self.assertEqual([(b.attrs['data-step'], b.attrs['class']) for b in boxes],
                         [('STEP-5', 'flow-card current'), ('STEP-7', 'flow-card direct')])
        self.assertTrue(all('1안에서 풀립니다.' in b.text() for b in boxes))

    def test_round_external_blocker_counts_only_directly_blocked_steps(self):
        c = contract()
        other = copy.deepcopy(c['open_items'][0])
        other.update(id='OPEN-90', question='접종 기록의 확인 시점을 정합니까?', anchor='STEP-1', depends_on=['OPEN-1'])
        other.pop('option_outcomes')
        c['open_items'].append(other)
        c['picture']['service_flow']['steps'][0]['refs'].append('OPEN-90')
        root = self.render(c)
        j = S.judge(c)
        number = next(i['number'] for i in j['question_impact'] if i['question'] == 'OPEN-90')
        count = sum(any(r['id'] == 'OPEN-90' and r['level'] == 'answer' for r in s['reasons']) for s in j['steps'])
        text = root.descendants('p', 'map-remainder')[0].text()
        self.assertEqual(number, 3)
        self.assertIn('%d단계는 질문 3을 더 기다립니다' % count, text)
        self.assertIn('이번에 답할 질문에 없습니다', text)
        self.assertEqual(self.render(contract()).descendants('p', 'map-remainder'), [])

    def test_flow_edges_are_only_contract_edges_and_dependencies_are_separate(self):
        c = contract()
        c['picture']['service_flow']['edges'].append(dict(id='FLOW-90', **{'from': 'STEP-5', 'to': 'STEP-7'},
                                                        label='확인 뒤 예약', kind='main', refs=[]))
        root = self.render(c)
        arrows = [e for e in root.descendants('aside', 'stage-aside')[0].descendants() if 'data-edge' in e.attrs]
        self.assertEqual([e.attrs['data-edge'] for e in arrows], ['FLOW-90'])
        self.assertIn('다음 접종일 확인', arrows[0].attrs['aria-label'])
        aside = self.render(contract()).descendants('aside', 'stage-aside')[0]
        self.assertEqual([e for e in aside.descendants() if 'data-edge' in e.attrs], [])

    def test_no_tasks_unassigned_empty_and_long_rows_keep_every_step(self):
        c = large_contract()
        c['walk']['tasks'] = []
        for step in c['picture']['service_flow']['steps']:
            step['refs'] = ['OPEN-1']
        root = self.render(c)
        self.assertEqual(len(root.descendants('div', 'task-row')), 1)
        self.assertEqual(len(root.descendants('span', 'step-cell')), 30)
        self.assertIn('전체 단계', root.descendants('aside', 'stage-aside')[0].text())
        c = contract()
        c['open_items'][0]['anchor'] = None
        for step in c['picture']['service_flow']['steps']:
            step['refs'] = []
        c['picture']['data_flows'] = []
        c['walk']['tasks'] = []
        c['walk']['components'] = {}
        root = self.render(c)
        self.assertIn('연결된 서비스 안 단계가 없습니다.', root.text())

    def test_touched_step_with_another_blocker_is_waiting_with_a_dependency(self):
        c = contract()
        other = copy.deepcopy(c['open_items'][0])
        other.update(id='OPEN-90', question='예약 완료를 누가 확인합니까?', anchor='STEP-7', depends_on=['OPEN-1'])
        other.pop('option_outcomes')
        c['open_items'].append(other)
        step = next(s for s in c['picture']['service_flow']['steps'] if s['id'] == 'STEP-7')
        step['refs'].append('OPEN-90')
        root = self.render(c)
        boxes = root.descendants('div', 'flow-card')
        waiting = next(b for b in boxes if b.attrs['data-step'] == 'STEP-7')
        self.assertEqual(waiting.attrs['class'], 'flow-card waiting')
        self.assertIn('더 기다립니다', waiting.text())
        self.assertNotIn('이 질문에 답한 뒤에도', waiting.text())
        dependencies = root.descendants('span', 'flow-dependency')
        self.assertTrue(any(d.attrs['data-dependency-from'] == 'STEP-5' and
                            d.attrs['data-dependency-to'] == 'STEP-7' for d in dependencies))

    def test_ten_questions_each_have_their_own_map_and_unique_ids(self):
        c = contract()
        first = c['open_items'][0]
        c['open_items'] = []
        for i in range(1, 11):
            q = copy.deepcopy(first)
            q.update(id='OPEN-%d' % i, question='접종 알림 질문 %d' % i)
            q.pop('option_outcomes')
            c['open_items'].append(q)
        with patch.object(Q, 'plan', functools.partial(Q.plan, budget=10)):
            root = self.render(c)
        self.assertEqual(len(root.descendants('article', 'exec-decision')), 10)
        self.assertEqual(len(root.descendants('aside', 'stage-aside')), 10)
        ids = [n.attrs['id'] for n in root.descendants() if 'id' in n.attrs]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertIn('이번에 답할 10개 중 10번째', root.text())

    def test_english_phrases_determinism_and_csp_use_rendered_script(self):
        c = contract()
        root = self.render(c, 'en')
        self.assertIn('4 of 6 steps can be built now', root.text())
        self.assertIn('Can build now', root.text())
        self.assertIn('Step released by this answer too', root.text())
        self.assertIn('Item 1 of 1 to answer this round', root.text())
        self.assertEqual(self.page, R.render(c, str(BASE), 'en'))
        script = re.search(r'<script>(.*?)</script>', self.page, re.S)[1]
        digest = base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
        self.assertIn("script-src 'sha256-%s'" % digest, self.page)

    def test_recommendation_follows_shared_effects_and_evidence_has_option_headings(self):
        root = self.render(contract())
        labels = root.descendants('label', 'answer-choice')
        self.assertLess(labels[0].text().index('사용자가 겪는 일'), labels[0].text().index('추천 근거'))
        self.assertLess(labels[0].text().index('추가 작업'), labels[0].text().index('추천 근거'))
        groups = root.descendants('section', 'evidence-option')
        self.assertEqual([g.descendants('h3')[0].text() for g in groups], ['1안 근거', '2안 근거'])

    def test_direct_blockers_remain_this_question_when_answer_cannot_release_them(self):
        c = large_contract()
        for lang, phrase in [('ko', '이 질문에 막힘'), ('en', 'Blocked by this question')]:
            root = self.render(c, lang)
            aside = root.descendants('aside', 'stage-aside')[0]
            self.assertEqual({s.attrs['data-state'] for s in aside.descendants('span', 'step-cell')}, {'this'})
            self.assertIn(phrase, aside.text())
            self.assertNotRegex(aside.text(), r'질문 1(?:\D|$)|Question 1(?:\D|$)')

    def test_numeric_reason_join_uses_spoken_number_ending(self):
        model = QuestionMap(S.judge(contract()), Q.plan(contract())['ask'][0], [], '', 'ko')
        consonants = {1, 3, 6, 7, 8, 10, 11, 13, 16, 17, 18, 20, 30, 100}
        for n in list(range(1, 21)) + [30, 100]:
            with self.subTest(n=n):
                reasons = [{'kind': 'question', 'id': 'OPEN-X', 'number': n, 'level': 'answer'},
                           {'kind': 'step', 'id': 'STEP-X'}]
                self.assertEqual(model.brief_reasons([{'reasons': reasons}]),
                                 '질문 %d%s 앞 단계' % (n, '과' if n in consonants else '와'))

    def test_all_numeric_particles_follow_spoken_endings_including_rieul(self):
        consonants = {0, 1, 3, 6, 7, 8, 10, 11, 13, 16, 17, 18, 20, 30, 100}
        rieul = {1, 7, 8, 11, 17, 18}
        for n in list(range(21)) + [30, 100]:
            for pair in ('과/와', '을/를', '이/가', '은/는', '으로/로'):
                with self.subTest(n=n, pair=pair):
                    a, b = pair.split('/')
                    expected = a if n in consonants and not (pair == '으로/로' and n in rieul) else b
                    self.assertEqual(attach('질문 ' + str(n), pair), '질문 ' + str(n) + expected)

    def test_mixed_row_reports_both_this_question_and_other_blockers(self):
        j = S.judge(contract())
        candidate = Q.plan(contract())['ask'][0]
        steps = [dict(id='S1', verdict='ready', reasons=[]),
                 dict(id='S2', verdict='answer', reasons=[dict(kind='question', id=candidate['id'], number=1, level='answer')]),
                 dict(id='S3', verdict='answer', reasons=[dict(kind='question', id='OPEN-X', number=14, level='answer')])]
        j['question_impact'] = [dict(question=candidate['id'], steps_released=['S2'])]
        model = QuestionMap(j, candidate, [candidate], 'S2', 'ko')
        self.assertEqual(model.summary(steps), '1단계 이 질문에 막힘, 1단계 질문 14를 기다림')

    def test_equal_option_release_counts_do_not_claim_different_increases(self):
        c = contract()
        c['open_items'][0]['option_outcomes'][1] = copy.deepcopy(c['open_items'][0]['option_outcomes'][0])
        root = self.render(c)
        text = root.descendants('p', 'map-assumption')[0].text()
        self.assertNotIn('안에 따라 늘어나는 수가 다릅니다', text)

    def test_large_current_step_list_is_folded_with_complete_state_counts(self):
        root = self.render(large_contract())
        details = root.descendants('details', 'current-step-details')
        self.assertEqual(len(details), 1)
        self.assertNotIn('open', details[0].attrs)
        self.assertIn('30단계 보기: 이 질문에 막힘 30', details[0].descendants('summary')[0].text())
        self.assertEqual(len(details[0].descendants('li')), 30)

    def test_long_or_many_cell_rows_have_full_width_labels_and_shared_tag_line(self):
        root = self.render(large_contract())
        for row in root.descendants('div', 'task-row'):
            self.assertIn('is-stacked', row.attrs['class'])
            label = row.descendants('p', 'task-label')[0]
            self.assertEqual(len(label.descendants('span', 'task-name')), 1)
            self.assertEqual(len(label.descendants('span', 'current-tag')), 1)

    def test_no_task_box_has_no_group_heading_and_bar_is_all_steps(self):
        c = large_contract()
        c['walk']['tasks'] = []
        for step in c['picture']['service_flow']['steps']:
            step['refs'] = ['OPEN-1']
        for lang, label in [('ko', '전체 단계'), ('en', 'All steps')]:
            aside = self.render(c, lang).descendants('aside', 'stage-aside')[0]
            self.assertIn(label, aside.descendants('p', 'task-label')[0].text())
            self.assertEqual(aside.descendants('p', 'flow-task-name'), [])

    def test_waiting_box_excludes_current_question_from_remaining_counts(self):
        c = large_contract()
        j = S.judge(c)
        candidate = Q.plan(c)['ask'][0]
        model = QuestionMap(j, candidate, [candidate], 'STEP-1', 'ko')
        step = dict(id='STEP-1', verdict='answer', reasons=[
            dict(kind='question', id=candidate['id'], number=1, level='answer'),
            dict(kind='question', id='OPEN-X', number=2, level='answer'),
            dict(kind='proposal', id='DEC-X', number=3, level='proposed'),
            dict(kind='step', id='STEP-2')])
        self.assertEqual(model.waiting_reason(step),
                         '이 질문에 답한 뒤에도 앞 단계 1개, 그 밖의 질문과 제안 2개를 더 기다립니다.')

    def test_no_increase_explains_named_steps_in_both_languages(self):
        c = large_contract()
        for lang in ('ko', 'en'):
            root = self.render(c, lang)
            text = root.descendants('p', 'map-assumption')[0].text()
            self.assertIn(c['picture']['service_flow']['steps'][0]['label'], text)
            self.assertIn('0', text)

    def test_outside_task_labels_depend_on_task_presence_and_step_count(self):
        for count in (3, 4):
            c = large_contract()
            for step in c['picture']['service_flow']['steps'][:count]:
                step['refs'] = ['OPEN-1']
            for lang, expected in [('ko', '그 밖의 단계'), ('en', 'Other steps')]:
                root = self.render(c, lang)
                row = next(r for r in root.descendants('div', 'task-row') if r.attrs['data-task'] == 'unassigned')
                label = row.descendants('span', 'task-name')[0].text()
                self.assertEqual(label, expected if count == 4 else ', '.join(
                    s['label'] for s in c['picture']['service_flow']['steps'][:count]))

    def test_navigation_has_44px_minimum_and_fits_320px(self):
        self.render(contract())
        rule = re.search(r'body:has\(\.question-opening\) \.page-nav a\{([^}]+)\}', self.page)[1]
        dimensions = {key: int(value) for key, value in re.findall(r'(min-width|min-height):(\d+)px', rule)}
        self.assertGreaterEqual(dimensions['min-width'], 44)
        self.assertGreaterEqual(dimensions['min-height'], 44)
        root = Tree(self.page).root
        nav = root.descendants('nav', 'page-nav')[0]
        self.assertEqual([n.text() for n in nav.descendants('a')], ['요약', '결정', '도식', '착수'])
        self.assertLessEqual(4 * dimensions['min-width'] + 3 * 10 + 24, 320)

    def test_stacked_bar_keeps_at_least_ten_cells_at_390px(self):
        self.render(large_contract())
        rule = re.search(r'\.question-opening \.task-row.is-stacked\{([^}]+)\}', self.page)[1]
        bar_minimum = int(re.search(r'minmax\((\d+)px,\dfr\)', rule)[1])
        self.assertGreaterEqual((bar_minimum + 4) // 20, 10)
        self.assertLess(bar_minimum + 8, 390 - 24)

    def test_second_question_names_itself_and_remains_blocked_after_answering(self):
        c = second_question_contract()
        asked = Q.plan(c)['ask']
        self.assertEqual([q['id'] for q in asked], ['OPEN-1', 'OPEN-90'])
        root = self.render(c)
        aside = root.descendants('aside', 'stage-aside')[1]
        cell = next(s for s in aside.descendants('span', 'step-cell') if s.attrs['data-step'] == 'STEP-7')
        self.assertEqual(cell.attrs['data-state'], 'this')
        self.assertIn('답한 뒤에도 더 기다림', cell.attrs['aria-label'])
        self.assertNotIn('질문 3', aside.text())
        box = next(b for b in aside.descendants('div', 'flow-card') if b.attrs['data-step'] == 'STEP-7')
        self.assertIn('앞 단계', box.text())
        self.assertIn('앞 단계 1개를 더 기다립니다', box.text())

    def test_unrelated_rows_fold_only_when_space_is_needed_and_remain_available(self):
        c = large_contract()
        for step in c['picture']['service_flow']['steps'][16:]:
            step['refs'] = [r for r in step['refs'] if r != 'OPEN-1']
        for task in c['walk']['tasks'][1:]:
            task['name'] *= 3
        root = self.render(c)
        aside = root.descendants('aside', 'stage-aside')[0]
        folded = aside.descendants('details', 'other-tasks')
        self.assertEqual(len(folded), 1)
        self.assertNotIn('open', folded[0].attrs)
        self.assertEqual(len(folded[0].descendants('div', 'task-row')), 7)
        self.assertIn('7개 과업, 14단계', folded[0].descendants('summary')[0].text())
        self.assertEqual(len(aside.descendants('span', 'step-cell')), 30)
        self.assertEqual(self.render(contract()).descendants('details', 'other-tasks'), [])

    def test_small_contract_never_folds_task_rows_even_with_long_names(self):
        c = contract()
        for task in c['walk']['tasks']:
            task['name'] = (task['name'] + ' ') * 6
        root = self.render(c)
        self.assertLessEqual(len(c['walk']['tasks']) + 1, 6)
        self.assertEqual(root.descendants('details', 'other-tasks'), [])
        aside = root.descendants('aside', 'stage-aside')[0]
        rows = aside.descendants('div', 'task-row')
        self.assertEqual(len(rows), len({r.attrs['data-task'] for r in rows}))
        self.assertEqual(len(aside.descendants('span', 'step-cell')), S.judge(c)['steps_judged'])

    def test_only_the_anchor_step_is_the_current_box_and_released_steps_are_direct(self):
        c = contract()
        anchor = c['open_items'][0]['anchor']
        step = next(s for s in c['picture']['service_flow']['steps'] if s['id'] == 'STEP-7')
        self.assertNotEqual(anchor, 'STEP-7')
        step['refs'].append('OPEN-1')
        root = self.render(c)
        cards = root.descendants('aside', 'stage-aside')[0].descendants('div', 'flow-card')
        kinds = {card.attrs['data-step']: card.attrs['class'] for card in cards}
        self.assertEqual([k for k, v in kinds.items() if v == 'flow-card current'], [anchor])
        self.assertEqual(kinds['STEP-7'], 'flow-card direct')
        cell = next(x for x in root.descendants('span', 'step-cell') if x.attrs['data-step'] == 'STEP-7')
        self.assertEqual(cell.attrs['data-state'], 'this')

    def test_rows_share_one_name_column_and_short_current_row_stays_on_one_line(self):
        c = contract()
        names = ['기록 올리기', '접종일 확인']
        for task, name in zip(c['walk']['tasks'], names):
            task['name'] = name
        root = self.render(c)
        aside = root.descendants('aside', 'stage-aside')[0]
        bars = aside.descendants('div', 'task-bars')
        width = int(re.search(r'name-(\d+)', bars[0].attrs['class'])[1])
        self.assertTrue(128 <= width <= 200 and width % 8 == 0)
        self.assertEqual({re.search(r'name-(\d+)', b.attrs['class'])[1] for b in bars}, {str(width)})
        if width > 128:
            self.assertIn('.question-opening .name-%d>.task-row{grid-template-columns:%dpx 56px minmax(0,1fr)}' % (width, width),
                          self.page)
        for row in aside.descendants('div', 'task-row'):
            name = row.descendants('span', 'task-name')[0].text()
            if name in names:
                self.assertNotIn('is-stacked', row.attrs['class'])
        current = [r for r in aside.descendants('div', 'task-row') if 'is-current' in r.attrs['class']]
        self.assertTrue(current)
        self.assertIn('@container page (max-width:519px)', self.page)

    def test_label_wider_than_the_name_column_limit_is_stacked(self):
        c = contract()
        c['walk']['tasks'][0]['name'] = '예방접종 기록을 올리고 다음 접종일을 다시 확인하는 과업'
        root = self.render(c)
        row = next(r for r in root.descendants('aside', 'stage-aside')[0].descendants('div', 'task-row')
                   if r.attrs['data-task'] == c['walk']['tasks'][0]['id'])
        self.assertIn('is-stacked', row.attrs['class'])

    def test_two_or_more_still_waiting_boxes_fold_and_one_stays_visible(self):
        source = Path(ROOT) / 'evals/cases/tool-lending-ko/contract.round2.json'
        self.page = R.render(json.loads(source.read_text()), str(source.parent), None)
        seen = 0
        for aside in Tree(self.page).root.descendants('aside', 'stage-aside'):
            waiting = [b for b in aside.descendants('div', 'flow-card') if b.attrs['class'] == 'flow-card waiting']
            folded = aside.descendants('details', 'waiting-steps')
            if len(waiting) < 2:
                self.assertEqual(folded, [])
                continue
            seen += 1
            self.assertEqual(len(folded), 1)
            self.assertNotIn('open', folded[0].attrs)
            self.assertEqual(len(folded[0].descendants('div', 'flow-card')), len(waiting))
            self.assertIn(str(len(waiting)), folded[0].descendants('summary')[0].text())
        self.assertGreater(seen, 0)
        single = self.render(contract()).descendants('aside', 'stage-aside')[0]
        self.assertEqual(single.descendants('details', 'waiting-steps'), [])
