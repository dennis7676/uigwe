"""Validate and simulate declared option outcomes without inventing a candidate design."""
import copy
import re

import question_round as Q

ID = re.compile(r'^[A-Z]+-\d+$')


def entries(contract):
    return list(contract.get('open_items') or []) + list((contract.get('walk') or {}).get('mismatches') or [])


def errors(contract):
    issues = []
    idx = Q.index(contract)
    import check_contract
    unit_members = {}
    for unit in check_contract.question_units(contract):
        members = {unit['id']} | {m['id'] for m in unit['mismatches']}
        for member in members:
            unit_members[member] = members
    for question in entries(contract):
        outcomes = question.get('option_outcomes')
        if outcomes is None:
            continue
        options = (question.get('options') or []) if question['id'].startswith('OPEN-') else (
            ((question.get('handling') or {}).get('small_test') or {}).get('options') or [])
        def add(message):
            issues.append(dict(code='OPTION_OUTCOMES_INVALID', item=question['id'],
                               field='option_outcomes', message=message))
        if question.get('kind') != 'options' or len(outcomes) != len(options):
            add('Each option needs exactly one outcome, in option order.')
        for outcome in outcomes:
            for key in ('storage', 'screens'):
                if not outcome[key].strip() or len(outcome[key]) > 1000:
                    add(key + ' must contain 1 to 1000 characters.')
            for key in ('raises', 'adds_steps'):
                if len(outcome[key]) > 30:
                    add(key + ' may contain at most 30 entries.')
                for text in outcome[key]:
                    if not text.strip() or len(text) > 500:
                        add(key + ' entries must contain 1 to 500 characters.')
                    if key == 'raises' and ID.fullmatch(text):
                        if text not in idx or not text.startswith(('OPEN-', 'MIS-')):
                            add('Raised question does not exist: ' + text)
                        elif text in unit_members.get(question['id'], {question['id']}):
                            add('An option cannot raise its own question unit: ' + text)
    return issues


def simulations(contract, question_id):
    """Return copies with this question settled and its declared follow-ups open.

    A new sentence has no independent placement yet. Conservatively attach it to
    the answered question's anchor as a core blank. Additional work is shown as
    unassessed work, never counted as an existing ready step.
    """
    original = Q.index(contract).get(question_id, {})
    for outcome in original.get('option_outcomes') or []:
        candidate = copy.deepcopy(contract)
        idx = Q.index(candidate)
        import check_contract
        unit = next((u for u in check_contract.question_units(candidate)
                     if u['id'] == question_id), None)
        members = [question_id] + ([m['id'] for m in unit['mismatches']] if unit else [])
        for oid in members:
            idx[oid]['status'] = 'resolved'
        next_id = max([int(q['id'].split('-')[1]) for q in candidate.get('open_items') or []] + [0]) + 1
        for raised in outcome['raises']:
            if ID.fullmatch(raised):
                idx[raised]['status'] = 'open'
                idx[raised].pop('resolved_by', None)
            else:
                new = dict(id='OPEN-%d' % next_id, question=raised, kind='blank', status='open',
                           severity='critical', affects=original.get('affects', []),
                           start_impact=dict(level='core', reason=raised), anchor=original.get('anchor'))
                candidate.setdefault('open_items', []).append(new)
                next_id += 1
        yield candidate
