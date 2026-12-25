from __future__ import annotations

from collections import defaultdict
from html import escape

from architecture_graph import Graph, Link


WORDS = {
    "en": {
        "title": "Backend architecture", "online": "Online components", "offline": "Offline operations",
        "unknown": "Online or offline unrecorded", "screen": "Screen", "process": "Processing",
        "store": "Storage", "channel": "External channel", "work": "People and places", "material": "Materials",
        "decided": "Decided", "proposed": "Proposal", "open": "Open", "not_specified": "Absent from source",
        "sequence": "Normal path follows {steps}.", "sequences": "Each role has its own normal path: {steps}.",
        "path_start": "Normal path of {role}", "other": "Other components",
        "key": "Circled numbers show the normal path. Match repeated # numbers to follow connections. Orange dotted arrows need confirmation.",
        "handoff": "Handoff", "unresolved": "Connection needs confirmation", "links": "Connection details",
        "check": "Needs confirmation", "short_check": "Check",
        "counts": "Information movements shown: {shown}. Endpoints unresolved: {missing}.",
        "details": "See information movement and retention", "empty": "No components recorded",
    },
    "ko": {
        "title": "백엔드 구조도", "online": "온라인 구성", "offline": "오프라인 운영",
        "unknown": "온라인, 오프라인 구분 미기록", "screen": "화면", "process": "처리",
        "store": "저장", "channel": "외부 통로", "work": "사람이 하는 일과 장소", "material": "자료",
        "decided": "정해짐", "proposed": "제안", "open": "열림", "not_specified": "원문에 없음",
        "sequence": "정상 경로는 {steps} 순서입니다.", "sequences": "역할마다 정상 경로가 따로 있습니다: {steps}.",
        "path_start": "{role}의 정상 경로", "other": "경로 주변 구성",
        "key": "원 안의 숫자는 정상 경로 순서입니다. 같은 # 번호는 이어지는 연결입니다. 주황 점선은 확인 필요입니다.",
        "handoff": "인계", "unresolved": "연결 확인 필요", "links": "연결 상세",
        "check": "확인 필요", "short_check": "확인 필요",
        "counts": "정보 이동 표시 {shown}건, 연결 확인 필요 {missing}건.",
        "details": "정보 이동과 보존 기간 보기", "empty": "기록된 구성 없음",
    },
}
MODES = ("online", "offline", "unknown")
MODE_MEANING = {
    "ko": {"online": "기기와 서버의 화면, 자동 처리, 저장, 디지털 통로입니다.",
           "offline": "사람이 직접 하는 일, 물리 자료, 현장 방문입니다.",
           "unknown": "원문에서 온라인 또는 오프라인을 확인할 수 없습니다."},
    "en": {"online": "Screens, automated processing, storage and digital channels on devices or servers.",
           "offline": "Work people do manually, physical materials and on-site visits.",
           "unknown": "The source does not confirm whether these components are online or offline."},
}
ARROW = " &#8594; "


def intermediate_paths(first_hops: dict[str, Link], graph: dict[str, dict[str, Link]],
                       target: str, available: set[str]) -> list[list[Link]]:
    paths = []
    for middle, first in first_hops.items():
        if middle not in available:
            continue
        for next_id, second in graph[middle].items():
            if next_id == target:
                paths.append([first, second])
            elif next_id in available and next_id != middle and target in graph[next_id]:
                paths.append([first, second, graph[next_id][target]])
    return paths


def trace(graph: Graph) -> tuple[list[str], list[Link | None], set[tuple[str, str]]]:
    """The normal paths projected on the components, one role's path after another. No link joins two paths."""
    path, spine, refined = [], [], set()
    for chain in graph.flow.get("chains") or [graph.flow["chain"]]:
        p, s, r = trace_chain(graph, chain)
        if path and p:
            spine.append(None)
        path += p
        spine += s
        refined |= r
    return path, spine, refined


