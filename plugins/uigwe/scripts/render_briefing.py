"""The opening decision sheet, driven by the same candidates as the answer form."""

from collections import deque
from dataclasses import dataclass
from html import escape
from itertools import groupby

import question_round as Q
import round_history
import round_interaction
import render_executive as visuals


WORDS = {
    "ko": {
        "title": "한눈에 보기", "users": "사용자", "tasks": "과업별 바로가기",
        "status": "착수 가능", "steps": "단계", "flow": "서비스 흐름",
        "modes": ("흐름 요약", "화면 모형", "사용 장면"), "switch": "흐름 표시 방식",
        "decide": "지금 정할 것", "none": "이번 회차에 답할 질문이 없습니다.",
        "impact": "{n}단계에 영향", "card": "문항 상세", "options": "선택지와 근거",
        "ledger": "전체 질문과 결정", "form": "답안 양식", "unplaced": "흐름 연결 확인",
        "no_models": "기록된 화면 모형이 없습니다.",
        "nav": ("요약", "결정", "도식", "착수", "근거"),
        "nav_readiness": "착수 {ready}/{total}", "nav_unknown": "착수 미판정",
    },
    "en": {
        "title": "At a glance", "users": "Users", "tasks": "Tasks",
        "status": "Build", "steps": "steps", "flow": "Service flow",
        "modes": ("Flow", "Models", "Scenes"), "switch": "Flow view",
        "decide": "Decide now", "none": "There are no questions to answer this round.",
        "impact": "Affects {n} steps", "card": "Details", "options": "Options",
        "ledger": "All questions and decisions", "form": "Answers", "unplaced": "Flow positions to confirm",
        "no_models": "No screen models are recorded.",
        "nav": ("Summary", "Decide", "Diagrams", "Build", "Evidence"),
        "nav_readiness": "Ready {ready}/{total}", "nav_unknown": "Build unassessed",
    },
}


@dataclass(frozen=True)
class Decision:
    key: str
    badge: str
    candidate: dict
    title: str
    detail: str
    context: str


def question_ref(ctx, candidate):
    return Q.page_number(ctx.c, candidate, ctx.numbers()) or ("question", candidate["n"])


def item_key(kind, number):
    return f'{"p" if kind == "proposal" else "q"}{number}'


def numbered(ctx, kind, number):
    return Q.FORM[ctx.lang]["page_" + kind].format(n=number).replace(
        "페이지의 " if ctx.lang == "ko" else " on the page", "")


def flow_stages(flow):
    """Keep lane changes, folding waits and short runs into their adjacent stage as needed. Every normal path
    (one per role that starts on its own) gives its own runs, and a fold stays inside one path while it can."""
    runs, path_of = [], []
    for n, chain in enumerate(flow.get("chains") or [flow["chain"]]):
        for _, group in groupby((flow["by"][sid] for sid in chain), key=lambda step: step["lane"]):
            runs.append(list(group))
            path_of.append(n)
    system_lanes = {lane["id"] for lane in flow["lanes"] if lane.get("system")}

    def into(j):
        return j + 1 if all(step["lane"] in system_lanes for step in runs[j]) else j - 1

    while len(runs) > 4:
        i = min(range(1, len(runs) - 1), key=lambda j: (
            path_of[into(j)] != path_of[j],
            not all(s["kind"] == "wait" for s in runs[j]), len(runs[j - 1]) + len(runs[j]), -j))
        if all(step["lane"] in system_lanes for step in runs[i]):
            adjacent = runs[i + 1]
            adjacent[:0] = runs.pop(i)
        else:
            runs[i - 1].extend(runs.pop(i))
        path_of.pop(i)
    while len(runs) < 4 and any(len(run) > 1 for run in runs):
        i = max(range(len(runs)), key=lambda j: len(runs[j]))
        mid = (len(runs[i]) + 1) // 2
        runs[i:i + 1] = [runs[i][:mid], runs[i][mid:]]
    return runs


