from itertools import groupby


WORDS = {
    "en": {
        "format_f": "{n} screens with recorded blocks. Shown as screen models.",
        "format_a": "No screens with recorded blocks. Shown as scenes from the normal path.",
        "no_path": "The contract has no normal path to illustrate.",
        "proof": "Proposal, needs confirmation", "check": "Needs confirmation",
        "unknown_actor": "Role to confirm", "pin": "question {n}", "roles": "{actor} / {name}",
    },
    "ko": {
        "format_f": "블록이 기록된 화면 {n}개가 있어 화면 모형으로 설명합니다.",
        "format_a": "블록이 기록된 화면이 없어 정상 경로를 사용 장면으로 설명합니다.",
        "no_path": "계약에 정상 경로가 기록되지 않았습니다.",
        "proof": "제안, 확인 필요", "check": "확인 필요",
        "unknown_actor": "행위자 확인 필요", "pin": "질문 {n}", "roles": "{actor} / {name}",
    },
}


def question_step(ctx, unit):
    anchor = unit["anchor"]
    return ctx.get(anchor).get("from") if (anchor or "").startswith("FLOW-") else anchor


def screen_lane(ctx, flow, screen):
    sid = ctx.get(screen.get("step")).get("lane")
    if sid and not ctx.get(sid).get("system"):
        return sid
    user_types = set()
    notices = {timing["id"] for timing in ctx.comp.get("timings") or []
               if (timing.get("notice") or {}).get("screen") == screen["id"]}
    for task in ctx.walk.get("tasks") or []:
        for transition in task.get("transitions") or []:
            if ((transition.get("screen") or {}).get("ref") != screen["id"]
                    and (transition.get("time") or {}).get("ref") not in notices):
                continue
            if transition["actor"].startswith("UT-"):
                user_types.add(transition["actor"])
            else:
                user_types.update(ctx.get(cid).get("user_type") for cid in task.get("user_conditions") or [])
    lanes = [lane["id"] for lane in flow["lanes"] if user_types.intersection(lane.get("user_types") or [])]
    return lanes[0] if len(lanes) == 1 else None


def screen_models(ctx, flow, screens, units):
    order = {sid: i for i, sid in enumerate(flow["chain"])}
    branch_order = {step["id"]: i for i, step in enumerate(flow["steps"])}
    questions = {"#q%d" % unit["n"]: unit["n"] for unit in units}
    at_step = {unit["n"]: question_step(ctx, unit) for unit in units}
    unmodeled = {(screen.get("step"), questions[href])
                 for screen in ctx.comp.get("screens") or [] if not screen.get("blocks")
                 for _, _, href in ctx.marks_for(screen.get("basis"), ("question",)) if href in questions}
    panels = []
    for i, screen in enumerate(screens):
        sid = screen.get("step")
        panel = {"name": screen["name"], "step": sid, "lane": screen_lane(ctx, flow, screen),
                 "blocks": screen["blocks"], "pins": {}, "order": i}
        for j, block in enumerate(screen["blocks"]):
            for _, _, href in ctx.marks_for([block["open"]] if block.get("open") else [], ("question",)):
                if href in questions:
                    panel["pins"].setdefault(questions[href], j)
        for _, _, href in ctx.marks_for(screen.get("basis"), ("question",)):
            if href in questions:
                panel["pins"].setdefault(questions[href], None)
        for n, target in at_step.items():
            if sid and sid == target and (sid, n) not in unmodeled:
                panel["pins"].setdefault(n, None)
        panels.append(panel)

    moves = (ctx.pic or {}).get("data_flows") or []
    for channel in (ctx.pic or {}).get("channels") or []:
        incoming = [m for m in moves if m["to"] == channel["id"] and m["from"] != channel["id"]]
        for mv in moves:
            if mv["from"] != channel["id"] or not mv["to"].startswith("LANE-") or not incoming:
                continue
            shared = {ref for move in incoming for ref in move["refs"]} & set(channel["refs"])
            related = [step for step in flow["steps"] if set(step["refs"]) & shared
                       and ctx.get(step["lane"]).get("system")]
            if not related:
                continue
            step = min(related, key=lambda s: (s["id"] not in order, order.get(s["id"], branch_order[s["id"]])))
            pins = {n: 0 for n, target in at_step.items() if target == step["id"]}
            if pins:
                panels.append({"name": channel["label"], "step": step["id"], "lane": mv["to"],
                               "blocks": [{"kind": "notice", "label": mv["label"]}], "pins": pins,
                               "order": len(panels), "refs": channel["refs"] + mv["refs"]})
            break

    def sequence(panel):
        sid = panel["step"]
        return sid not in order, order.get(sid, branch_order.get(sid, len(branch_order))), panel["order"]

    chosen, covered, roles = [], set(), set()
    role_goal = min(2, len({p["lane"] for p in panels if p["lane"]}))
    while panels and len(chosen) < 3:
        def priority(panel):
            available = panel["pins"].keys() - covered
            return (-len(available), -sum(panel["pins"][n] is not None for n in available),
                    panel["lane"] is None or panel["lane"] in roles, sequence(panel))

        different = [p for p in panels if p["lane"] and p["lane"] not in roles]
        need_roles = role_goal - len(roles)
        pool = different if need_roles >= 3 - len(chosen) and different else panels
        panel = min(pool, key=priority)
        panels.remove(panel)
        panel["pins"] = {n: block for n, block in panel["pins"].items() if n not in covered}
        covered.update(panel["pins"])
        if panel["lane"]:
            roles.add(panel["lane"])
        chosen.append(panel)
    return sorted(chosen, key=sequence)


