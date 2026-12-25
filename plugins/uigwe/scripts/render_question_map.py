from html import escape as esc

from question_map import QuestionMap
from question_map_layout import folded_boxes, folded_rows, name_column, stacked


def flow_edge(edge: dict, labels: dict) -> str:
    label = '%s → %s' % (labels[edge['from']], labels[edge['to']])
    if edge.get('label'):
        label += ': ' + edge['label']
    return ('<span class="flow-edge" data-edge="%s" role="img" title="%s" aria-label="%s">→</span>'
            % (esc(edge['id']), esc(label), esc(label)))


def task_groups(model: QuestionMap, shown: list, connections: list, labels: dict, drawn: set) -> list:
    w, ids = model.words, {s['id'] for s in model.boxes}
    out = []
    ranked = sorted(model.rows, key=lambda row: min(
        ({'current': 0, 'direct': 1, 'waiting': 2}[model.box_kind(s)] for s in row[2] if s in shown), default=3))
    for task_id, name, steps in ranked:
        selected = [s for s in steps if s in shown]
        if not selected:
            continue
        heading = '<p class="flow-task-name">%s</p>' % esc(name) if task_id != 'unassigned' else ''
        out.append('<div class="flow-task">%s<div class="flow-pair">' % heading)
        for i, step in enumerate(selected):
            if i:
                between = [e for e in connections if e['from'] == selected[i - 1]['id'] and e['to'] == step['id']]
                out.append('<div class="flow-gap">' + ''.join(flow_edge(e, labels) for e in between) + '</div>')
                drawn.update(e['id'] for e in between)
            kind = model.box_kind(step)
            noted = kind == 'waiting' or model.still_waiting(step)
            dependency = ''
            if noted:
                dependency = ''.join(
                    '<span class="flow-dependency" data-dependency-from="%s" data-dependency-to="%s" '
                    'role="img" aria-label="%s">%s</span>' % (
                        esc(r['id']), esc(step['id']), esc(labels[r['id']] + ' → ' + step['label'] + ': ' + w['dependency']),
                        esc(w['dependency'])) for r in step['reasons'] if r['kind'] == 'step' and r['id'] in ids)
            detail = model.waiting_reason(step, kind == 'waiting') if noted else model.option_condition(step)
            out.append('<div class="flow-box">%s<div class="flow-card %s" data-step="%s">'
                       '<small>%s</small><strong>%s</strong>%s</div></div>' % (
                           dependency, kind, esc(step['id']), esc(w[kind]), esc(step['label']),
                           '<p>%s</p>' % esc(detail) if detail else ''))
        out.append('</div></div>')
    return out


def diagram(model: QuestionMap, edges: list) -> str:
    w = model.words
    boxes = model.boxes
    labels = {s['id']: s['label'] for s in model.judgment['steps']}
    ids = {s['id'] for s in boxes}
    connections = [e for e in edges if e['from'] in ids and e['to'] in ids]
    drawn = set()
    later = folded_boxes(model)
    out = ['<section class="focus-map" aria-label="%s">' % esc(w['diagram'])]
    out.extend(task_groups(model, [s for s in boxes if s not in later], connections, labels, drawn))
    hidden = {s['id'] for s in later}
    loose = lambda inside: ['<p class="flow-connection">%s %s %s</p>' % (
        esc(labels[e['from']]), flow_edge(e, labels), esc(labels[e['to']]))
        for e in connections if e['id'] not in drawn and (bool({e['from'], e['to']} & hidden) == inside)]
    if later:
        groups = task_groups(model, later, connections, labels, drawn)
        out.append('<details class="waiting-steps"><summary>%s</summary>%s%s</details>' % (
            esc(w['waiting_boxes'].format(n=len(later))), ''.join(groups), ''.join(loose(True))))
    out.extend(loose(False))
    if not boxes:
        out.append('<p class="map-note">%s</p>' % esc(w['empty']))
    if len(boxes) > 6:
        title = labels.get(model.anchor, '')
        out = [out[0], '<details class="connected-steps"><summary>%s: %s</summary>' % (
            esc(title), esc(w['many_boxes'].format(n=len(boxes)))), ''.join(out[1:]), '</details>']
    return ''.join(out) + '</section>'


def step_detail(model: QuestionMap, step: dict) -> str:
    state = model.state_label(step)
    reasons = (model.words['default_detail'] if step['verdict'] == 'proposed' else
               '; '.join(model.reason_detail(r) for r in step['reasons']))
    return '<li>%s: %s%s</li>' % (esc(step['label']), esc(state), '<br>' + esc(reasons) if reasons else '')


