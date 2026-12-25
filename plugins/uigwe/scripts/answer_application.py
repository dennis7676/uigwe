"""Build a proposed contract revision from recorded, unambiguous option answers."""
import copy

import canonicalize
import question_round as Q
import start_scope as S


def allocate(contract, prefix):
    ids = []
    def visit(value):
        if isinstance(value, dict):
            oid = value.get('id', '')
            if oid.startswith(prefix + '-'):
                ids.append(int(oid.split('-')[1]))
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)
    visit(contract)
    return '%s-%d' % (prefix, max(ids + [0]) + 1)


def rewrite_refs(value, replacements):
    """Update references, not prose, identities or historical answer metadata."""
    changed = False
    if isinstance(value, dict):
        for key, child in list(value.items()):
            if key == 'option_outcomes':
                continue
            if key in ('ref', 'open') and child in replacements:
                value[key] = replacements[child]
                changed = True
            elif isinstance(child, list) and key in (
                    'refs', 'basis', 'placement_refs', 'evidence', 'notify', 'screens', 'rules', 'storage', 'notices'):
                value[key] = [replacements.get(x, x) if isinstance(x, str) else x for x in child]
                changed = changed or value[key] != child
                for obj in value[key]:
                    changed = rewrite_refs(obj, replacements) or changed
            else:
                changed = rewrite_refs(child, replacements) or changed
    elif isinstance(value, list):
        for child in value:
            changed = rewrite_refs(child, replacements) or changed
    return changed


def repair_picture(contract, replacements, review):
    pic = contract.get('picture') or {}
    walk = contract.get('walk') or {}
    changed = []
    for oid, obj in Q.picture_items(contract):
        referenced = bool(set(Q.item_refs(obj)) & set(replacements))
        if rewrite_refs(obj, replacements) or referenced:
            changed.append(oid)
    rewrite_refs(pic, replacements)
    rewrite_refs(walk.get('components', {}), replacements)
    for task in walk.get('tasks') or []:
        rewrite_refs(task, replacements)
    idx = Q.index(contract)
    for part in ('ui', 'design', 'structure', 'backend'):
        for obj in (pic.get('structure') or {}).get(part) or []:
            if obj['id'] in changed:
                refs = obj.get('refs') or []
                pending = [rid for rid in refs if rid in idx and not Q.is_settled(idx, rid)]
                obj['status'] = 'open' if any(r.startswith(('OPEN-', 'HYP-', 'MIS-')) for r in pending) else (
                    'proposed' if pending else 'decided')
    for screen in (walk.get('components') or {}).get('screens') or []:
        for block in screen.get('blocks') or []:
            if block.get('open') in replacements.values():
                screen['basis'] = list(dict.fromkeys(screen.get('basis', []) + [block.pop('open')]))
    for prediction in walk.get('predictions') or []:
        closed = [q for q in prediction.get('hypotheses', []) if q in replacements]
        if closed:
            prediction['hypotheses'] = [q for q in prediction['hypotheses'] if q not in replacements]
            prediction['evidence'] = list(dict.fromkeys(prediction['evidence'] + [replacements[q] for q in closed]))
            prediction['review_pending'] = True
            review.append(prediction['id'] + ': Walk prediction text')
            changed.append(prediction['id'])
    for line in pic.get('intent_links') or []:
        if line['id'] in changed:
            line['alignment'] = 'unverified'
            line['review_pending'] = True
            line['refs'] = [r for r in line['refs'] if r not in replacements.values()]
            review.append(line['id'] + ': intent and experience comparison')
    for relation in pic.get('relations') or []:
        if relation['id'] in changed and 'cardinality' not in relation:
            relation['review_pending'] = True
            review.append(relation['id'] + ': relation cardinality and selected option')
    if replacements and pic.get('summaries'):
        review.append('picture.summaries: summary text')
    return changed


