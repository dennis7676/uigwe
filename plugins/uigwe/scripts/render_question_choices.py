from html import escape as esc

import question_round as Q
import round_interaction as UI
import render_executive
import round_history

WORDS = {
    'ko': {'selected': '고른 안', 'reason': '추천 근거', 'impact': '착수 영향',
           'opinion': '의견 쓰기', 'content': '남길 내용', 'support': '선택 근거와 답안 양식',
           'why': '질문을 먼저 묻는 까닭', 'option_reason': '{option} 근거',
           'ordinal': '이번에 답할 {total}개 중 {n}번째',
           'blocking': '답해야 만들기 시작할 수 있는 질문', 'previous': '이전', 'next': '다음',
           'overview': '서비스 요약과 흐름 표시', 'progress': '답한 수와 질문 이동'},
    'en': {'selected': 'Selected', 'reason': 'Recommendation', 'impact': 'Build impact',
           'opinion': 'Write a comment', 'content': 'Your comment', 'support': 'Selection evidence and answer form',
           'why': 'Why this question comes first', 'option_reason': 'Evidence for {option}',
           'ordinal': 'Item {n} of {total} to answer this round',
           'blocking': 'An answer is needed before building can start', 'previous': 'Previous', 'next': 'Next',
           'overview': 'Service summary and flow views', 'progress': 'Answers selected and question navigation'},
}


def effect(label: str, value: str, specific: bool = False) -> str:
    return '<span class="effect-row%s"><b>%s</b><span class="value">%s</span></span>' % (
        ' effect-specific' if specific else '', esc(label), esc(value))


def choices(ctx, candidate: dict, judgment: dict) -> str:
    c, w, L, F = candidate, WORDS[ctx.lang], ctx.L, Q.FORM[ctx.lang]
    if c['kind'] not in ('options', 'proposal'):
        unit = ctx.unit(c['id'])
        proposal = ctx.get(unit['primary'].get('default_proposal')) if unit else {}
        if proposal.get('status') == 'proposed' and proposal.get('choice'):
            number = ctx.numbers()['proposal'].get(proposal['id'])
            notice = '<p class="exec-proposal"><strong>%s</strong> <a href="#p%s">%s</a></p>' % (
                esc(render_executive.WORDS[ctx.lang]['proof']), number, esc(proposal['choice']))
        else:
            notice = '<p class="exec-status">%s</p>' % ('제안 없음, 답이 필요합니다' if ctx.lang == 'ko' else 'No proposal, an answer is needed')
        return notice + '<p class="m">%s</p>' % esc(L['blank_answer']) + UI.text_field(c, 'answer', ctx.lang)
    outcomes = ctx.get(c['id']).get('option_outcomes') or []
    results = judgment.get('option_outcomes', {}).get(c['id'], [])
    out = ['<fieldset class="choices"><legend class="visually-hidden">%s</legend><ul class="opts choice-grid option-effects">'
           % esc(L['comment_row'] if c['kind'] == 'proposal' else ('선택지' if ctx.lang == 'ko' else 'Options'))]
    for i, option in enumerate(c['options'], 1):
        text = c['effects'][i - 1] if i <= len(c['effects']) else L['no_effect']
        if c['kind'] == 'proposal':
            text = L['prop_effect']
        heading = F['option'].format(n=i) + (' (' + L['recommended'] + ')' if i == 1 else '')
        label = ('<span class="choice-head">%s<span class="chosen">%s</span></span><strong>%s</strong>'
                 % (esc(heading), esc(w['selected']), esc(option)))
        label += effect(L['if_chosen'], text)
        if outcomes:
            from render_contract import render_option_outcome
            label += render_option_outcome(ctx, outcomes[i - 1], results[i - 1])
        if i == 1 and c.get('recommendation'):
            label += effect(w['reason'], c['recommendation'], True)
        out.append('<li>%s</li>' % UI.radio(c, i, label))
    out.append('</ul>')
    impact_reason = (ctx.get(c['id']).get('start_impact') or {}).get('reason')
    if impact_reason and not outcomes:
        out.append('<p class="shared-impact"><b>%s</b> %s</p>' % (esc(w['impact']), esc(impact_reason)))
    out.append('<ul class="opts none-options"><li>%s</li></ul></fieldset>' % UI.radio(
        c, F['none_fit'], '<span>%s</span><span class="chosen">%s</span>' % (esc(L['none_fit_row']), esc(w['selected']))))
    n = c['n']
    none_text = L['prop_none_fit'] if c['kind'] == 'proposal' else L['none_fit_text']
    out.append('<noscript><p>%s</p><p>%s</p></noscript>' % (esc(none_text), esc(L['comment_text'])))
    out.append('<div class="opinion js-only" data-region="opinion"><label class="opinion-toggle">'
               '<input type="checkbox" aria-controls="opinion-body-%s"><span>%s</span></label>'
               '<div id="opinion-body-%s" class="opinion-body"><p class="none-guide">%s</p>'
               '<label class="answer-text" for="comment-%s">%s<textarea id="comment-%s" name="comment-%s" '
               'data-answer="comment" data-item="%s" rows="3" aria-describedby="comment-guide-%s"></textarea></label>'
               '<p id="comment-guide-%s">%s</p></div></div>' % (
                   n, esc(w['opinion']), n, esc(none_text), n, esc(w['content']), n, n, n, n, n, esc(L['comment_text'])))
    return ''.join(out)


