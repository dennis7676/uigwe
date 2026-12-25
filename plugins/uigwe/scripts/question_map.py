from dataclasses import dataclass
import question_round as Q
import start_scope as S
from question_map_words import WORDS
from korean_particles import attach


@dataclass(frozen=True)
class QuestionMap:
    judgment: dict
    candidate: dict
    asked: list
    anchor: str
    lang: str

    @property
    def words(self) -> dict:
        return WORDS[self.lang]

    @property
    def steps(self) -> list:
        return [s for s in self.judgment['steps'] if not s['outside']]

    @property
    def impact(self) -> dict:
        return next((i for i in self.judgment['question_impact'] + self.judgment['unlock']
                     if i['question'] == self.candidate['id']), {})

    def state(self, step: dict) -> str:
        if step['verdict'] in S.STARTABLE:
            return 'ready'
        direct = any(r['id'] == self.candidate['id'] for r in step['reasons'])
        return 'this' if direct or step['id'] in self.impact.get('steps_released', []) else 'other'

    def still_waiting(self, step: dict) -> bool:
        return self.state(step) == 'this' and step['id'] not in self.impact.get('steps_released', [])

    def state_label(self, step: dict) -> str:
        return self.words['this_waiting'] if self.still_waiting(step) else self.words[self.state(step)]

    def is_current(self, steps: list) -> bool:
        return any(self.state(s) == 'this' or s['id'] == self.anchor for s in steps)

    def box_kind(self, step: dict) -> str:
        if step['id'] == self.anchor:
            return 'current'
        return 'direct' if step['id'] in self.impact.get('steps_released', []) else 'waiting'

    @property
    def boxes(self) -> list:
        touched = self.impact.get('steps_touched', [])
        return [s for s in self.steps if s['id'] in touched and s['verdict'] not in S.STARTABLE]

    @property
    def rows(self) -> list:
        loose = [s for s in self.steps if not s['task']]
        loose_name = (self.words['all_steps'] if not self.judgment['tasks'] else
                      ', '.join(s['label'] for s in loose) if len(loose) <= 3 else self.words['other_steps'])
        rows = [('unassigned', loose_name, loose)] if loose else []
        rows.extend((t['id'], t['name'], [s for s in self.steps if s['task'] == t['id']])
                    for t in self.judgment['tasks'])
        return rows

    def blockers(self, steps: list) -> list:
        found = {}
        for step in steps:
            for reason in step['reasons']:
                if reason['kind'] in ('question', 'proposal') and reason.get('level') == 'answer':
                    found.setdefault(reason['id'], reason)
        return list(found.values())

    def reason_label(self, reason: dict) -> str:
        if reason['id'] == self.candidate['id']:
            return self.words['this_question']
        if reason.get('number'):
            key = 'proposals' if reason['kind'] == 'proposal' else 'questions'
            return self.words[key].format(n=reason['number'])
        return reason['label']

    def particle(self, text: str, pair: str) -> str:
        return attach(text, pair) if self.lang == 'ko' else text

    def join(self, names: list) -> str:
        if self.lang == 'ko':
            return ' '.join(attach(name, '과/와') for name in names[:-1]) + (' ' if len(names) > 1 else '') + ''.join(names[-1:])
        return self.words['join'].join(names)

    def reason_detail(self, reason: dict) -> str:
        return S.reason_words(dict(reason, label=self.reason_label(reason)), self.lang)

    def brief_reasons(self, steps: list) -> str:
        names = [self.reason_label(r) for r in self.blockers(steps)]
        if any(r['kind'] == 'step' for s in steps for r in s['reasons']):
            names.append(self.words['earlier'])
        if len(names) > 2:
            return self.words['more'].format(first=names[0], n=len(names) - 1)
        return self.join(names) or self.words['unresolved']

    def summary(self, steps: list) -> str:
        states = [self.state(s) for s in steps]
        if states and all(s == 'ready' for s in states):
            return self.words['all_ready'].format(n=len(steps))
        if states and all(s == 'this' for s in states):
            still = sum(self.still_waiting(s) for s in steps)
            if still in (0, len(steps)):
                return self.words['all_this_waiting' if still else 'all_this'].format(n=len(steps))
        waiting = [s for s in steps if self.state(s) == 'other']
        this = [s for s in steps if self.state(s) == 'this']
        if waiting or any(self.still_waiting(s) for s in this):
            parts = []
            for still in (False, True):
                count = sum(self.still_waiting(s) == still for s in this)
                if count:
                    parts.append(self.words['state_count'].format(n=count, state=self.words['this_waiting_summary' if still else 'this']))
            if waiting:
                why = self.particle(self.brief_reasons(waiting), '을/를')
                parts.append(self.words['wait_mixed' if this else 'wait_count'].format(n=len(waiting), why=why))
            return ', '.join(parts)
        return self.words['some_ready'].format(n=len(steps), ready=states.count('ready'))

    def counts(self, steps: list) -> str:
        return ', '.join(self.words['count_state'].format(state=self.words[state], n=count)
                         for state in ('ready', 'this', 'other')
                         for count in [sum(self.state(s) == state for s in steps)] if count)

    def conditions(self) -> str:
        proposed = sum(s['verdict'] == 'proposed' for s in self.steps)
        immediate = sum(s['verdict'] == 'ready' for s in self.steps)
        parts = []
        if proposed:
            parts.append(self.words['defaults' if immediate else 'defaults_all'].format(n=proposed))
        if immediate:
            parts.append(self.words['immediate'].format(n=immediate))
        if self.judgment['outside']:
            parts.append(self.words['outside'].format(n=len(self.judgment['outside'])))
        return ' '.join(parts)

    def remainder(self) -> str:
        asked = {c['id'] for c in self.asked}
        blocked = [(s, [r for r in self.blockers([s]) if r['id'] not in asked]) for s in self.steps]
        blocked = [(s, reasons) for s, reasons in blocked if reasons and self.state(s) != 'ready']
        names = list(dict.fromkeys(self.reason_label(r) for _, reasons in blocked for r in reasons))
        if not names:
            return ''
        questions = self.join(names)
        return (self.words['remainder'].format(total=len(self.asked), n=len(blocked), questions=self.particle(questions, '을/를'))
                + ' ' + self.words['outside_round'].format(questions=self.particle(questions, '은/는')))

    def waiting_reason(self, step: dict, plain: bool = False) -> str:
        reasons = step['reasons']
        earlier = [r for r in reasons if r['kind'] == 'step']
        other = [r for r in reasons if r['kind'] in ('question', 'proposal') and r['id'] != self.candidate['id']]
        parts = [self.words['earlier_count'].format(n=len(earlier))] if earlier else []
        if self.state(step) != 'this':
            primary = [r for r in self.blockers([step]) if r['id'] != self.candidate['id']]
            parts += [self.reason_label(r) for r in primary]
            other = [r for r in other if r not in primary]
        if other:
            parts.append(self.words['other_count'].format(n=len(other)))
        remaining = [r for r in reasons if r['kind'] not in ('step', 'question', 'proposal') and r['id'] != self.candidate['id']]
        if remaining:
            parts.append(self.words['remaining_count'].format(n=len(remaining)))
        return self.words['wait_plain' if plain else 'wait_detail'].format(
            why=self.particle(', '.join(parts) or self.words['unresolved'], '을/를'))

    def explanation(self) -> str:
        if not self.impact:
            return ''
        names = [s['label'] for s in self.steps if s['id'] in self.impact['steps_released']]
        before = self.judgment['steps_ready']
        waiting = [s for s in self.steps if self.still_waiting(s)]
        names_waiting = ', '.join("'%s'" % s['label'] for s in waiting)
        text = (self.words['increase'].format(before=before, after=before + len(names), names=', '.join(names))
                if names else self.words['no_increase'].format(n=before, names=self.particle(names_waiting, '은/는'))
                if waiting else self.words['no_linked_increase'].format(n=before))
        outcomes = self.judgment.get('option_outcomes', {}).get(self.candidate['id'])
        if outcomes is not None:
            return text + (' ' + self.words['outcomes'] if len({len(o['steps_released']) for o in outcomes}) > 1 else '')
        options = [Q.FORM[self.lang]['option'].format(n=i + 1) for i in range(len(self.candidate['options']))]
        if options:
            text += ' ' + self.words['options_uncalculated'].format(options=self.join(options))
        return text

    def option_condition(self, step: dict) -> str:
        outcomes = self.judgment.get('option_outcomes', {}).get(self.candidate['id'], [])
        released = [Q.FORM[self.lang]['option'].format(n=i + 1) for i, result in enumerate(outcomes)
                    if step['id'] in result['steps_released']]
        if not released or len(released) == len(outcomes):
            return ''
        return self.words['option_condition'].format(options=self.join(released))
