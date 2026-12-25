from __future__ import annotations

from collections import defaultdict
from html import escape
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from render_contract import Ctx


SCREEN_SECTION = "fig-screen-tree"
RELATION_SECTION = "fig-relations"

CSS = """
.model-groups{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,24rem),1fr));gap:8px 24px}
.model-list{list-style:none;margin:6px 0;padding:0}
.model-screen{margin:4px 0;margin-inline-start:min(calc(var(--depth) * 16px),25%);
 border-inline-start:2px solid var(--guide);padding:3px 0 3px 9px}
.model-screen a,.model-meta a,.model-mark{line-height:24px}
.model-meta{color:var(--muted);font-size:14px}
.model-mark{color:var(--warn);font-size:14px;display:inline-block;margin-inline-end:12px}
.model-screen .model-mark{margin-inline-start:.5em}
.model-edge{max-width:48rem;padding:10px 0;border-bottom:1px solid var(--guide)}
.model-edge-label{font-weight:600;margin-bottom:6px}
.model-line{display:grid;grid-template-columns:minmax(0,1fr) minmax(68px,.54fr) minmax(0,1fr);
 gap:6px;align-items:center}
.model-entity{padding:6px 9px;border:1px solid var(--guide);border-radius:4px;background:var(--band)}
.model-connector{display:flex;gap:4px;align-items:center;font-size:14px;font-weight:600}
.model-connector::before{content:"";order:1;flex:1;border-top:2px solid var(--line)}
.model-connector span:last-child{order:2}
.model-edge.proposed .model-connector::before{border-top:2px dashed var(--warn)}
.model-edge.question .model-connector::before{border-top:2px dotted var(--warn)}
"""

LABELS = {
    "en": {
        "tree": "Screen tree", "relations": "Data relationships", "unplaced": "Frame unrecorded",
        "parent": "Parent screen", "identifier": "Identifier", "owner": "Owned by {name}",
        "none": "No owner", "cascade": "Deleting {source} also deletes {target}",
        "no_cascade": "Deleting {source} keeps {target}",
    },
    "ko": {
        "tree": "화면 트리", "relations": "데이터 관계도", "unplaced": "공통 틀 미기록",
        "parent": "부모 화면", "identifier": "식별자", "owner": "{name} 소유",
        "none": "소유자 없음", "cascade": "{source} 삭제 시 {target}도 삭제",
        "no_cascade": "{source} 삭제 시 {target} 유지",
    },
}


def _marks(ctx: Ctx, refs: list[str]) -> tuple[str, str]:
    state = ""
    links = []
    for kind in ("proposal", "question"):
        marks = ctx.marks_for(refs, (kind,))
        if marks:
            state = state or ("proposed" if kind == "proposal" else "question")
        links.extend(f'<a class="model-mark" href="{escape(href)}">{escape(text)}</a>'
                     for _, text, href in marks)
    return state, "".join(links)