def supporting(ctx, entry) -> str:
    c, L, w = entry.candidate, ctx.L, WORDS[ctx.lang]
    out = ['<details class="supporting"><summary>%s</summary><div class="detail-body">' % esc(w['support'])]
    item = ('답안 항목 %d' if ctx.lang == 'ko' else 'Answer item %d') % c['n']
    out.append('<p class="question-origin">%s</p>' % esc(entry.badge + ' / ' + item))
    origin = round_history.question_origin(ctx.c, c['id'], ctx.lang)
    if origin:
        out.append('<p>%s</p>' % esc(origin))
    out.append('<p>%s: %s</p>' % (esc(L['where']), esc(entry.context)))
    if c.get('situation'):
        out.append('<p>%s</p>' % esc(c['situation']))
    if c.get('importance_recorded'):
        imp = c['importance']
        out.append('<h3>%s</h3><p>%s</p>' % (esc(w['why']), esc(L['why_now'].format(
            f=L['lvl'][imp['failure_impact']], r=L['lvl'][imp['reach']], c=L['lvl'][imp['change_cost']]))))
    unit = ctx.unit(c['id'])
    proposal = ctx.get(unit['primary'].get('default_proposal')) if unit else {}
    if c['kind'] == 'proposal':
        proposal = ctx.get(c['id'])
    if proposal.get('status') == 'proposed' and proposal.get('choice'):
        out.append('<p>%s</p><p>%s</p>' % (esc(proposal['choice']), esc(proposal.get('rationale', ''))))
    for i, option in enumerate(c['options'], 1):
        out.append('<section class="evidence-option"><h3>%s</h3><p>%s</p>' % (
            esc(w['option_reason'].format(option=Q.FORM[ctx.lang]['option'].format(n=i))), esc(option)))
        if i == 1 and c.get('recommendation'):
            out.append('<p>%s</p>' % esc(c['recommendation']))
        out.append('</section>')
    impact = (ctx.get(c['id']).get('start_impact') or {}).get('reason')
    if impact:
        out.append('<h3>%s</h3><p>%s</p>' % (esc(w['impact']), esc(impact)))
    out.append('<p><a href="#round-form">%s</a> <a href="#%s">%s</a></p></div></details>' % (
        esc(L['form_title']), esc(entry.key), esc(L['in_ledger'])))
    return ''.join(out)
