"""Select one detail question and record raw interview replies."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

import question_round as Q

ReplyKind = Literal["free", "bulk_accept"]
HEADER: Final = re.compile(
    rb"<!-- interview version=([0-9]+) sequence=([0-9]+) question=(OPEN-[0-9]+)"
    rb" kind=(free|bulk_accept) bytes=([0-9]+) -->\n"
)


class InterviewError(ValueError):
    """The interview or its saved replies cannot be used."""


@dataclass(frozen=True)
class Reply:
    sequence: int
    question: str
    version: int
    kind: ReplyKind
    line: int
    text: str


def active_round(contract: Mapping) -> Mapping | None:
    rounds = contract.get("rounds") or []
    latest = max(rounds, key=lambda r: r["number"], default=None)
    if latest and latest.get("mode") == "interview" and "version" not in latest:
        return latest
    return None


def plan(contract: Mapping) -> dict:
    """Return the next ready question, with the total still pending."""
    idx = Q.index(contract)
    pending = [q for q in Q.candidates(contract) if "interview_batch" in idx[q["id"]] and not q["core"]]
    ready = [q for q in pending if all(Q.is_settled(idx, dep) for dep in q["depends_on"])]
    active = active_round(contract)
    result = {
        "mode": "interview",
        "round": active["number"] if active else Q.current_round(contract),
        "asked_version": contract["version"]["number"],
        "remaining": len(pending),
        "ask": [],
    }
    if ready:
        def order(q: dict) -> tuple:
            imp = q["importance"]
            return (idx[q["id"]]["interview_batch"], -Q.score(imp),
                    *(-Q.LEVEL[imp[k]] for k in Q.IMPORTANCE_KEYS), q["order"])

        q = min(ready, key=order)
        if len(q["options"]) < 2 or len(q["options"]) != len(q["effects"]) or not q["recommendation"]:
            raise InterviewError(f"{q['id']} needs a recommendation and an effect for each option")
        result["ask"] = [{
            "id": q["id"],
            "display_number": Q.display_numbers(contract)["question"][q["id"]],
            "question": q["question"],
            "recommended": {"answer": q["options"][0], "reason": q["recommendation"],
                            "effect": q["effects"][0]},
            "alternatives": [{"answer": answer, "effect": effect}
                             for answer, effect in zip(q["options"][1:], q["effects"][1:])],
            "pictured": Q.pictured(contract, [q["id"]] + q["members"], q["anchor"]),
        }]
    return result


def as_text(result: Mapping) -> str:
    lines = [f"Interview {result['round']}, contract version {result['asked_version']}",
             f"Remaining questions: {result['remaining']}"]
    for q in result["ask"]:
        rec = q["recommended"]
        lines += [f"Question {q['display_number']} ({q['id']})", q["question"],
                  f"Recommended: {rec['answer']}", f"Reason: {rec['reason']}", f"Effect: {rec['effect']}"]
        lines += [f"Alternative: {alt['answer']}\nEffect: {alt['effect']}" for alt in q["alternatives"]]
    if not result["ask"] and result["remaining"]:
        lines.append("The remaining questions have unsettled dependencies.")
    return "\n".join(lines)


def read_replies(data: bytes) -> list[Reply]:
    """Read framed Markdown entries. The byte count protects multiline replies."""
    replies = []
    offset, line = 0, 1
    while offset < len(data):
        header = HEADER.match(data, offset)
        if header is None:
            raise InterviewError(f"invalid interview header at line {line}")
        version, sequence, question, kind, size = header.groups()
        end = header.end() + int(size)
        if int(sequence) != len(replies) + 1 or data[end:end + 2] != b"\n\n":
            raise InterviewError(f"invalid interview entry at line {line}")
        raw = data[header.end():end].decode("utf-8")
        if not raw.strip():
            raise InterviewError(f"empty interview reply at line {line + 1}")
        text = raw.replace("\r\n", "\n").replace("\r", "\n")
        replies.append(Reply(int(sequence), question.decode("ascii"), int(version),
                             "bulk_accept" if kind == b"bulk_accept" else "free", line + 1, text))
        line += text.count("\n") + 3 - raw.endswith("\r")
        offset = end + 2
    return replies


@dataclass(frozen=True)
class ReplyPosition:
    question: str
    version: int
    prior_questions: tuple[str, ...]
    kind: ReplyKind


def append_reply(path: Path, position: ReplyPosition, raw: bytes) -> None:
    """Append only at the next sequence. A stale contract cannot replace a reply."""
    if not raw.decode("utf-8").strip():
        raise InterviewError("an interview reply must contain the user's words")
    sequence = len(position.prior_questions) + 1
    header = (f"<!-- interview version={position.version} sequence={sequence} "
              f"question={position.question} kind={position.kind} bytes={len(raw)} -->\n").encode("ascii")
    import fcntl
    with path.open("a+b") as journal:
        fcntl.flock(journal, fcntl.LOCK_EX)
        journal.seek(0)
        replies = read_replies(journal.read())
        if tuple(reply.question for reply in replies) != position.prior_questions:
            raise InterviewError(f"{path.name}: sequence {sequence} conflicts with the saved replies")
        if any(reply.version != position.version for reply in replies):
            raise InterviewError(f"{path.name}: saved replies belong to another contract version")
        if position.question in position.prior_questions:
            raise InterviewError(f"{path.name}: {position.question} already has a saved reply")
        journal.write(header + raw + b"\n\n")


def check_round(checker, rnd: Mapping) -> set[str]:
    """Check the source and return decisions that use a verified bulk recommendation."""
    item = f"rounds[{rnd['number']}]"
    asked = {a["question"]: a for a in rnd["asked"]}
    answers = {a["question"]: a for a in rnd.get("answers", [])}
    if len(asked) != len(rnd["asked"]) or len(answers) != len(rnd.get("answers", [])) or asked.keys() != answers.keys():
        checker.add("INTERVIEW_ROUND_INVALID", item, "record one reply per asked question", "answers")
    source = checker.index.get(rnd.get("source"), {})
    if not asked and not source:
        return set()
    expected_name = f"interview-{rnd['number']}.md"
    if source.get("kind") not in {"answers", "test_answers"} or Path(source["path"]).name != expected_name:
        checker.add("INTERVIEW_ROUND_INVALID", item, f"register {expected_name} as the answer source", "source")
        return set()
    try:
        replies = read_replies(Path(checker.base_dir, source["path"]).read_bytes())
    except (OSError, ValueError) as exc:
        checker.add("INTERVIEW_ROUND_INVALID", item, str(exc), "source")
        return set()
    if ([a["question"] for a in rnd["asked"]] != [r.question for r in replies]
            or any(r.version != rnd["asked_version"] for r in replies)):
        checker.add("INTERVIEW_ROUND_INVALID", item, "the saved replies differ from the asked order or version", "asked")
        return set()

    bulk_decisions = set()
    for reply in replies:
        question = checker.index.get(reply.question, {})
        answer = answers.get(reply.question, {})
        if "interview_batch" not in question or answer.get("kind") != reply.kind:
            checker.add("INTERVIEW_ROUND_INVALID", reply.question, "the question or reply kind differs from "
                        "the saved interview", "kind")
            continue
        excerpts = [checker.index.get(eid, {}) for eid in answer["excerpts"]]
        matching_excerpts = {ex["id"] for ex in excerpts
                             if ex.get("source") == rnd["source"] and ex.get("quote") == reply.text
                             and ex.get("location") == {"line": reply.line, "column": 1}}
        if not matching_excerpts:
            checker.add("INTERVIEW_ROUND_INVALID", reply.question, "cite the whole reply at its recorded line",
                        "excerpts")
            continue
        decision = checker.index.get(question.get("resolved_by"), {})
        if (question["status"] != "resolved" or decision.get("status") != "decided"
                or not matching_excerpts.intersection(decision.get("evidence", []))):
            checker.add("UNANSWERED_DECIDED", reply.question, "an interview reply must be applied as a decision "
                        "citing that reply", "evidence")
            continue
        if reply.kind == "bulk_accept":
            if question.get("options") and decision["choice"] == question["options"][0]:
                bulk_decisions.add(decision["id"])
            else:
                checker.add("OPTION_NOT_CHOSEN", reply.question, "bulk acceptance applies the recommended option",
                            "choice")
        for pid in asked[reply.question]["pictured"]:
            obj = checker._picture_obj(pid)
            if obj is None or decision["id"] not in Q.item_refs(obj):
                checker.add("ANSWER_NOT_PICTURED", pid, f"it pointed at {reply.question} when asked and must "
                            f"now cite {decision['id']}", decision["id"])
    return bulk_decisions