def trace_chain(graph: Graph, chain: list[str]) -> tuple[list[str], list[Link | None], set[tuple[str, str]]]:
    if not chain:
        return [], [], set()
    projected = [graph.alias.get(sid, sid) for sid in chain]
    path = projected[:1]
    spine = []
    refined = set()
    pairs = defaultdict(list)
    confirmed = defaultdict(dict)
    for link in graph.links:
        pairs[link.source, link.target].append(link)
        if link.confirmed:
            if link in graph.corroborated or link.target not in confirmed[link.source]:
                confirmed[link.source][link.target] = link
    available = {oid for oid, node in graph.nodes.items()
                 if node.kind in ("store", "channel", "screen") and oid not in projected}
    i = 1
    while i < len(chain):
        current, target = path[-1], projected[i]
        if target == current:
            i += 1
            continue
        candidates = intermediate_paths(confirmed[current], confirmed, target, available)
        candidates = [p for p in candidates if len(p) == 2]
        if (not candidates and i + 1 < len(chain) and graph.ctx.get(chain[i])["kind"] == "wait"
                and graph.nodes[target].status != "decided" and projected[i + 1] not in path):
            alternatives = intermediate_paths(confirmed[current], confirmed, projected[i + 1], available)
            shortest = min(map(len, alternatives), default=0)
            candidates = [p for p in alternatives if len(p) == shortest]
            if len(candidates) == 1:
                i += 1
        if len(candidates) == 1:
            if candidates[0][-1].target == target:
                refined.add((current, target))
            spine.extend(candidates[0])
            path.extend(link.target for link in candidates[0])
            available.difference_update(path)
        else:
            links = pairs[current, target]
            spine.append(confirmed[current].get(target) or (links[0] if links else None))
            path.append(target)
        i += 1
    return path, spine, refined