def current_steps(model: QuestionMap, steps: list) -> str:
    return '<ul class="current-steps">' + ''.join('<li>%s: %s</li>' % (
        esc(s['label']), esc(model.state_label(s))) for s in steps) + '</ul>'


def task_row(model: QuestionMap, row: tuple, fold_steps: bool) -> str:
    tid, name, steps = row
    current = model.is_current(steps)
    tag = '<span class="current-tag">%s</span>' % esc(model.words['current_tag']) if current else ''
    classes = (' is-current' if current else '') + (' is-stacked' if stacked(model, row) else '')
    out = ['<div class="task-row%s" data-task="%s"><p class="task-label"><span class="task-name">%s</span>%s</p>'
           '<div class="task-bar" role="group" aria-label="%s">' % (
               classes, esc(tid), esc(name), tag, esc(model.words['bar'].format(name=name)))]
    for step in steps:
        label = step['label'] + ': ' + model.state_label(step)
        out.append('<span class="step-cell" data-step="%s" data-state="%s" role="img" title="%s" aria-label="%s"></span>'
                   % (esc(step['id']), model.state(step), esc(label), esc(label)))
    out.append('</div><p class="task-summary">%s</p>' % esc(model.summary(steps)))
    if current and not fold_steps:
        out.append(current_steps(model, steps))
    return ''.join(out) + '</div>'


def progress_map(model: QuestionMap, edges: list) -> str:
    w, key = model.words, str(model.candidate['n'])
    title = w['title'].format(total=model.judgment['steps_judged'], ready=model.judgment['steps_ready'])
    out = ['<section class="whole-map" data-region="progress-map" aria-labelledby="map-title-%s">'
           '<h2 id="map-title-%s"><label class="map-heading"><input class="map-toggle" type="checkbox" '
           'aria-controls="map-content-%s"><span>%s</span></label></h2>' % (key, key, key, esc(title))]
    conditions = model.conditions()
    if conditions:
        out.append('<p class="map-conditions">%s</p>' % esc(conditions))
    out.append('<div class="map-content" id="map-content-%s"><ul class="map-key" aria-label="%s">' % (key, esc(w['legend'])))
    out.extend('<li><span class="key-symbol %s" aria-hidden="true"></span>%s</li>' % (state, esc(w[state]))
               for state in ('ready', 'this', 'other'))
    bars = 'task-bars name-%d' % name_column(model)
    out.append('</ul><div class="%s">' % bars)
    current = [s for _, _, steps in model.rows if model.is_current(steps) for s in steps]
    fold_steps = len(current) > 6
    folded = folded_rows(model)
    for row in model.rows:
        if row not in folded:
            out.append(task_row(model, row, fold_steps))
    if folded:
        out.append('<details class="other-tasks"><summary>%s</summary><div class="%s">%s</div></details>' % (
            esc(w['folded_tasks'].format(tasks=sum(row[0] != 'unassigned' for row in folded),
                                        steps=sum(len(row[2]) for row in folded))), bars,
            ''.join(task_row(model, row, fold_steps) for row in folded)))
    out.append('</div>')
    if fold_steps:
        out.append('<details class="current-step-details"><summary>%s</summary>%s</details>' % (
            esc(w['step_list'].format(n=len(current), counts=model.counts(current))), current_steps(model, current)))
    remainder = model.remainder()
    if remainder:
        out.append('<p class="map-remainder">%s</p>' % esc(remainder))
    out.append('<details class="map-details"><summary>%s</summary><div class="detail-body"><p>%s</p>' % (
        esc(w['details']), esc(w['order'])))
    for tid, name, steps in model.rows:
        out.append('<section><h3>%s</h3><ul>%s</ul></section>' % (
            esc(name), ''.join(step_detail(model, s) for s in steps)))
    outside = [s['label'] for s in model.judgment['steps'] if s['outside']]
    if outside:
        out.append('<p>%s: %s</p>' % (esc(w['outside_names']), esc(', '.join(outside))))
    labels = {s['id']: s['label'] for s in model.judgment['steps']}
    if edges:
        out.append('<h3>%s</h3><ul class="edge-list">' % esc(w['edges']))
        out.extend('<li>%s → %s%s</li>' % (esc(labels[e['from']]), esc(labels[e['to']]),
                   ' (' + esc(e['label']) + ')' if e.get('label') else '') for e in edges)
        out.append('</ul>')
    out.append('</div></details></div></section>')
    return ''.join(out)


def render(model: QuestionMap, edges: list) -> str:
    return '<aside class="stage-aside" data-region="diagram">' + diagram(model, edges) + progress_map(model, edges) + '</aside>'