def stage_for(flow, locations, anchor):
    queue = deque([anchor])
    seen = {anchor}
    while queue:
        sid = queue.popleft()
        if sid in locations:
            return locations[sid]
        for edge in flow["edges"]:
            prev = edge["from"]
            if edge["to"] == sid and edge.get("kind") != "return" and prev not in seen:
                seen.add(prev)
                queue.append(prev)
    return None


def strip(ctx, flow, entries, esc):
    words = WORDS[ctx.lang]
    stages = flow_stages(flow)
    locations = {step["id"]: i for i, run in enumerate(stages) for step in run}
    pin_groups = {}
    for decision in entries:
        anchor = ctx.scope_index.anchor_step(decision.candidate.get("anchor"))
        stage = stage_for(flow, locations, anchor)
        pin_groups.setdefault(stage, []).append(
            f'<label class="flow-pin" for="select-{decision.key}" title="{escape(decision.title)}">'
            f'<span class="visually-hidden">{escape(decision.badge)} </span>{decision.key.upper()}</label>')
    out = []
    if stages:
        out.append(f'<ol class="flow-strip" style="--stages:{len(stages)}">')
        for i, run in enumerate(stages):
            step = run[0]
            if i == len(stages) - 1 and ctx.get(step["lane"]).get("system"):
                step = next((s for s in run if not ctx.get(s["lane"]).get("system")), step)
            role = ctx.get(step["lane"]).get("label") or visuals.WORDS[ctx.lang]["unknown_actor"]
            pins = "".join(pin_groups.get(i, ()))
            out.append(f'<li class="flow-step"><span class="flow-role">{esc(role)}</span>'
                       f'<strong>{esc(step["label"])}</strong><div class="flow-point">{pins}</div></li>')
        out.append('</ol>')
    else:
        out.append(f'<p class="m">{esc(visuals.WORDS[ctx.lang]["no_path"])}</p>')
    if pin_groups.get(None):
        out.append(f'<div class="flow-unplaced"><span>{esc(words["unplaced"])}</span>'
                   + "".join(pin_groups[None]) + '</div>')
    return "".join(out)


def role_tasks(ctx, user_id):
    return [task for task in ctx.walk.get("tasks") or [] if any(
        ctx.get(condition).get("user_type") == user_id for condition in task.get("user_conditions") or [])]


def intro(ctx, summary, judgment, esc):
    words = WORDS[ctx.lang]
    users = []
    for user in ctx.c.get("user_types") or []:
        name = esc(user["name"])
        tasks = role_tasks(ctx, user["id"])
        # A role with multiple tasks opens its own index next to the grouped flow details.
        if tasks:
            name = f'<a href="#role-{escape(user["id"])}">{name}</a>'
        users.append(name)
    task_links = "".join(f'<li><a href="#{escape(t["id"])}">{esc(t["name"])}</a></li>'
                         for t in ctx.walk.get("tasks") or [])
    ready = (f'<a class="brief-ready" href="#scope">{words["status"]} '
             f'<strong>{judgment["steps_ready"]}/{judgment["steps_judged"]}</strong> {words["steps"]}</a>'
             if judgment["steps_judged"] else "")
    tasks = (f'<details class="brief-tasks"><summary>{words["tasks"]}</summary><ul>{task_links}</ul></details>'
             if task_links else "")
    audience = f'<p class="exec-users"><b>{words["users"]}</b> {", ".join(users)}</p>' if users else ""
    return (f'<div class="exec-intro"><h2 id="brief-title" class="visually-hidden">{words["title"]}</h2>'
            f'<p class="exec-summary">{esc(summary)}</p>{audience}'
            f'<div class="brief-jumps">{ready}{tasks}</div></div>')