def build(contract, record):
    """Return a new contract and the manual follow-up lists; do not write files."""
    candidate = copy.deepcopy(contract)
    candidates = {q['id']: q for q in Q.plan(contract)['ask']}
    idx = Q.index(candidate)
    source = allocate(candidate, 'SRC')
    candidate['sources'].append(dict(id=source, path=record['source']['path'], kind='answers'))
    scope = S.judge(contract)
    rnd = dict(number=record['round'], asked_version=record['asked_version'],
               version=contract['version']['number'] + 1, source=source, asked=record['asked'],
               answers=[], changes=[], pending_agent=[], pending_followups=[], pending_work=[],
               previous_scope=[dict(id=s['id'], label=s['label'], verdict=s['verdict'],
                                    reasons=[r['text'] for r in s['reasons']])
                               for s in scope['steps'] if not s['outside']],
               previous_questions=[q['id'] for q in Q.candidates(contract)])
    candidate.setdefault('rounds', []).append(rnd)
    pending, review = [], []
    for entry in record['answers']:
        qid = entry['question']
        question = candidates[qid]
        values = {f['field']: f['value'] for f in entry['fields']}
        choice = entry.get('choice')
        valid_choice = type(choice) is int and 1 <= choice <= len(question['options'])
        auto = valid_choice and not values.get('comment') and not values.get('answer')
        answer = dict(id=allocate(candidate, 'ANS'), question=qid,
                      kind='option' if valid_choice else ('none_fit' if choice == 'none_fit' else (
                          'free' if entry['answered'] else 'no_answer')), excerpts=[])
        if valid_choice:
            answer['option'] = choice
        for field in entry['fields']:
            eid = allocate(candidate, 'EX')
            candidate['excerpts'].append(dict(id=eid, source=source,
                location=dict(line=field['line'], column=field['column']), quote=field['quote']))
            answer['excerpts'].append(eid)
        rnd['answers'].append(answer)
        if not auto:
            if entry['answered']:
                pending.append(qid)
                rnd['pending_agent'].append(answer['id'])
            continue
        evidence = [eid for eid, field in zip(answer['excerpts'], entry['fields']) if field['field'] == 'choice']
        if question['kind'] == 'proposal':
            decision = idx[qid]
            decision['status'] = 'decided'
            decision['evidence'] = list(dict.fromkeys(decision['evidence'] + evidence))
            replacements = {qid: qid}
        else:
            obj = idx[qid]
            # Follow existing requirement links; never make up a requirement for an answer.
            reached = set()
            all_objects = {o['id']: o for key in ('requirements', 'constraints', 'decisions', 'operations')
                           for o in contract.get(key, [])}
            def requirements(ids):
                for rid in ids:
                    if rid in reached:
                        continue
                    reached.add(rid)
                    linked = all_objects.get(rid, {})
                    requirements(linked.get('addresses', []) + linked.get('derived_from', []) + linked.get('requirements', []))
            requirements(obj.get('affects', []) + obj.get('intent_refs', []))
            addresses = sorted(rid for rid in reached if rid.startswith(('REQ-', 'CON-')))
            decision = dict(id=allocate(candidate, 'DEC'), component='scope', status='decided',
                            title=question['question'], choice=question['options'][choice - 1],
                            evidence=evidence, addresses=addresses)
            candidate['decisions'].append(decision)
            replacements = {member: decision['id'] for member in [qid] + question['members']}
            for member in replacements:
                idx[member].update(status='resolved', resolved_by=decision['id'])
        changed = repair_picture(candidate, replacements, review)
        # Anchors also appear in the recorded pictured list even without an explicit old ref.
        for oid, obj in Q.picture_items(candidate):
            if oid in next(a['pictured'] for a in rnd['asked'] if a['question'] == qid):
                if oid.startswith('LINE-'):
                    obj = obj['rule']
                field = 'basis' if oid.startswith(('SCR-', 'FRAME-')) else 'refs'
                obj[field] = list(dict.fromkeys(obj.get(field, []) + [decision['id']]))
                changed.append(oid)
        rnd['changes'].append(dict(answer=answer['id'], decisions=[decision['id']],
                                   items=sorted(set(changed + list(replacements)))))
        if idx[qid].get('option_outcomes'):
            import option_outcomes
            outcome = idx[qid]['option_outcomes'][choice - 1]
            for raised in outcome['raises']:
                if option_outcomes.ID.fullmatch(raised):
                    previous_decision = idx[raised].get('resolved_by')
                    if previous_decision:
                        review.append(previous_decision + ': question reopened by ' + qid + ': ' + raised)
                    idx[raised]['status'] = 'open'
                    idx[raised].pop('resolved_by', None)
                else:
                    rnd['pending_followups'].append(raised)
                    review.append(qid + ': author follow-up question: ' + raised)
            rnd['pending_work'].extend(outcome['adds_steps'])
            review.append(qid + ': selected option outcomes and new work')
    candidate['version'] = dict(number=rnd['version'], previous_hash=canonicalize.contract_hash(contract),
                                changes=['Recorded round %d; applied unambiguous option answers.' % rnd['number']])
    rnd['agent_review'] = sorted(set(review))
    return candidate, pending, rnd['agent_review']