def storyboard(ctx, flow, units):
    """Scenes of the normal paths: every role that starts on its own adds the scenes of its path, and a scene never
    mixes two paths."""
    paths = [[list(group) for _, group in groupby((flow["by"][sid] for sid in chain), key=lambda step: step["lane"])]
             for chain in flow.get("chains") or [flow["chain"]]]
    at_step = {unit["n"]: question_step(ctx, unit) for unit in units}
    if sum(not ctx.get(run[0]["lane"]).get("system") for runs in paths for run in runs) >= 3:
        folded = []
        for runs in paths:
            human_runs, opening = [], []
            for run in runs:
                if not ctx.get(run[0]["lane"]).get("system"):
                    human_runs.append(opening + run)
                    opening = []
                elif human_runs:
                    human_runs[-1].extend(run)
                else:
                    opening.extend(run)
            if opening:  # a path with no human step keeps its service steps as one scene
                human_runs.append(opening)
            folded.append(human_runs)
        paths = folded
    runs = [run for runs in paths for run in runs]
    firsts, n = [], 0
    for runs_ in paths:
        if runs_:
            firsts.append(n)
        n += len(runs_)
    while runs and len(runs) < 3:
        i = max(range(len(runs)), key=lambda j: len(runs[j]))
        if len(runs[i]) < 2:
            break
        mid = (len(runs[i]) + 1) // 2
        runs[i:i + 1] = [runs[i][:mid], runs[i][mid:]]
    if len(runs) > 4:
        keep = {0, len(runs) - 1, *firsts}  # the first scene of every path and the last scene stay
        middle = sorted((i for i in range(1, len(runs) - 1) if i not in keep), key=lambda i: (
            -sum(step["id"] in at_step.values() for step in runs[i]), i))[:max(0, 4 - len(keep))]
        runs = [runs[i] for i in sorted(keep | set(middle))]
    return [(run, [n for n, sid in at_step.items() if any(step["id"] == sid for step in run)]) for run in runs]


def pin(n, words, esc):
    return '<label class="exec-pin" for="select-q%d"><span class="visually-hidden">%s </span>Q%d</label>' % (
        n, esc(words["pin"].format(n=n)), n)


