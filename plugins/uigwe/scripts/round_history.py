"""Visible round continuity, using recorded history rather than guessed deltas."""
from html import escape

import start_scope as S


def latest(contract):
    rounds = contract.get('rounds') or []
    return max(rounds, key=lambda r: r['number']) if rounds else None


def question_origin(contract, question_id, lang):
    previous = latest(contract)
    if previous is None:
        return ''
    known = previous.get('previous_questions')
    if known is not None:
        carried = question_id in known
        return ('이월 질문' if carried else '새 질문') if lang == 'ko' else ('Carried over' if carried else 'New question')
    if any(a['question'] == question_id for r in contract.get('rounds', []) for a in r['asked']):
        return '이월 질문' if lang == 'ko' else 'Carried over'
    return '이전 질문 목록 없음' if lang == 'ko' else 'Previous question list unavailable'


def summary(contract, judgment, lang):
    previous = latest(contract)
    if previous is None:
        return ''
    ko = lang == 'ko'
    decisions = {d['id']: d for d in contract.get('decisions', [])}
    choices = [decisions[did]['choice'] for change in previous.get('changes', [])
               for did in change['decisions'] if did in decisions]
    heading = ('지난 %d회차에 정한 것' if ko else 'Decided in round %d') % previous['number']
    out = ['<section class="round-continuity"><h2>%s</h2>' % heading]
    if choices:
        out.append('<ul>' + ''.join('<li>%s</li>' % escape(choice) for choice in choices) + '</ul>')
    else:
        out.append('<p>%s</p>' % ('기록된 결정 없음' if ko else 'No recorded decisions'))
    if 'previous_scope' in previous:
        before = {s['id']: s for s in previous['previous_scope']}
        after = [s for s in judgment['steps'] if not s['outside']]
        ready = [s['label'] for s in after if s['verdict'] in S.STARTABLE
                 and (s['id'] not in before or before[s['id']]['verdict'] not in S.STARTABLE)]
        held = [s for s in after if s['verdict'] not in S.STARTABLE
                and (s['id'] not in before or before[s['id']]['verdict'] in S.STARTABLE)]
        out.append('<p><b>%s</b>: %s</p>' % ('새로 착수 가능' if ko else 'Newly startable',
                   escape(', '.join(ready) or ('없음' if ko else 'None'))))
        out.append('<p><b>%s</b>: %s</p>' % ('새로 보류' if ko else 'Newly held',
                   escape('; '.join(s['label'] + ': ' + ', '.join(r['text'] for r in s['reasons']) for s in held)
                          or ('없음' if ko else 'None'))))
    pending = [text for r in contract.get('rounds', []) for text in r.get('pending_followups', [])]
    work = [text for r in contract.get('rounds', []) for text in r.get('pending_work', [])]
    for title, items in ((('미판정 후속 질문' if ko else 'Unassessed follow-up questions'), pending),
                         (('미판정 추가 작업' if ko else 'Unassessed additional work'), work)):
        if items:
            out.append('<h3>%s</h3><ul>%s</ul>' % (title, ''.join('<li>%s</li>' % escape(t) for t in items)))
    if previous.get('agent_review'):
        out.append('<p class="m">%s</p>' % ('설명 재검토가 남아 있습니다. 회차 기록에서 확인하십시오.' if ko else
                                            'Some descriptions still need review. See the round history.'))
    out.append('</section>')
    return ''.join(out)