class Figure:
    def __init__(self, graph: Graph):
        self.graph = graph
        self.words = WORDS[graph.ctx.lang]
        path, spine, refined = trace(graph)
        self.steps = defaultdict(list)
        for i, oid in enumerate(path, 1):
            self.steps[oid].append(i)
        self.path = list(self.steps)
        self.path_modes = [mode for mode in MODES if any(graph.nodes[oid].mode == mode for oid in self.path)]
        self.centers = {mode: 300 * (i + .5) / len(self.path_modes) for i, mode in enumerate(self.path_modes)}
        neighbors = set(zip(self.path, self.path[1:]))
        # where the normal path of another role that starts on its own begins, with the first role on it
        self.path_starts = {}
        for chain in (graph.flow.get("chains") or [])[1:]:
            if not chain:
                continue
            lanes = [graph.ctx.get(graph.ctx.get(sid).get("lane")) for sid in chain]
            lane = next((ln for ln in lanes if not ln.get("system")), lanes[0])
            self.path_starts.setdefault(graph.alias.get(chain[0], chain[0]), lane.get("label", ""))
        self.spine = {(link.source, link.target): link for link in spine if link is not None
                      and (link.source, link.target) in neighbors}
        self.links = [link for link in graph.links if not (link.transition and not link.label
                      and (link.source, link.target) in refined
                      and len(self.steps[link.source]) == len(self.steps[link.target]) == 1)]
        self.numbers = {id(link): i for i, link in enumerate(self.links, 1)}
        self.ports = defaultdict(list)
        direct = {id(link) for link in self.spine.values()}
        for link in self.links:
            if id(link) not in direct:
                self.ports[link.source].append((link, True))
                self.ports[link.target].append((link, False))

    def wire(self, link: Link, number: int) -> str:
        a, b = (self.graph.nodes[oid].mode for oid in (link.source, link.target))
        x1, x2 = self.centers[a], self.centers[b]
        side = "right" if x2 >= 225 else "left"
        state = "arch-confirmed" if link.confirmed else "arch-check"
        handoff = {a, b} == {"online", "offline"}
        title = link.label or self.graph.nodes[link.target].label
        tags = [f"#{number}"]
        if 0 < len(link.label) <= 11:
            tags.append(link.label)
        if handoff:
            tags.append(self.words["handoff"])
        if not link.confirmed:
            tags.append(self.words["short_check"])
        return (
            f'<div class="arch-connection {state}" data-end="{b}" data-end-side="{side}" style="--arch-x:{x2 / 3:.6f}%" data-link="{number}">'
            f'<svg class="arch-wire-wide" viewBox="0 0 300 44" preserveAspectRatio="none" aria-hidden="true">'
            f'<path class="arch-wire" d="M{x1} 0V20H{x2}V44"/></svg>'
            '<svg class="arch-wire-narrow" viewBox="0 0 300 44" preserveAspectRatio="none" aria-hidden="true">'
            '<path class="arch-wire" d="M150 0V44"/></svg><i class="arch-head" aria-hidden="true"></i>'
            f'<span class="arch-wire-label" title="{escape(title)}">{escape(" ".join(tags))}</span></div>'
        )

    def port(self, link: Link, outgoing: bool) -> str:
        n = self.numbers[id(link)]
        other = self.graph.nodes[link.target if outgoing else link.source]
        label = link.label if outgoing and link.label else other.label
        if not link.confirmed:
            label += " / " + self.words["check"]
        state = "arch-confirmed" if link.confirmed else "arch-check"
        direction = "arch-outgoing" if outgoing else "arch-incoming"
        return (f'<li class="arch-port {state} {direction}" data-link="{n}">'
                '<svg width="28" height="14" viewBox="0 0 28 14" aria-hidden="true">'
                '<path class="arch-wire" d="M1 7H26"/><path class="arch-tip" d="m21 2 5 5-5 5"/></svg>'
                f'<span>#{n} {escape(label)}</span></li>')

    def node(self, oid: str) -> str:
        node = self.graph.nodes[oid]
        tags = [self.words[node.kind], node.role]
        if node.mode != "unknown":
            tags.insert(0, self.words[node.mode])
        status = escape(self.words[node.status])
        marks = self.graph.ctx.marks_for(node.refs)
        if marks and node.status != "decided":
            status = f'<a href="{escape(marks[0][2])}">{status}</a>'
        out = [f'<article class="arch-node arch-{node.mode} arch-{node.status}">',
               f'<p class="arch-node-type">{escape(" / ".join(filter(None, tags)))}</p>',
               '<div class="arch-node-main">']
        for step in self.steps.get(oid, ()):
            out.append(f'<span class="arch-step">{step}</span>')
        out += [f'<strong>{escape(node.label)}</strong>', f'<span class="arch-status">{status}</span></div>']
        if node.mode == "unknown":
            out.append(f'<p class="arch-mode-note">{escape(self.words["unknown"])}</p>')
        if self.ports[oid]:
            out.append('<ul class="arch-ports">' + "".join(self.port(*port) for port in self.ports[oid]) + "</ul>")
        out.append("</article>")
        return "".join(out)

    def routes(self) -> str:
        out = []
        words = self.words
        for link in self.links:
            a, b = (escape(self.graph.nodes[oid].label) for oid in (link.source, link.target))
            n = self.numbers[id(link)]
            label = escape(link.label)
            text = (f" ({label})" if label else "") + (f' / {escape(words["unresolved"])}' if not link.confirmed else "")
            out.append(f'<li value="{n}">{a}{ARROW}{b}{text}</li>')
        return '<details class="arch-routes"><summary>%s</summary><ol>%s</ol></details>' % (
            escape(words["links"]), "".join(out)) if out else ""

    def mode_heading(self, mode: str, tag: str) -> str:
        meaning = escape(MODE_MEANING[self.graph.ctx.lang][mode])
        return f'<{tag}>{escape(self.words[mode])}<small class="arch-mode-meaning">{meaning}</small></{tag}>'

    def html(self) -> str:
        words = self.words
        out = ['<figure class="arch" id="backend-map" aria-labelledby="backend-title"><figcaption>',
               f'<h3 id="backend-title">{escape(words["title"])}</h3>']
        chains = [c for c in self.graph.flow.get("chains") or [self.graph.flow["chain"]] if c]
        if chains:
            steps = " / ".join(ARROW.join(escape(self.graph.ctx.get(oid)["label"]) for oid in chain) for chain in chains)
            key = "sequence" if len(chains) == 1 else "sequences"
            out.append('<p class="arch-summary">' + words[key].format(steps=steps) + '</p>')
        out.append(f'<p class="arch-key">{escape(words["key"])}</p></figcaption>')
        if self.path:
            out.append(f'<div class="arch-flow" style="--arch-cols:{len(self.path_modes)}"><div class="arch-columns">')
            out.extend(self.mode_heading(mode, "span") for mode in self.path_modes)
            out.append('</div><div class="arch-chain">')
            for i, oid in enumerate(self.path):
                if i and oid in self.path_starts:
                    out.append('<p class="arch-key">%s</p>' % escape(words["path_start"].format(role=self.path_starts[oid])))
                column = self.path_modes.index(self.graph.nodes[oid].mode) + 1
                out.append(f'<div class="arch-row" style="--arch-col:{column}">' + self.node(oid) + '</div>')
                link = self.spine.get((oid, self.path[i + 1])) if i + 1 < len(self.path) else None
                if link is not None:
                    out.append(self.wire(link, self.numbers[id(link)]))
            out.append('</div></div>')

        remaining = set(self.graph.nodes) - set(self.path)
        if remaining:
            modes = [mode for mode in MODES if any(self.graph.nodes[oid].mode == mode for oid in remaining)]
            out.append(f'<details class="arch-surroundings"><summary>{escape(words["other"])}</summary>'
                       f'<div class="arch-extras" style="--arch-cols:{len(modes)}">')
            for mode in modes:
                out.append(f'<div class="arch-band arch-col-{mode}">{self.mode_heading(mode, "h5")}')
                out.extend(self.node(oid) for oid, node in self.graph.nodes.items() if oid in remaining and node.mode == mode)
                out.append('</div>')
            out.append('</div></details>')
        if not self.graph.nodes:
            out.append(f'<p>{escape(words["empty"])}</p>')

        counts = words["counts"].format(shown=self.graph.shown, missing=len(self.graph.unresolved))
        out.append(f'<p class="arch-counts">{escape(counts)}</p>')
        if self.graph.unresolved:
            out.append(f'<h4 class="arch-unresolved-title">{escape(words["unresolved"])}</h4><ul class="arch-unresolved">')
            for a, b, label in self.graph.unresolved:
                out.append(f'<li>{escape(a or words["unresolved"])}{ARROW}{escape(b or words["unresolved"])} ({escape(label)})</li>')
            out.append('</ul>')
        out.extend((self.routes(), f'<p class="arch-foot"><a href="#fig-data">{escape(words["details"])}</a></p></figure>'))
        return "".join(out)