def model_html(ctx, panel, words, esc):
    actor = ctx.get(panel["lane"]).get("label") or words["unknown_actor"]
    pins = panel["pins"]
    heading = words["roles"].format(actor=actor, name=panel["name"])
    channel = bool(panel.get("refs"))
    model_class = "exec-model exec-channel" if channel else "exec-model"
    out = ['<article class="%s"><div class="exec-panel-title"><h3>%s</h3>%s</div>' % (
        model_class, esc(heading), "".join(pin(n, words, esc) for n, i in pins.items() if i is None)),
        '<ul class="exec-blocks">']
    for i, block in enumerate(panel["blocks"]):
        uncertain = block.get("open")
        refs = [uncertain] if uncertain else panel.get("refs", [])
        proposed = any(ctx.is_proposal(r) for r in refs)
        status = words["proof"] if proposed else words["check"] if uncertain or ctx.marks_for(refs) else ""
        alerts = '<small class="exec-status">%s</small>' % esc(status) if status else ""
        slot = '<span class="exec-slot" aria-hidden="true"></span>' if block["kind"] != "action" else ""
        out.append('<li class="exec-block %s"><span>%s%s</span>%s%s</li>' % (
            block["kind"], esc(block["label"]), alerts, slot,
            "".join(pin(n, words, esc) for n, j in pins.items() if j == i)))
    out.append("</ul></article>")
    return "".join(out)


PEOPLE = (
    '<circle cx="73" cy="32" r="14"/><path d="M48 78v-9a25 25 0 0 1 50 0v9z"/>'
    '<rect class="exec-prop" x="90" y="48" width="15" height="23" rx="2"/>',
    '<path d="M62 23q15-16 30 0v8a15 15 0 0 1-30 0zM48 78v-8a29 25 0 0 1 58 0v8z"/>'
    '<path class="exec-prop" d="M68 59h24v16H68zM73 56h14v6H73z"/>',
    '<circle cx="77" cy="32" r="15"/><path d="M48 78v-7a29 24 0 0 1 58 0v7z"/>'
    '<path class="exec-prop" d="M55 58l12-5 11 5 12-5 11 5v14l-11-5-12 5-11-5-12 5z"/>',
)


def scene_html(ctx, flow, run, pins, words, esc):
    lane = next((ctx.get(step["lane"]) for step in run if not ctx.get(step["lane"]).get("system")),
                ctx.get(run[0]["lane"]))
    i = next((i for i, item in enumerate(flow["lanes"]) if item["id"] == lane.get("id")), 0)
    art = PEOPLE[i % len(PEOPLE)]
    backdrop = ""
    if any(step["kind"] == "outside" for step in run):
        art = '<circle cx="73" cy="32" r="14"/><path d="M48 78v-9a25 25 0 0 1 50 0v9z"/>'
        backdrop = '<path d="M98 78V16h32v62M111 78V29h12v49"/><path d="M14 78h26m-22-7h17m-13-7h8"/>'
    elif any(step["kind"] == "wait" for step in run):
        backdrop = '<circle cx="117" cy="27" r="13"/><path d="M117 19v8l5 3"/>'
    elif lane.get("id"):
        backdrop = '<path d="M18 46V19h26v27zM31 19v27M18 32h26"/>'
    if lane.get("system"):
        art = '<rect x="49" y="24" width="56" height="38" rx="3"/><path d="M77 62v14m-16 0h32"/>'
    action = " / ".join(dict.fromkeys(
        step["label"] if step["lane"] == lane.get("id") else
        "%s: %s" % (ctx.get(step["lane"]).get("label", ""), step["label"]) for step in run))
    proposed = any(ctx.is_proposal(ref) for step in run for ref in step.get("refs") or [])
    status = '<small class="exec-status">%s</small>' % esc(words["proof"]) if proposed else ""
    quote = next((ctx.get(step["dialogue"]).get("quote") for step in run
                  if step.get("dialogue") and step["dialogue"] not in ctx.issues), "")
    dialogue = '<blockquote>%s</blockquote>' % esc(quote) if quote else ""
    return ('<article class="exec-scene"><div class="exec-art"><svg viewBox="0 0 154 84" aria-hidden="true">'
            '<g class="exec-ground"><path d="M8 78H146"/>%s</g>%s</svg><div class="exec-scene-pins">%s</div></div>'
            '<h3>%s</h3><p>%s</p>%s%s</article>' % (
                backdrop, art, "".join(pin(n, words, esc) for n in pins), esc(lane.get("label") or words["unknown_actor"]),
                esc(action), status, dialogue))