def navigation(ctx, title, judgment):
    words = WORDS[ctx.lang]
    summary, decide, diagrams, scope, evidence = words["nav"]
    links = (("top", summary), ("brief-decisions", decide), ("overview", diagrams),
             ("scope", scope) if ctx.pic else ("evidence", evidence))
    ready, total = judgment["steps_ready"], judgment["steps_judged"]
    status = words["nav_readiness"].format(ready=ready, total=total) if ctx.pic and total else words["nav_unknown"]
    items = "".join(f'<a href="#{key}">{escape(label)}</a>' for key, label in links)
    return (f'<nav class="page-nav" aria-label="{escape(ctx.L["contents"])}"><div class="page-nav-inner">'
            f'<span class="page-nav-title" title="{escape(title)}">{escape(title)}</span>'
            f'<span class="page-nav-status">{escape(status)}</span>{items}</div></nav>')


def radio(key, group, panel, label, checked=False):
    selected = " checked" if checked else ""
    return (f'<input type="radio" class="visually-hidden" name="{group}" id="{key}" '
            f'aria-controls="{panel}" aria-label="{escape(label)}"{selected}>')


def mode_panels(ctx, flow, entries, esc):
    words = WORDS[ctx.lang]
    vis_words = visuals.WORDS[ctx.lang]
    units = [unit for entry in entries if entry.key.startswith("q")
             for unit in [ctx.unit(entry.candidate["id"])] if unit]
    screens = [s for s in ctx.comp.get("screens") or [] if s.get("blocks")]
    models = "".join(visuals.model_html(ctx, panel, vis_words, esc)
                     for panel in visuals.screen_models(ctx, flow, screens, units)) if screens else ""
    scenes = "".join(visuals.scene_html(ctx, flow, run, pins, vis_words, esc)
                     for run, pins in visuals.storyboard(ctx, flow, units))
    modes = ("flow", "screens", "scenes")
    labels = "".join(f'<label for="mode-{mode}">{label}</label>' for mode, label in zip(modes, words["modes"]))
    radios = "".join(radio(f"mode-{mode}", "brief-mode", f"view-{mode}", label, i == 0)
                     for i, (mode, label) in enumerate(zip(modes, words["modes"])))
    models = f'<div class="exec-visuals">{models}</div>' if models else f'<p>{words["no_models"]}</p>'
    scenes = f'<div class="exec-visuals">{scenes}</div>' if scenes else f'<p>{vis_words["no_path"]}</p>'
    return (f'{radios}<div class="flow-head"><h2><a href="#fig-flow">{words["flow"]}</a></h2>'
            f'<div class="mode-tabs" role="group" aria-label="{words["switch"]}">{labels}</div></div>'
            + "".join(f'<div id="view-{mode}" class="view-panel">{body}</div>'
                      for mode, body in zip(modes, (strip(ctx, flow, entries, esc), models, scenes))))


def decision_panels(ctx, entries, impacts, esc):
    words = WORDS[ctx.lang]
    if not entries:
        return f'<p class="brief-none" id="brief-decisions">{words["none"]}</p>'
    index, cards = [], []
    corner = '<svg viewBox="0 0 6 6"><path d="M0 0L6 6" vector-effect="non-scaling-stroke"/></svg>'
    corners = '<span class="decision-corners" aria-hidden="true">' + corner * 4 + '</span>'
    for entry in entries:
        key, badge, title = entry.key, entry.badge, entry.title
        badge += (' / 답안 항목 %d' if ctx.lang == 'ko' else ' / Answer item %d') % entry.candidate['n']
        origin = round_history.question_origin(ctx.c, entry.candidate['id'], ctx.lang)
        if origin:
            badge += ' / ' + origin
        impact = impacts.get(entry.candidate["id"])
        names = [ctx.step_label(sid)
                 for sid in (impact or {}).get('steps_touched', [])]
        stamp = ('<p class="decision-impact">' + ('연결 단계: ' if ctx.lang == 'ko' else 'Linked steps: ')
                 + esc(', '.join(names)) + '</p>') if names else ''
        link = words["options"] if entry.candidate["options"] else words["card"]
        explanation = f'<p class="decision-context">{esc(entry.context)}</p>' if entry.context else ""
        index.append(f'<label for="select-{key}"><b aria-hidden="true">{key.upper()}</b>'
                     f'<span class="visually-hidden">{esc(badge)} </span><span class="question-title">{esc(title)}</span></label>')
        cards.append(f'<article class="exec-decision" id="brief-{key}" aria-labelledby="title-{key}">'
                     f'{corners}<p class="decision-number">{esc(badge)}</p><h3 tabindex="-1" id="title-{key}">{esc(title)}</h3>{explanation}{stamp}'
                     f'<div class="decision-links"><div class="decision-options"><h4>{link}</h4>{entry.detail}</div>'
                     f'<a href="#round-form">{words["form"]}</a></div></article>')
    return (f'<div class="decision-index" id="brief-decisions"><h2>{words["decide"]}</h2>'
            f'<div class="question-tabs" role="group" aria-label="{words["decide"]}">{"".join(index)}</div></div>'
            f'<div class="decision-panels">{"".join(cards)}</div>'
            f'<div class="round-nav js-only"><button type="button" id="round-prev">'
            f'{"이전" if ctx.lang == "ko" else "Previous"}</button> '
            f'<span id="round-position" role="status">1/{len(entries)}</span> '
            f'<button type="button" id="round-next">{"다음" if ctx.lang == "ko" else "Next"}</button> '
            f'<button type="button" id="round-export" hidden>{round_interaction.WORDS[ctx.lang]["export"]}</button></div>')