def screen_tree(ctx: Ctx) -> str:
    frames = ctx.comp.get("frames") or []
    screens = ctx.comp.get("screens") or []
    if not frames and not any({"frame", "parent", "route", "placement_refs"} & screen.keys() for screen in screens):
        return ""
    labels = LABELS[ctx.L["lang"]]
    by_id = {screen["id"]: screen for screen in screens}
    groups = {frame["id"]: [] for frame in frames}
    groups[None] = []
    for screen in screens:
        frame = screen.get("frame")
        groups[frame if frame in groups else None].append(screen)
    out = [f'<section class="figsec" id="{SCREEN_SECTION}"><h2>{labels["tree"]}</h2><div class="model-groups">']
    for frame in [*frames, None]:
        fid = frame["id"] if frame else None
        members = groups[fid]
        if not frame and not members:
            continue
        name = escape(frame["name"]) if frame else labels["unplaced"]
        anchor = f' id="{escape(fid)}"' if fid else ""
        out.append(f'<div><h3{anchor}>{name}</h3>')
        if frame:
            out.append(_marks(ctx, frame["refs"])[1])
        if members:
            local = {screen["id"] for screen in members}
            children = defaultdict(list)
            for screen in members:
                parent = screen.get("parent")
                children[parent if parent in local else None].append(screen)
            out.append('<ul class="model-list" role="list">')
            stack = [(screen, 0) for screen in reversed(children[None])]
            drawn = set()
            for first in [None, *members]:
                if first is not None and first["id"] not in drawn:
                    stack.append((first, 0))
                while stack:
                    screen, depth = stack.pop()
                    sid = screen["id"]
                    if sid in drawn:
                        continue
                    drawn.add(sid)
                    out.append(f'<li class="model-screen" id="placement-{escape(sid)}" style="--depth:{depth}">'
                               f'<a href="#{escape(sid)}">{escape(screen["name"])}</a>')
                    if screen.get("route"):
                        out.append(f'<div class="model-meta">{escape(screen["route"])}</div>')
                    parent = screen.get("parent")
                    if parent in by_id and (parent not in local or depth == 0 or depth >= 5):
                        out.append(f'<div class="model-meta">{labels["parent"]} '
                                   f'<a href="#placement-{escape(parent)}">{escape(by_id[parent]["name"])}</a></div>')
                    out.append(_marks(ctx, screen.get("placement_refs", []))[1] + "</li>")
                    stack.extend((child, depth + 1) for child in reversed(children[sid]))
            out.append("</ul>")
        out.append("</div>")
    out.append("</div></section>")
    return "\n".join(out)


def _entity(ctx: Ctx, eid: str) -> str:
    item = ctx.get(eid)
    name = escape(item.get("name", eid))
    labels = LABELS[ctx.L["lang"]]
    out = [f'<div class="model-entity"><strong>{name}</strong>']
    if item.get("identifier"):
        out.append(f'<div class="model-meta">{labels["identifier"]} {escape(item["identifier"])}</div>')
    if item.get("attributes"):
        out.append(f'<div class="model-meta">{escape(", ".join(item["attributes"]))}</div>')
    return "".join(out) + "</div>"


def entity_graph(ctx: Ctx) -> str:
    picture = ctx.pic or {}
    entities = picture.get("entities") or []
    relations = picture.get("relations") or []
    if not entities and not relations:
        return ""
    labels = LABELS[ctx.L["lang"]]
    out = [f'<section class="figsec" id="{RELATION_SECTION}"><h2>{labels["relations"]}</h2>']
    linked = set()
    if relations:
        out.append('<ul class="model-list" role="list">')
        for relation in relations:
            source, target = relation["from"], relation["to"]
            linked.update((source, target))
            state, marks = _marks(ctx, relation["refs"])
            left, _, right = relation.get("cardinality", "?:?").partition(":")
            out.append(f'<li class="model-edge {state}" id="{escape(relation["id"])}">'
                       f'<p class="model-edge-label">{escape(relation["label"])}</p>'
                       '<div class="model-line">'
                       f'{_entity(ctx, source)}<div class="model-connector"><span>{escape(left)}</span>'
                       f'<span>{escape(right)}</span></div>{_entity(ctx, target)}</div>')
            names = {end: escape(ctx.get(relation[end]).get("name", relation[end])) for end in ("from", "to")}
            owner = relation.get("owner")
            if owner == "none":
                out.append(f'<p class="model-meta">{labels["none"]}</p>')
            elif owner in names:
                out.append(f'<p class="model-meta">{labels["owner"].format(name=names[owner])}</p>')
            if "cascade_delete" in relation:
                label = labels["cascade" if relation["cascade_delete"] else "no_cascade"]
                out.append(f'<p class="model-meta">{label.format(source=names["from"], target=names["to"])}</p>')
            out.append(marks + "</li>")
        out.append("</ul>")
    isolated = [_entity(ctx, item["id"]) for item in entities if item["id"] not in linked]
    if isolated:
        out.append('<div class="model-groups">' + "".join(isolated) + "</div>")
    out.append("</section>")
    return "\n".join(out)
