from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    mode: str
    kind: str
    label: str
    status: str
    refs: tuple[str, ...]
    role: str = ""


@dataclass(frozen=True)
class Link:
    source: str
    target: str
    label: str
    refs: tuple[str, ...]
    confirmed: bool
    transition: bool


def unique_best(candidates):
    best = max(candidates.values(), default=(0, 0, 0))
    winners = [key for key, value in candidates.items() if best == value and any(value)]
    return winners[0] if len(winners) == 1 else None


def score(left, right) -> tuple[int, int, int]:
    shared = set(left).intersection(right)
    return tuple(sum(ref.startswith(prefix) for ref in shared) for prefix in ("TR-", "EX-", "DEC-"))


def refs_of(obj) -> tuple[str, ...]:
    return tuple(obj.get("refs") or obj.get("basis") or ())


class Graph:
    def __init__(self, ctx, flow):
        self.ctx = ctx
        self.flow = flow
        self.struct = ctx.pic["structure"]
        self.assignments = {entry["id"]: entry for i, entry in enumerate(ctx.pic.get("architecture") or [])
                            if "picture.architecture[%d]" % i not in ctx.issues}
        self.nodes: dict[str, Node] = {}
        self.alias: dict[str, str] = {}
        self.screens: dict[str, list[str]] = defaultdict(list)
        self.links: list[Link] = []
        self.corroborated: set[Link] = set()
        self.unresolved: list[tuple[str, str, str]] = []
        self.shown = 0
        self._collect()
        self._collect_links()

    def source(self, ref: str) -> bool:
        obj = self.ctx.get(ref)
        if not obj or ref in self.ctx.issues:
            return False
        if ref.startswith("EX-"):
            return obj["source"] not in self.ctx.issues
        if ref.startswith(("DEC-", "TR-", "REQ-", "CON-")):
            return (obj.get("status") != "proposed"
                    and any(self.source(ex) for ex in obj.get("evidence", []) if ex.startswith("EX-")))
        return False

    def status(self, refs: tuple[str, ...]) -> str:
        if any(self.ctx.is_proposal(ref) for ref in refs):
            return "proposed"
        if any(ref.startswith(("OPEN-", "HYP-", "MIS-")) for ref in refs) or self.ctx.marks_for(refs):
            return "open"
        return "decided" if any(map(self.source, refs)) else "not_specified"

    def evidence(self, oid: str) -> tuple[str, ...]:
        return refs_of(self.ctx.get(oid)) + tuple(self.assignments.get(oid, {}).get("refs", ()))

    def excerpts(self, refs: tuple[str, ...]) -> set[str]:
        excerpts = {ref for ref in refs if ref.startswith("EX-") and self.source(ref)}
        for ref in refs:
            if ref.startswith("DEC-") and self.source(ref):
                excerpts.update(ex for ex in self.ctx.get(ref).get("evidence", ()) if self.source(ex))
        return excerpts

    def mode(self, oid: str) -> str:
        return self.assignments.get(oid, {}).get("mode", "unknown")

    def _add(self, oid, kind, label, status="", role=""):
        refs = self.evidence(oid)
        self.nodes[oid] = Node(self.mode(oid), kind, label, status or self.status(refs), refs, role)

    def _collect(self):
        settled = {ref for item in self.struct.get("ui") or [] if item["status"] == "decided"
                   for ref in item["refs"] if ref.startswith("SCR-")}
        for screen in self.ctx.comp.get("screens") or []:
            oid = screen["id"]
            if screen.get("blocks") or "step" in screen or oid in self.assignments:
                step = self.ctx.get(screen.get("step"))
                lane = self.ctx.get(step.get("lane"))
                role = lane.get("label", "") if not lane.get("system") else ""
                self._add(oid, "screen", screen["name"], "decided" if oid in settled else "", role)
                if step and not lane.get("system"):
                    self.screens[step["id"]].append(oid)
        for part in self.struct.get("backend") or []:
            oid = part["id"]
            material = self.mode(oid) == "offline" and any(ref.startswith("DATA-") for ref in part["refs"])
            kind = "material" if material else "store" if part.get("kind") == "store" else "process"
            self._add(oid, "work" if self.mode(oid) == "offline" and kind == "process" else kind,
                      part["label"], part["status"])
            for ref in part["refs"]:
                if ref.startswith("DATA-") and self.mode(ref) == self.mode(oid):
                    self.alias.setdefault(ref, oid)
        for channel in self.ctx.pic.get("channels") or []:
            self._add(channel["id"], "channel", channel["label"])
        for data in self.ctx.comp.get("data") or []:
            oid = data["id"]
            if oid in self.assignments and oid not in self.alias:
                self._add(oid, "material", data["name"])
        self._project_steps()

    def _project_steps(self):
        chain = self.flow["chain"]
        # the step before a step on its own normal path; the paths of two roles are not joined
        previous = {b: a for path in self.flow.get("chains") or [chain] for a, b in zip(path, path[1:])}
        parts = {oid for oid, node in self.nodes.items() if oid.startswith("PART-") and node.kind == "process"}
        matches = defaultdict(list)
        for oid in sorted(parts):
            part_refs = self.evidence(oid)
            for step in self.flow["steps"]:
                sid = step["id"]
                shared = set(part_refs).intersection(refs_of(step))
                if (self.ctx.get(step["lane"]).get("system") and step["kind"] == "action"
                        and self.mode(sid) == self.mode(oid) != "unknown"
                        and self.nodes[oid].status == self.status(self.evidence(sid)) == "decided"
                        and any(ref.startswith("DEC-") and self.source(ref) for ref in shared)
                        and self.excerpts(part_refs).intersection(ref for ref in refs_of(step) if ref.startswith("EX-"))):
                    matches[oid].append(sid)
        by_step = defaultdict(list)
        for oid, steps in matches.items():
            if len(steps) == 1:
                by_step[steps[0]].append(oid)

        for sid in chain + [step["id"] for step in self.flow["steps"] if step["id"] not in chain]:
            step = self.ctx.get(sid)
            lane = self.ctx.get(step["lane"])
            prior = self.ctx.get(previous.get(sid))
            candidates = [oid for oid in self.screens[sid] if self.mode(sid) in ("unknown", self.mode(oid))]
            screen = self._pick_screen(candidates, refs_of(step))
            parent = self.alias.get(prior.get("id"), "")
            if (not screen and not candidates and parent.startswith("SCR-") and prior["kind"] == "start"
                    and step["kind"] == "action" and prior["lane"] == step["lane"]
                    and self.mode(sid) in ("unknown", self.mode(parent))
                    and any(self.source(ref) for ref in set(refs_of(step)).intersection(self.evidence(parent)))):
                screen = parent
            if screen:
                self.alias[sid] = screen
            elif len(by_step[sid]) == 1:
                self.alias[sid] = by_step[sid][0]
            elif (step["kind"] == "end" and prior.get("kind") == "outside" and sid in previous
                  and step["lane"] == prior["lane"] and self.mode(sid) == self.mode(prior["id"]) == "offline"
                  and self.status(self.evidence(sid)) == self.status(self.evidence(prior["id"])) == "decided"
                  and set(refs_of(step)).issubset(refs_of(prior))):
                self.alias[sid] = prior["id"]
            elif sid in chain or sid in self.assignments or step["kind"] == "outside" or lane.get("system"):
                self._add(sid, "process" if lane.get("system") else "work", step["label"], role=lane.get("label", ""))

    def _pick_screen(self, candidates, refs):
        if len(candidates) == 1:
            return candidates[0]
        return unique_best({oid: score(refs, self.evidence(oid)) for oid in candidates})

    def endpoint(self, oid: str, refs: tuple[str, ...]):
        if not oid.startswith("LANE-"):
            return self.alias.get(oid, oid)
        scores = {}
        for step in self.flow["steps"]:
            if step["lane"] != oid:
                continue
            sid = step["id"]
            projected = self.alias.get(sid, sid)
            options = self.screens[sid] or ([projected] if self.mode(sid) == "offline" or
                                            projected.startswith("SCR-") else [])
            for option in options:
                evidence = self.evidence(sid) + self.evidence(option)
                scores[option] = max(scores.get(option, (0, 0, 0)), score(refs, evidence))
        return unique_best(scores)

    def _link(self, a, b, label, refs, owner=""):
        if a in self.nodes and b in self.nodes and a != b:
            link = Link(a, b, label, refs, self.status(refs) == "decided" and owner not in self.ctx.issues,
                        owner.startswith("FLOW-"))
            self.links.append(link)
            return link
        return None

    def _collect_links(self):
        for move in self.ctx.pic["data_flows"]:
            refs = refs_of(move)
            a, b = (self.endpoint(move[key], refs) for key in ("from", "to"))
            if self._link(a, b, move["label"], refs, move["id"]):
                self.shown += 1
            else:
                self.unresolved.append((self._label(a or move["from"]), self._label(b or move["to"]), move["label"]))

        for sid, screens in self.screens.items():
            if self.mode(sid) == "offline" and sid in self.nodes:
                for oid in screens:
                    shared = tuple(ref for ref in refs_of(self.ctx.get(sid)) if ref in self.evidence(oid))
                    if any(map(self.source, shared)):
                        self._link(oid, sid, "", shared)

        for edge in self.flow["edges"]:
            a, b = (self.alias.get(edge[key], edge[key]) for key in ("from", "to"))
            explicit = refs_of(edge)
            if edge["id"] not in self.flow["main"] and not explicit:
                continue
            from_refs, to_refs = (self.evidence(edge[key]) for key in ("from", "to"))
            inherited = from_refs + to_refs if all(any(map(self.source, refs)) for refs in (from_refs, to_refs)) else ()
            existing = [link for link in self.links if link.source == a and link.target == b and link.confirmed]
            if explicit or not existing:
                self._link(a, b, edge.get("label", ""), explicit or inherited, edge["id"])

        self._record_storage()
        self._record_relations()

    def _label(self, oid):
        if oid in self.nodes:
            return self.nodes[oid].label
        return self.ctx.get(oid).get("label", "")

    def _record_storage(self):
        pairs = [(a, b) for path in self.flow.get("chains") or [self.flow["chain"]] for a, b in zip(path, path[1:])]
        for prior, sid in pairs:
            if sid not in self.nodes or self.nodes[sid].kind != "process":
                continue
            origin = self.alias.get(prior, prior)
            candidates = {}
            for move in self.ctx.pic["data_flows"]:
                target = move["to"]
                if (target not in self.nodes or self.nodes[target].kind != "store" or not move.get("data")
                        or move["data"] not in self.evidence(target) or move["id"] in self.ctx.issues):
                    continue
                shared = tuple(ref for ref in refs_of(move) if ref in self.evidence(sid) and ref in self.evidence(prior))
                matching_lane = move["from"] == self.ctx.get(prior).get("lane")
                if (self.status(refs_of(move)) == "decided" and any(ref.startswith("TR-") for ref in shared)
                        and (self.endpoint(move["from"], refs_of(move)) == origin or matching_lane)):
                    candidates[target] = refs_of(move)
            if len(candidates) == 1:
                target, refs = next(iter(candidates.items()))
                self._link(sid, target, "", refs)

    def _record_relations(self):
        prefixes = {"ui": "SCR-", "backend": "PART-"}
        for index, rel in enumerate(self.struct.get("relations") or []):
            ends = (prefixes.get(rel["from"]), prefixes.get(rel["to"]))
            owner = "picture.structure.relations[%d]" % index
            if not all(ends) or owner in self.ctx.issues:
                continue
            refs = refs_of(rel)
            if self.status(refs) == "decided":
                grounds = {ref for ref in refs if ref.startswith(("TR-", "EX-", "DEC-"))}
                exact = [link for link in self.links if link.confirmed and grounds and grounds.issubset(link.refs)
                         and link.source.startswith(ends[0]) and link.target.startswith(ends[1])]
                if len(exact) == 1:
                    self.corroborated.add(exact[0])

            screens = [ref for ref in refs if ref.startswith("SCR-") and ref in self.nodes]
            parts = {oid: score(refs, node.refs) for oid, node in self.nodes.items() if oid.startswith("PART-")
                     and any(self.source(ref) for ref in set(refs).intersection(node.refs))}
            part = unique_best(parts)
            if len(screens) == 1 and part:
                pair = (screens[0], part) if rel["from"] == "ui" else (part, screens[0])
                self._link(*pair, rel["label"], refs, owner)
