from collections import defaultdict, deque

import start_scope as scope


UNASSIGNED = "flow-unassigned"
WORDS = {
    "en": {
        "heading": "{name} | {steps}, {questions}, {verdict}",
        "step_count": ("{n} step", "{n} steps"),
        "question_count": ("{n} open question", "{n} open questions"),
        "unassigned": "Service steps without a linked task",
        "unjudged": "readiness not assessed",
        "task_walk": "Task flowchart and transition details",
        "questions": "Open questions in this flow",
    },
    "ko": {
        "heading": "{name} | {steps}, {questions}, {verdict}",
        "step_count": ("{n}단계", "{n}단계"),
        "question_count": ("열린 질문 {n}건", "열린 질문 {n}건"),
        "unassigned": "연결된 과업이 없는 서비스 단계",
        "unjudged": "착수 판정 없음",
        "task_walk": "과업 순서도와 전이 상세",
        "questions": "이 흐름의 열린 질문",
    },
}


def _nearest(start: str, neighbors: dict, owners: dict) -> list:
    seen = {start}
    pending = deque(neighbors[start])
    while pending:
        sid = pending.popleft()
        if sid in seen:
            continue
        seen.add(sid)
        if owners.get(sid):
            return owners[sid]
        pending.extend(neighbors[sid])
    return []


def step_groups(index: scope.Index, model: dict) -> dict:
    known_tasks = {task["id"] for task in index.walk.get("tasks") or []}
    owners = {
        step["id"]: [tid for tid in scope.step_tasks(index, step) if tid in known_tasks]
        for step in model["steps"]
    }
    before, after = defaultdict(list), defaultdict(list)
    for edge in sorted(model["edges"], key=lambda edge: edge["kind"] != "main"):
        if edge["kind"] != "return":
            before[edge["to"]].append(edge["from"])
            after[edge["from"]].append(edge["to"])
    return {
        sid: tasks or _nearest(sid, before, owners) or _nearest(sid, after, owners) or [UNASSIGNED]
        for sid, tasks in owners.items()
    }


def screen_groups(screens: list, tasks: list, groups: dict, details: dict) -> dict:
    by_screen = defaultdict(list)
    for task in tasks:
        for transition in task.get("transitions") or []:
            screen = (transition.get("screen") or {}).get("ref")
            if screen and task["id"] not in by_screen[screen]:
                by_screen[screen].append(task["id"])
    memberships = {
        screen["id"]: list(dict.fromkeys([*groups.get(screen.get("step"), []), *by_screen[screen["id"]]]))
        for screen in screens
    }
    for sid, detail in details.items():
        for screen in (*detail["screens"], *detail["used_screens"]):
            owners = memberships[screen["screen"]]
            owners.extend(tid for tid in groups[sid] if tid not in owners)
    return memberships


def group_verdict(steps: list, task: dict) -> str:
    verdicts = [step["verdict"] for step in steps if not step["outside"]]
    if task.get("held"):
        verdicts.append("answer")
    return max(verdicts, key=scope.RANK.__getitem__, default="")


def heading(name: str, steps: int, questions: int, verdict: str, lang: str) -> str:
    words = WORDS[lang]
    return words["heading"].format(name=name, verdict=scope.WORDS[lang].get(verdict, words["unjudged"]),
                                   steps=words["step_count"][steps != 1].format(n=steps),
                                   questions=words["question_count"][questions != 1].format(n=questions))