def selection_css(entries):
    """Give the radio group a finite set of selectors without scripts or per-case styles."""
    groups = []
    for entry in entries:
        key = entry.key
        checked = f'#select-{key}:checked'
        label = f'label[for="select-{key}"]'
        groups.append(f'{checked} ~ .decision-panels #brief-{key}{{display:block}}'
                      f'{checked} ~ * {label}{{color:var(--accent);font-weight:650}}'
                      f'{checked} ~ .exec-flow .flow-point {label}::after{{display:block}}'
                      f'#select-{key}:focus-visible ~ * {label}'
                      '{outline:1px solid var(--focus);outline-offset:-2px}')
        for i in range(1, 5):
            groups.append(f'.exec:has({checked} ~ .exec-flow .flow-step:nth-child({i}) {label}):has(#mode-flow:checked)'
                          f'{{--branch-display:block;--branch-stage:{i}}}')
    return "".join(groups)


def render(ctx, flow, summary, judgment, cards, warnings, esc):
    entries = cards
    selected = {entry.candidate["id"]: entry.key for entry in entries}
    alert_rows = []
    for text, targets in warnings:
        controls = []
        for cid, href, badge in targets:
            if cid in selected:
                controls.append(f'<label for="select-{selected[cid]}">{esc(badge)}</label>')
            else:
                controls.append(f'<a href="{escape(href)}">{esc(badge)}</a>')
        risk = esc(ctx.L["al_conflict"])
        note = esc(text)
        alert_rows.append(f'<li><a class="brief-risk" href="#fig-intent">{risk}</a> '
                          f'<span class="warning-text">{note}</span>'
                          f'<details class="brief-mobile-risk"><summary>{risk}</summary>'
                          f'<p>{note}</p></details> {" ".join(controls)}</li>')
    alert = f'<ul class="brief-warnings">{"".join(alert_rows)}</ul>' if alert_rows else ""
    inputs = "".join(radio(f"select-{entry.key}", "brief-decision", f"brief-{entry.key}",
                           f"{entry.badge}. {entry.title}", i == 0) for i, entry in enumerate(entries))
    impacts = {u["question"]: u for u in (*judgment["unlock"], *judgment["question_impact"])}
    panels = decision_panels(ctx, entries, impacts, esc)
    return (f'<div class="exec" role="region" aria-labelledby="brief-title">'
            f'{intro(ctx, summary, judgment, esc)}{round_history.summary(ctx.c, judgment, ctx.lang)}{inputs}{alert}'
            f'<div class="exec-flow">{mode_panels(ctx, flow, entries, esc)}</div>{panels}</div>',
            selection_css(entries))
