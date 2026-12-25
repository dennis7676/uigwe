from html import escape as esc

import render_briefing as B
import render_question_choices as choices
import render_question_map as maps
import round_history
import round_interaction as UI
from question_map import QuestionMap
from question_opening_style import CSS


def render(ctx, flow, summary, judgment, entries, warnings, escape):
    w = choices.WORDS[ctx.lang]
    inputs = ''.join(B.radio('select-' + e.key, 'brief-decision', 'brief-' + e.key,
                             e.badge + '. ' + e.title, i == 0) for i, e in enumerate(entries))
    out = ['<div class="exec question-opening" role="region" aria-labelledby="brief-title">'
           '<h2 id="brief-title" class="visually-hidden">%s</h2>%s<div class="decision-panels" id="brief-decisions">'
           % (esc(B.WORDS[ctx.lang]['decide']), inputs)]
    selectors = []
    for i, entry in enumerate(entries):
        key = entry.key
        model = QuestionMap(judgment, entry.candidate, [e.candidate for e in entries],
                            ctx.scope_index.anchor_step(entry.candidate.get('anchor')), ctx.lang)
        heading_id = 'question-title' if i == 0 else 'question-title-' + key
        out.append('<div class="question-layout" id="layout-%s">%s<article class="exec-decision" '
                   'id="brief-%s" data-region="question" aria-labelledby="%s">' % (
                       key, maps.render(model, flow['edges']), key, heading_id))
        out.append('<p class="question-meta">%s%s</p><h2 tabindex="-1" id="%s">%s</h2>' % (
            esc(w['ordinal'].format(total=len(entries), n=i + 1)),
            ' <span>' + esc(w['blocking']) + '</span>' if entry.candidate['blocking'] else '', heading_id, esc(entry.title)))
        for text, targets in warnings:
            if any(cid == entry.candidate['id'] for cid, _, _ in targets):
                out.append('<p class="question-context">%s: %s</p>' % (esc(ctx.L['al_conflict']), esc(text)))
        explanation = model.explanation()
        if explanation:
            out.append('<p class="map-assumption">%s</p>' % esc(explanation))
        out.append(choices.choices(ctx, entry.candidate, judgment))
        out.append(choices.supporting(ctx, entry))
        out.append('</article></div>')
        selectors.append('.answers-enabled .question-opening:has(#select-%s:checked) #layout-%s{display:contents}' % (key, key))
        selectors.append('.question-opening:has(#select-%s:checked) label[for="select-%s"]'
                         '{color:var(--accent);font-weight:650;background:var(--selected)}' % (key, key))
        selectors.append('#select-%s:focus-visible ~ .round-controls label[for="select-%s"]'
                         '{outline:2px solid var(--focus);outline-offset:3px}' % (key, key))
    tabs = ''.join('<label for="select-%s" title="%s"><span>%s</span><span class="visually-hidden">: %s</span></label>' % (
        e.key, esc(e.title), i + 1, esc(e.title)) for i, e in enumerate(entries))
    navigation = '<div class="question-tabs" role="group" aria-label="%s">%s</div>' % (esc(w['progress']), tabs)
    out.append('</div><div class="round-controls"><div class="round-nav js-only">'
               '<button type="button" id="round-prev">%s</button>'
               '<span id="round-position" role="status">1/%s</span>'
               '<button type="button" id="round-next">%s</button>'
               '<button type="button" id="round-export" hidden>%s</button></div>%s</div>' % (
                   esc(w['previous']), len(entries), esc(w['next']), esc(UI.WORDS[ctx.lang]['export']),
                   UI.export_bar(ctx.c, ctx.lang, navigation)))
    old = archive(ctx, flow, summary, judgment, entries, warnings, escape)
    out.append('<details class="opening-archive"><summary>%s</summary>%s</details></div>' % (esc(w['overview']), old))
    return ''.join(out), CSS + ''.join(selectors)


def archive(ctx, flow, summary, judgment, entries, warnings, escape):
    selected = {e.candidate['id']: e.key for e in entries}
    out = [B.intro(ctx, summary, judgment, escape).replace('id="brief-title"', 'id="archive-brief-title"'),
           round_history.summary(ctx.c, judgment, ctx.lang)]
    if warnings:
        out.append('<ul class="brief-warnings">')
        for text, targets in warnings:
            controls = ['<label for="select-%s">%s</label>' % (selected[cid], esc(badge)) if cid in selected else
                        '<a href="%s">%s</a>' % (esc(href), esc(badge)) for cid, href, badge in targets]
            out.append('<li><a class="brief-risk" href="#fig-intent">%s</a> <span class="warning-text">%s</span> %s</li>' % (
                escape(ctx.L['al_conflict']), escape(text), ' '.join(controls)))
        out.append('</ul>')
    out.append('<div class="exec-flow">' + B.mode_panels(ctx, flow, entries, escape) + '</div>')
    return ''.join(out)