def render(ctx, flow) -> str:
    return Figure(Graph(ctx, flow)).html()


CSS = """
.arch{margin:12px 0 20px;padding:16px;border-block:var(--hair) solid var(--wire-front);
 font-size:14px;line-height:1.4}
.arch h3{margin:0 0 6px;font-size:18px}
.arch h4{margin:18px 0 6px;font-size:15px}
.arch h5,.arch-key,.arch-node-type,.arch-mode-note,.arch-status,.arch-port,.arch-wire-label{font-size:13px}
.arch h5{margin:0 0 8px}
.arch-key,.arch-node-type,.arch-mode-note{color:var(--muted)}
.arch-key{margin:4px 0 12px}
.arch-summary,.arch-counts{font-weight:600}
.arch-flow{position:relative;isolation:isolate}
.arch-columns,.arch-row,.arch-extras{display:grid;grid-template-columns:repeat(var(--arch-cols),minmax(0,1fr))}
.arch-columns>span{padding:6px 12px;border-block:1px solid var(--guide);font-weight:650}
 .arch-mode-meaning{display:block;color:var(--muted);font-size:12px;font-weight:400}
.arch-chain{position:relative;padding-block:10px}
.arch-col-unknown,.arch-mode-note,.arch-unresolved-title{color:var(--warn)}
.arch-row>.arch-node{grid-column:var(--arch-col);margin-inline:10px}
.arch-row+.arch-row{margin-top:10px}
.arch-node{min-width:0;padding:8px 10px;border:var(--hair) solid var(--wire-front);color:var(--fg)}
.arch-node.arch-proposed{border-style:dashed}
.arch-node.arch-open{border-color:var(--warn)}
.arch-node.arch-not_specified{border-style:dotted}
.arch-node-type,.arch-mode-note{margin:0}
.arch-node-main{display:flex;align-items:baseline;flex-wrap:wrap;gap:2px 8px}
.arch-node-main strong{font-size:15px}
.arch-status{margin-inline-start:auto;color:var(--muted)}
.arch-node:not(.arch-decided) .arch-status{color:var(--warn)}
.arch-status a{color:inherit}
.arch-step{display:inline-grid;place-items:center;min-width:20px;min-height:20px;padding-inline:3px;
 border:var(--hair) solid var(--wire-front);border-radius:100px;font-size:13px;font-weight:650}
.arch-band{padding:8px 10px;border-top:1px solid var(--guide);min-width:0}
.arch-band .arch-node+.arch-node{margin-top:8px}
.arch-connection{position:relative;height:44px;color:var(--line)}
.arch-check{color:var(--warn)}
.arch-connection svg{display:block;width:100%;height:44px;overflow:visible}
.arch-connection .arch-wire-narrow{display:none}
.arch-wire,.arch-tip{fill:none;stroke:currentColor;stroke-width:var(--hair);vector-effect:non-scaling-stroke}
.arch-check .arch-wire{stroke-dasharray:2 3}
.arch-head{position:absolute;top:34px;left:calc(var(--arch-x) - 4px);width:8px;height:8px;
 border:solid currentColor;border-width:0 var(--hair) var(--hair) 0;transform:rotate(45deg)}
.arch-wire-label{position:absolute;top:22px;left:calc(var(--arch-x) + 13px);right:0;font-weight:650}
.arch-connection[data-end-side="right"] .arch-wire-label{left:0;right:calc(100% - var(--arch-x) + 13px);text-align:right}
.arch-ports{list-style:none;margin:6px 0 0;padding:4px 0 0;border-top:1px solid var(--guide);
 display:grid;gap:3px}
.arch-port{display:flex;align-items:baseline;gap:6px}
.arch-port svg{overflow:visible;flex:none;align-self:center;margin-inline-start:-11px}
.arch-outgoing svg{transform:scaleX(-1)}
.arch-counts{margin:12px 0 0}
.arch-unresolved{margin:0;padding-inline-start:22px}
.arch-surroundings summary,.arch-routes summary,.arch-foot a{min-height:26px;padding:4px 0}
.arch-routes summary{cursor:pointer;width:max-content;max-width:100%}
.arch-routes ol{margin:0;padding-inline-start:28px}
.arch-foot{margin:0}
.arch-foot a{display:inline-block}
@media (max-width:650px){
 .arch{padding:12px}
 .arch-columns>span{padding-inline:5px}
 .arch-row,.arch-extras{grid-template-columns:minmax(0,1fr)}
 .arch-row>.arch-node,.arch-extras>.arch-band{grid-column:1}
 .arch-row>.arch-node{margin-inline:8px}
 .arch-connection{--arch-x:50%!important}
 .arch-connection .arch-wire-wide{display:none}
 .arch-connection .arch-wire-narrow{display:block}
 .arch-connection[data-end-side="right"] .arch-wire-label{left:calc(var(--arch-x) + 13px);right:0;text-align:start}
}
"""
