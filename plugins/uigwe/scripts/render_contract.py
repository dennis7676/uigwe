"""Render a Uigwe contract as one self-contained HTML page for people.

The reader is a planner who has never seen the service. The page answers
"does my service work like this?" with pictures first:

The opening summary leads into the whole-service flowchart. Each step
links to its Walk task detail. The overview, question ledger, architecture,
data and intent figures, readiness summary and evidence follow the details.
A contract without picture material still shows its Walk tasks and evidence.

Standard library only, Python 3.9 compatible. No network access, no LLM call,
hash-authorized offline JavaScript for answers. The output is deterministic: the same contract and sources give
the same bytes. Layout is computed here from estimated text widths.

Usage:
  python3 scripts/render_contract.py CONTRACT.json [-o OUT.html] [--lang en|ko] [--base-dir DIR]
"""
import argparse
import html
import itertools
import json
import os
import re
import sys
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import canonicalize  # noqa: E402,F401
import round_interaction
import question_round as Q  # noqa: E402
import render_scope  # noqa: E402
import render_build  # noqa: E402
import render_architecture
import render_information_models
import render_briefing
import render_briefing_style
import render_question_opening
import render_executive
import check_contract  # noqa: E402
import flow_sections

# ---------------------------------------------------------------------------
# Labels
# ---------------------------------------------------------------------------

LABELS = {
    "en": {
        "lang": "en",
        "contents": "On this page",
        "toc_flow": "Picture 1. Service flow",
        "toc_questions": "To decide and to check",
        "toc_structure": "Picture 2. Components",
        "toc_data": "Picture 3. Information",
        "toc_intent": "Picture 4. Intent and experience",
        "toc_round": "To answer now",
        "toc_scope": "Where building may start",
        "toc_build": "Build result",
        "round_title": "To answer now (round {r})",
        "round_sum": "This round asks {n} of {t} open questions and proposals.",
        "round_sum_block": "Questions that block the build: {b}, of which {bi} in this round.",
        "round_sum_block_none": "No question that blocks the build is open.",
        "round_sum_rest": "The other {l} stay in the list below, and {w} wait until the question they rest on is settled.",
        "round_none": "Nothing to ask in this round.",
        "blocking": "blocks the build",
        "kind_proposal": "Confirm a proposal",
        "recommended": "recommended",
        "if_chosen": "What the user goes through",
        "none_fit_row": "None fits",
        "none_fit_text": "Write “none fit” and add a comment. This is not a decision: the item becomes one that needs planning.",
        "comment_row": "Comment",
        "comment_text": "Anything else, with or without a choice. A comment is not one of the options.",
        "to_decide": "What has to be decided",
        "blank_answer": "There are no options yet. Write what the service should do; the agent records it word for word.",
        "prop_effect": "It is built as proposed.",
        "prop_none_fit": "The proposal stays a proposal, and the comment is asked about again.",
        "why_now": "Why now: effect if wrong {f}, decisions resting on it {r}, change after building {c}.",
        "lvl": {"high": "high", "medium": "medium", "low": "low"},
        "in_ledger": "In the full list",
        "form_title": "Answer form",
        "form_note": "Copy the text below, fill it in and give it to the agent. It saves the answers word for word as a new source file.",
        "waiting_head": "Waiting for an earlier question",
        "waiting_on": "asked after: {p}",
        "prev_head": "Decided from the answers of round {r}",
        "new_tag": "newly decided",
        "answer_words": "Answer",
        "open_head": "Answered with “none fit” or not at all, still open",
        "no_answer_tag": "no answer",
        "none_fit_tag": "none fits",
        "no_answer_text": "Stays open. No answer is not approval.",
        "none_fit_now": "Now needs planning.",
        "rounds": "Question rounds",
        "round_line": "Round {r}: asked from version {a}, applied in version {v}.",
        "round_line_open": "Round {r}: asked from version {a}, not answered yet.",
        "asked": "Asked",
        "answer_kind": {"option": "an option", "none_fit": "none fits", "free": "free answer", "no_answer": "no answer"},
        "changed": "Changed",
        "overview": "Contents",
        "ov_count": "To decide: {q}",
        "ov_count_check": "To decide: {q}, to check: {c}",
        "ov_none": "Nothing to decide",
        "agg_flow": "{s} steps{outside}, {b} branch points, {q} to decide",
        "agg_structure": "{n} items: {d} decided, {p} proposals, {o} not decided",
        "agg_data": "{m} movements, {s} stores, retention not decided for {u}",
        "agg_intent": "Matches: {a}, differs from the intent: {c}, not decided: {b}",
        "q_sum": "{n} questions ({b} need planning, {o} need a choice), to check: assumptions {h}, proposals {p}.",
        "q_sum_none": "No open question, to check: assumptions {h}, proposals {p}.",
        "q_sum_first": "Without an answer these block the scope of the build: {list}.",
        "q_list": "All at once",
        "q_cards": "Each card in detail ({n})",
        "more": "More",
        "where_pics": "shown in {p}",
        "pic_short": {"fig-flow": "picture 1", "fig-structure": "picture 2", "fig-data": "picture 3",
                      "fig-intent": "picture 4"},
        "toc_tasks": "Each task in detail",
        "toc_screens": "Screens",
        "toc_evidence": "Evidence",
        "counts": "To decide: {n} ({o} need a choice, {b} need planning). Assumptions to check: {h}. "
                  "Proposals to confirm: {p}.",
        "counts_none": "Nothing left to decide. Assumptions to check: {h}. Proposals to confirm: {p}.",
        "checker_fail": "The contract check found {n} problem(s). See the check result under Evidence.",
        "checker_insufficient": "The contract has no active must requirement. See the check result under Evidence.",
        "fig1": "Picture 1. The whole service flow",
        "fig1_note": "Left to right in the order things happen. Each band is one role.",
        "fig1_note_narrow": "Top to bottom in the order things happen. The role is written to the left of each step.",
        "normal_path": "The normal path",
        "fig2": "Picture 2. What it is made of",
        "fig2_note": "The four components and how they depend on each other.",
        "structure_views": ("Backend map", "Four components", "Relations"),
        "structure_switch": "Structure view",
        "no_relations": "No component relations are recorded.",
        "fig3": "Picture 3. Where information goes",
        "fig3_note": "Each arrow carries the information written on it. Under each store: how long it is kept.",
        "data_sequence": "Information sequence",
        "data_summary": "The service moves information {m} times and has {s} stores.",
        "data_retention": "Retention is undecided for {u} stores.",
        "fig4": "Picture 4. Do users go through what was intended?",
        "fig4_note": "What you wanted, the rule the service follows, and what the user goes through.",
        "intent_details": "Comparison details",
        "no_picture": "This contract has no picture material.",
        "key_title": "How to read the pictures",
        "key_mini": {"plan": "Plan", "choice": "Choose", "check": "Check"},
        "key": [
            ("pill", "Start and end"),
            ("rect", "A step or an item"),
            ("diamond", "A condition, written on each line out"),
            ("cyl", "Stored information"),
            ("main", "The normal path"),
            ("num", "Order on the normal path"),
            ("thin", "Another confirmed line"),
            ("dash", "Not confirmed: a question, assumption or proposal"),
            ("out", "Outside the service"),
            ("plan", "Needs planning: a blank to fill (filled orange)"),
            ("choice", "Needs a choice: pick an option (orange outline)"),
            ("check", "Needs checking: an assumption or proposal (dashed orange)"),
            ("warn", "Orange: to decide or check"),
        ],
        "outside": "Outside the service",
        "questions": "To decide and to check",
        "q_head": "Questions",
        "hyp_head": "Assumptions to check",
        "prop_head": "Proposals to confirm",
        "hyp_n": "Assumption {n}",
        "prop_n": "Proposal {n}",
        "hyp_what": "Assumed",
        "hyp_why": "Why it is not checked",
        "prop_what": "Proposed",
        "prop_why": "Why it is a proposal",
        "prop_words": "Words it rests on",
        "prop_none": "No source says this.",
        "prop_ask": "Keep it or change it before building.",
        "why_open": "Why it is open",
        "questions_none": "There is no open question.",
        "need_choice": "Needs a choice",
        "need_planning": "Needs planning",
        "need_check": "Needs checking",
        "check_word": "needs checking",
        "badge_choice": "Choice",
        "badge_planning": "Planning",
        "badge_check": "Check",
        "mark_plan": "plan",
        "mark_choice": "choice",
        "mark_check": "",
        "mark_check_prefix": "Proposal ",
        "first": "Decide first",
        "where": "Where",
        "where_step": "at the step \u201c{s}\u201d",
        "where_line": "on the line from \u201c{a}\u201d to \u201c{b}\u201d",
        "where_none": "not placed in the flow",
        "options": "Options and what the user goes through",
        "option_n": "Option {n}",
        "no_effect": "What the user goes through with this option is not written.",
        "situation": "What is missing",
        "related": "Found in the experience",
        "back_flow": "Back to the flow",
        "back_intent": "Back to picture 4",
        "back_top": "Back to the top",
        "zone": {"ui": "UI", "design": "Design", "structure": "Structure", "backend": "Backend"},
        "zone_sub": {"ui": "what users see", "design": "how it looks", "structure": "order and rules",
                     "backend": "storage and processing"},
        "not_specified": "Not specified",
        "handoff_zone": "Handed to the design studio",
        "relations": "How the components depend on each other",
        "kept": "Kept: {r}",
        "kept_undecided": "How long it is kept is not decided",
        "channel": "Outside channel",
        "col_intent": "What you wanted",
        "col_rule": "The service rule",
        "col_exp": "What the user goes through",
        "al_aligned": "Matches",
        "al_conflict": "Differs from the intent",
        "al_blank": "Not decided",
        "bar_item": "{w}: {n}",
        "al_unverified": "Needs checking",
        "see_q": "Question {n}",
        "tasks": "Each task in detail",
        "tasks_note": "Each task as a short flowchart, then every step.",
        "task_goal": "Goal",
        "task_done": "Finished when",
        "task_flow": "Flowchart of {t}",
        "steps": "Every step",
        "step_who": "Who",
        "step_screen": "Screen",
        "step_wait": "While waiting",
        "step_fail": "If it goes wrong",
        "step_sees": "What the user goes through",
        "step_next": "Then",
        "rests_on_assumption": "not checked yet",
        "fail": "Failure",
        "not_allowed": "This user may not do this",
        "unreached": "Not reached from the start",
        "unreached_any": "Not reached from any start",
        "goto": "back to \u201c{s}\u201d",
        "goto_down": "on to \u201c{s}\u201d",
        "user": "User",
        "system": "Service",
        "screens": "Screen concepts",
        "screens_note": "What each screen holds, as blocks. The visual design is done in the design studio.",
        "screen_step": "Step in the flow",
        "screen_open": "Not decided in this screen",
        "screen_none": "Not specified",
        "screen_handoff": "To the design studio",
        "design_source": "Display rules",
        "design_none": "No display rules (colours, type sizes) are given. Defaults are used until the design studio "
                       "sets them.",
        "block": {"input": "Input", "selection": "Choice", "list": "List", "action": "Action", "notice": "Notice",
                  "status": "Status"},
        "evidence": "Evidence",
        "evidence_note": "Where every picture comes from: the user's own words and the contract records, with their ids.",
        "requirements": "Requirements",
        "constraints": "Constraints",
        "decisions": "Decisions",
        "hypotheses": "Assumptions",
        "user_types": "User types",
        "user_conditions": "User conditions",
        "excerpts": "The user's own words",
        "excerpts_note": "Every quote is copied from its source. The location is line and column.",
        "checker": "Check result",
        "checker_pass": "Pass: the records agree with each other and every quote matches its source.",
        "checker_failed": "Fail: {n} problem(s).",
        "checker_insuff": "Insufficient input: no active must requirement.",
        "held": "Known gaps on hold",
        "warnings": "Warnings",
        "ids": "Ids used in this contract",
        "hash": "Contract hash",
        "version": "Contract version {n}",
        "evidence_of": "Source",
        "used_by": "Used by",
        "basis": "Basis",
        "picture_of": "Picture",
        "picture_item": "Item",
        "prefix": {"UT": "user type", "UC": "user condition", "TASK": "task", "ST": "state", "TR": "step",
                   "XP": "experience prediction", "OPEN": "open question", "MIS": "mismatch", "HYP": "assumption",
                   "REQ": "requirement", "CON": "constraint", "DEC": "decision", "SCR": "screen", "DATA": "data",
                   "PERM": "permission", "TIME": "timing", "REC": "recovery", "OP": "operation",
                   "HAND": "design hand-off", "EX": "source excerpt", "SRC": "source file", "LANE": "role lane",
                   "STEP": "flow step", "FLOW": "flow line", "PART": "component item", "CH": "channel",
                   "MOVE": "data movement", "LINE": "intent line", "OBS": "observation", "ANS": "answer"},
        "priority": {"must": "must", "should": "should", "could": "could"},
        "status_word": {"active": "active", "withdrawn": "withdrawn", "decided": "decided",
                        "discretion": "left to the implementer", "proposed": "proposal, needs checking",
                        "unverified": "not checked",
                        "confirmed": "confirmed", "rejected": "rejected"},
        "critical": "critical",
        "minor": "minor",
        "how_to_check": "How to check",
        "rec": {"retry": "try again", "edit": "correct and resend", "restart": "start over",
                "contact": "contact a person", "return_link": "come back through a link", "none": "no way back",
                "undecided": "not decided"},
        "progress_shown": "progress is shown",
        "progress_not_shown": "no progress shown",
        "can_leave": "may leave",
        "cannot_leave": "must stay",
    },
    "ko": {
        "lang": "ko",
        "contents": "이 페이지",
        "toc_flow": "그림 1. 서비스 흐름",
        "toc_questions": "정할 일과 확인할 것",
        "toc_structure": "그림 2. 구성품",
        "toc_data": "그림 3. 정보 이동",
        "toc_intent": "그림 4. 의도와 경험",
        "toc_round": "이번에 답할 것",
        "toc_scope": "착수 범위",
        "toc_build": "구현 결과",
        "round_title": "이번에 답할 것 ({r}회차)",
        "round_sum": "이번 회차에는 질문과 제안 {t}건 가운데 {n}건을 묻습니다.",
        "round_sum_block": "착수 범위를 막는 질문 {b}건 가운데 {bi}건이 이번 회차에 있습니다.",
        "round_sum_block_none": "착수 범위를 막는 질문은 남아 있지 않습니다.",
        "round_sum_rest": "나머지 {l}건은 아래 전체 질문과 결정에 남고, {w}건은 먼저 정할 질문이 정해진 뒤에 묻습니다.",
        "round_none": "이번 회차에 물을 것이 없습니다.",
        "blocking": "착수를 막는 질문",
        "kind_proposal": "제안 확인",
        "recommended": "추천",
        "if_chosen": "사용자가 겪는 일",
        "none_fit_row": "맞는 안 없음",
        "none_fit_text": "“맞는 안 없음”이라고 적고 의견을 씁니다. 이 답은 결정이 아니며, 항목은 기획이 필요한 질문으로 바뀝니다.",
        "comment_row": "의견",
        "comment_text": "고른 안과 함께, 또는 고르지 않고 무엇이든 적습니다. 의견은 선택지 가운데 하나로 기록되지 않습니다.",
        "to_decide": "정해야 하는 것",
        "blank_answer": "아직 선택지가 없습니다. 서비스가 어떻게 해야 하는지 적으면 에이전트가 그대로 기록합니다.",
        "prop_effect": "제안대로 만듭니다.",
        "prop_none_fit": "제안은 제안으로 남고, 의견을 담아 다시 묻습니다.",
        "why_now": "먼저 묻는 까닭: 틀렸을 때의 영향 {f}, 기대는 결정 {r}, 구현 뒤 변경 난도 {c}.",
        "lvl": {"high": "큼", "medium": "중간", "low": "작음"},
        "in_ledger": "전체 질문과 결정 보기",
        "form_title": "답안 양식",
        "form_note": "아래 글자를 복사해 채운 뒤 에이전트에게 줍니다. 에이전트는 답을 글자 그대로 새 원문 파일로 저장합니다.",
        "waiting_head": "먼저 정할 질문을 기다리는 것",
        "waiting_on": "다음이 정해진 뒤에 묻습니다: {p}",
        "prev_head": "{r}회차 답으로 정한 것",
        "new_tag": "새로 정함",
        "answer_words": "답",
        "open_head": "맞는 안이 없거나 답이 없어 미결로 남은 것",
        "no_answer_tag": "답 없음",
        "none_fit_tag": "맞는 안 없음",
        "no_answer_text": "미결로 남습니다. 답이 없는 것은 승인이 아닙니다.",
        "none_fit_now": "기획이 필요한 질문으로 바뀌었습니다.",
        "rounds": "질문 회차",
        "round_line": "{r}회차: 버전 {a}에서 묻고 버전 {v}에서 반영했습니다.",
        "round_line_open": "{r}회차: 버전 {a}에서 물었고 아직 답이 없습니다.",
        "asked": "물은 것",
        "answer_kind": {"option": "선택지", "none_fit": "맞는 안 없음", "free": "자유 답", "no_answer": "답 없음"},
        "changed": "바꾼 것",
        "overview": "상세 목차",
        "ov_count": "정할 일 {q}건",
        "ov_count_check": "정할 일 {q}건, 확인할 것 {c}건",
        "ov_none": "정할 일 없음",
        "agg_flow": "단계 {s}개{outside}, 분기 {b}곳, 정할 일 {q}건",
        "agg_structure": "항목 {n}개: 확정 {d}개, 제안 {p}개, 정해지지 않음 {o}개",
        "agg_data": "정보 이동 {m}개, 저장 자리 {s}곳, 보존 기간 정해지지 않음 {u}곳",
        "agg_intent": "일치 {a}줄, 의도와 다름 {c}줄, 정해지지 않음 {b}줄",
        "q_sum": "질문 {n}건(기획 필요 {b}건, 선택 필요 {o}건), 확인할 가설 {h}건, 확인할 제안 {p}건이 있습니다.",
        "q_sum_none": "열린 질문은 없고, 확인할 가설 {h}건, 확인할 제안 {p}건이 있습니다.",
        "q_sum_first": "답이 없으면 착수 범위가 막히는 질문: {list}.",
        "q_list": "한 줄 목록",
        "q_cards": "카드마다 자세히 ({n}건)",
        "more": "자세히",
        "where_pics": "{p}에 표시",
        "pic_short": {"fig-flow": "그림 1", "fig-structure": "그림 2", "fig-data": "그림 3", "fig-intent": "그림 4"},
        "toc_tasks": "하는 일마다 자세히",
        "toc_screens": "화면 컨셉",
        "toc_evidence": "근거",
        "counts": "정할 일 {n}건 (선택 필요 {o}건, 기획 필요 {b}건). 확인할 가설 {h}건. 확인할 제안 {p}건.",
        "counts_none": "정할 일이 없습니다. 확인할 가설 {h}건. 확인할 제안 {p}건.",
        "checker_fail": "계약 검사에서 문제 {n}건을 찾았습니다. 근거의 검사 결과를 보십시오.",
        "checker_insufficient": "계약에 유효한 필수 요구가 없습니다. 근거의 검사 결과를 보십시오.",
        "fig1": "그림 1. 서비스 전체 흐름",
        "fig1_note": "일이 일어나는 순서대로 왼쪽에서 오른쪽으로 읽습니다. 띠 하나가 역할 하나입니다.",
        "fig1_note_narrow": "일이 일어나는 순서대로 위에서 아래로 읽습니다. 단계마다 왼쪽에 그 일을 하는 역할을 적었습니다.",
        "normal_path": "정상 경로",
        "fig2": "그림 2. 무엇으로 만들어지는가",
        "fig2_note": "네 구성품과 구성품 사이의 관계입니다.",
        "structure_views": ("백엔드 구조도", "네 구성품", "구성품 사이 관계"),
        "structure_switch": "구조도 보기",
        "no_relations": "기록된 구성품 관계가 없습니다.",
        "fig3": "그림 3. 정보는 어디로 가는가",
        "fig3_note": "화살표마다 전달하는 정보를 적었습니다. 저장되는 곳마다 아래에 보존 기간을 적었습니다.",
        "data_sequence": "정보 이동 순서도",
        "data_summary": "정보 이동은 {m}개이고, 저장 자리는 {s}곳입니다.",
        "data_retention": "보존 기간 미정 {u}곳",
        "fig4": "그림 4. 의도대로 겪게 되는가",
        "fig4_note": "원하는 것, 서비스가 따르는 규칙, 사용자가 겪는 일을 나란히 놓았습니다.",
        "intent_details": "대조 상세",
        "no_picture": "이 계약에는 그림 재료가 없습니다.",
        "key_title": "그림 읽는 법",
        "key_mini": {"plan": "기획 필요", "choice": "선택 필요", "check": "확인 필요"},
        "key": [
            ("pill", "시작과 끝"),
            ("rect", "단계, 구성품 항목"),
            ("diamond", "조건 분기, 선마다 조건"),
            ("cyl", "저장되는 정보"),
            ("main", "정상 경로"),
            ("num", "정상 경로의 순서"),
            ("thin", "그 밖의 확정된 연결"),
            ("dash", "확정되지 않은 연결: 질문, 가설, 제안"),
            ("out", "서비스 밖 단계"),
            ("plan", "기획 필요: 빈칸을 채움 (채운 주황 표지)"),
            ("choice", "선택 필요: 선택지에서 고름 (주황 테두리 표지)"),
            ("check", "확인 필요: 가설이나 제안 (주황 점선 표지)"),
            ("warn", "주황: 사람이 정하거나 확인할 것"),
        ],
        "outside": "서비스 밖",
        "questions": "정할 일과 확인할 것",
        "q_head": "질문",
        "hyp_head": "확인할 가설",
        "prop_head": "확인할 제안",
        "hyp_n": "가설 {n}",
        "prop_n": "제안 {n}",
        "hyp_what": "가정",
        "hyp_why": "확인되지 않은 까닭",
        "prop_what": "제안 내용",
        "prop_why": "제안인 까닭",
        "prop_words": "기대는 원문",
        "prop_none": "원문에 이 내용이 없습니다.",
        "prop_ask": "만들기 전에 그대로 둘지 고칠지 정해 주십시오.",
        "why_open": "열린 까닭",
        "questions_none": "열린 질문이 없습니다.",
        "need_choice": "선택 필요",
        "need_planning": "기획 필요",
        "need_check": "확인 필요",
        "check_word": "확인 필요",
        "badge_choice": "선택 필요",
        "badge_planning": "기획 필요",
        "badge_check": "확인 필요",
        "mark_plan": "기획",
        "mark_choice": "선택",
        "mark_check": "",
        "mark_check_prefix": "제안 ",
        "first": "먼저 정할 일",
        "where": "자리",
        "where_step": "\u201c{s}\u201d 단계",
        "where_line": "\u201c{a}\u201d에서 \u201c{b}\u201d로 가는 선",
        "where_none": "흐름에 자리가 없음",
        "options": "선택지와 사용자가 겪는 차이",
        "option_n": "선택지 {n}",
        "no_effect": "이 선택지에서 사용자가 겪는 일이 적혀 있지 않습니다.",
        "situation": "빠진 것",
        "related": "경험에서 드러난 점",
        "back_flow": "흐름으로 돌아가기",
        "back_intent": "그림 4로 돌아가기",
        "back_top": "맨 위로",
        "zone": {"ui": "UI", "design": "디자인", "structure": "구조", "backend": "백엔드"},
        "zone_sub": {"ui": "사용자가 보는 화면", "design": "보이는 모습", "structure": "순서와 규칙",
                     "backend": "저장과 처리"},
        "not_specified": "정해지지 않음",
        "handoff_zone": "디자인 스튜디오가 맡는 범위",
        "relations": "구성품 사이의 관계",
        "kept": "보존: {r}",
        "kept_undecided": "보존 기간 정해지지 않음",
        "channel": "서비스 밖 채널",
        "col_intent": "원하는 것",
        "col_rule": "서비스 규칙",
        "col_exp": "사용자가 겪는 일",
        "al_aligned": "일치",
        "al_conflict": "의도와 다름",
        "al_blank": "정해지지 않음",
        "bar_item": "{w} {n}줄",
        "al_unverified": "확인 필요",
        "see_q": "질문 {n}",
        "tasks": "하는 일마다 자세히",
        "tasks_note": "하는 일마다 짧은 순서도를 두고, 그 아래에 단계마다 설명을 적었습니다.",
        "task_goal": "목표",
        "task_done": "끝나는 때",
        "task_flow": "{t} 순서도",
        "steps": "단계 상세",
        "step_who": "누가",
        "step_screen": "화면",
        "step_wait": "기다리는 동안",
        "step_fail": "잘못되면",
        "step_sees": "사용자가 겪는 일",
        "step_next": "다음",
        "rests_on_assumption": "확인되지 않은 가정 위의 예측",
        "fail": "실패",
        "not_allowed": "이 사용자는 할 수 없음",
        "unreached": "시작에서 닿지 않는 단계",
        "unreached_any": "어느 시작에서도 닿지 않는 단계",
        "goto": "\u201c{s}\u201d(으)로 돌아감",
        "goto_down": "\u201c{s}\u201d(으)로 이어짐",
        "user": "사용자",
        "system": "서비스",
        "screens": "화면 컨셉",
        "screens_note": "화면마다 담을 것을 블록으로 적었습니다. 시각 디자인은 디자인 스튜디오에서 합니다.",
        "screen_step": "흐름 단계",
        "screen_open": "이 화면에서 정해지지 않은 것",
        "screen_none": "정해지지 않음",
        "screen_handoff": "디자인 스튜디오가 맡음",
        "design_source": "표시 규칙",
        "design_none": "표시 규칙(색, 글자 크기)을 정한 자료가 없습니다. 디자인 스튜디오가 정할 때까지 기본값을 씁니다.",
        "block": {"input": "입력", "selection": "선택", "list": "목록", "action": "버튼", "notice": "안내",
                  "status": "상태"},
        "evidence": "근거",
        "evidence_note": "그림이 기대는 사용자 원문과 계약 기록입니다. 내부 id 는 여기에만 둡니다.",
        "requirements": "요구",
        "constraints": "제약",
        "decisions": "결정",
        "hypotheses": "가설",
        "user_types": "사용자 유형",
        "user_conditions": "사용자 조건",
        "excerpts": "사용자 원문",
        "excerpts_note": "모든 인용은 출처에서 글자 그대로 옮겼습니다. 위치는 줄과 칸입니다.",
        "checker": "검사 결과",
        "checker_pass": "통과: 기록이 서로 맞고 모든 인용이 원문과 같습니다.",
        "checker_failed": "실패: 문제 {n}건.",
        "checker_insuff": "입력 불충분: 유효한 필수 요구가 없습니다.",
        "held": "보류 중인 알려진 막힘",
        "warnings": "경고",
        "ids": "이 계약에 쓴 id",
        "hash": "계약 해시",
        "version": "계약 버전 {n}",
        "evidence_of": "근거",
        "used_by": "인용한 곳",
        "basis": "근거",
        "picture_of": "그림",
        "picture_item": "항목",
        "prefix": {"UT": "사용자 유형", "UC": "사용자 조건", "TASK": "과업", "ST": "상태", "TR": "단계",
                   "XP": "경험 예측", "OPEN": "미결 질문", "MIS": "불일치", "HYP": "가설", "REQ": "요구",
                   "CON": "제약", "DEC": "결정", "SCR": "화면", "DATA": "데이터", "PERM": "권한", "TIME": "시간",
                   "REC": "복구", "OP": "동작", "HAND": "디자인 인계", "EX": "원문 발췌", "SRC": "출처 파일",
                   "LANE": "역할 레인", "STEP": "흐름 단계", "FLOW": "흐름 선", "PART": "구성품 항목", "CH": "채널",
                   "MOVE": "정보 이동", "LINE": "의도 줄", "OBS": "관찰", "ANS": "답"},
        "priority": {"must": "필수", "should": "권장", "could": "선택"},
        "status_word": {"active": "유효", "withdrawn": "철회", "decided": "확정", "discretion": "구현자 재량",
                        "proposed": "제안, 확인 필요",
                        "unverified": "확인 안 함", "confirmed": "확인됨", "rejected": "틀림"},
        "critical": "중대",
        "minor": "경미",
        "how_to_check": "확인 방법",
        "rec": {"retry": "다시 시도", "edit": "고쳐서 다시 보냄", "restart": "처음부터 다시", "contact": "사람에게 연락",
                "return_link": "링크로 돌아옴", "none": "복구할 길 없음", "undecided": "정해지지 않음"},
        "progress_shown": "진행 표시 있음",
        "progress_not_shown": "진행 표시 없음",
        "can_leave": "떠나도 됨",
        "cannot_leave": "떠나면 안 됨",
    },
}

PARTS = check_contract.TRANSITION_PARTS
STRUCTURE_PARTS = check_contract.STRUCTURE_PARTS
HANGUL = re.compile("[\uac00-\ud7a3]")
ID_RE = re.compile(r"^([A-Z]+)-(\d+)$")

# ---------------------------------------------------------------------------
# Text measurement and wrapping
# ---------------------------------------------------------------------------

FS = 13                 # every text in every picture
LH = FS * 1.4           # line height
NARROW_CHARS = set("il.,:;'|!()[]{}jtfr\"`")
WIDE_LATIN = set("mwMW@%&")
ELLIPSIS = "\u2026"


def char_em(ch):
    """Estimated advance width of one character in em. Deliberately generous."""
    if ch == " ":
        return 0.3
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 1.0
    if ch in NARROW_CHARS:
        return 0.34
    if ch in WIDE_LATIN:
        return 0.9
    if ch.isupper():
        return 0.7
    if ch.isdigit():
        return 0.6
    return 0.57


def text_width(text, size=FS, bold=False):
    text = plain(text)
    return sum(char_em(c) for c in text) * size * (1.06 if bold else 1.0)


def wrap(text, width, size=FS, bold=False):
    """Break text into lines that fit `width` px (estimated). Breaks at spaces, then after hyphens."""
    text = " ".join(plain(text).split())
    if not text:
        return [""]
    tokens = []  # (piece, joined to the previous piece without a space)
    for word in text.split(" "):
        parts = [word] if text_width(word, size, bold) <= width else re.findall(r"[^-]+-?|-", word)
        for i, part in enumerate(parts):
            tokens.append((part, i > 0))
    lines, cur = [], ""
    for piece, glued in tokens:
        cand = piece if not cur else cur + ("" if glued else " ") + piece
        if text_width(cand, size, bold) <= width:
            cur = cand
            continue
        if cur:
            lines.append(cur)
            cur = ""
        while text_width(piece, size, bold) > width:
            cut = 1
            while cut < len(piece) and text_width(piece[:cut + 1], size, bold) <= width:
                cut += 1
            lines.append(piece[:cut])
            piece = piece[cut:]
        cur = piece
    if cur:
        lines.append(cur)
    return lines


def clip(text, width, most=2, bold=False):
    """Wrap to at most `most` lines; returns (lines, cut)."""
    lines = wrap(text, width, FS, bold)
    if len(lines) <= most:
        return lines, False
    last = " ".join(lines[most - 1:])
    while last and text_width(last + ELLIPSIS, FS, bold) > width:
        last = last[:-1]
    return lines[:most - 1] + [last.rstrip() + ELLIPSIS], True


# Ids that contract authors write inside sentences, such as "(DEC-1)". The page body is for people, so
# they are dropped there; the evidence section keeps every text as written.
INLINE_IDS = re.compile(r"\s*\((?:[A-Z]+-\d+)(?:\s*,\s*[A-Z]+-\d+)*\)")
_PLAIN = {"on": True}


def plain(text):
    return INLINE_IDS.sub("", str(text)) if _PLAIN["on"] else str(text)


def esc(text):
    return html.escape(plain(text), quote=False)


def attr(text):
    return html.escape(str(text), quote=True)


def _id_key(oid):
    m = ID_RE.match(oid or "")
    return (m.group(1), int(m.group(2))) if m else (oid or "", 0)


# ---------------------------------------------------------------------------
# SVG builder. Every drawn element is also recorded for the layout tests.
# ---------------------------------------------------------------------------


class Fig(object):
    def __init__(self, width):
        self.width = width
        self.parts = []
        self.boxes = []   # (kind, x, y, w, h)
        self.texts = []   # (x, y, w, h, text)
        self.segs = []    # (x1, y1, x2, y2, cls)
        self.bottom = 0
        self.vertical = False

    def _grow(self, y):
        self.bottom = max(self.bottom, y)

    def open_link(self, href):
        if href:
            self.parts.append('<a href="%s">' % attr(href))

    def close_link(self, href):
        if href:
            self.parts.append("</a>")

    def decision(self, x, y, w, h):
        mid_x, mid_y = x + w / 2, y + h / 2
        self.parts.append('<path class="bx" d="M%g %g L%g %g L%g %g L%g %g Z"/>' %
                          (x, mid_y, mid_x, y, x + w, mid_y, mid_x, y + h))
        self.boxes.append(("diamond", x, y, w, h))
        self._grow(y + h)

    def band(self, x, y, w, h, *, cls=""):
        klass = "band" + (" " + cls if cls else "")
        self.parts.append('<rect class="%s" x="%g" y="%g" width="%g" height="%g"/>' % (klass, x, y, w, h))
        self.boxes.append(("band", x, y, w, h))

    def rect(self, x, y, w, h, cls="", pill=False):
        rx = min(h / 2.0, 16) if pill else 2
        klass = "bx" + (" " + cls if cls else "")
        self.parts.append('<rect class="%s" x="%g" y="%g" width="%g" height="%g" rx="%g"/>' % (klass, x, y, w, h, rx))
        self.boxes.append(("pill" if pill else "rect", x, y, w, h))
        self._grow(y + h)

    def diamond(self, cx, cy, r=7, cls=""):
        self.parts.append('<path class="bx%s" d="M%g %g L%g %g L%g %g L%g %g Z"/>'
                          % (" " + cls if cls else "", cx, cy - r, cx + r, cy, cx, cy + r, cx - r, cy))
        self.boxes.append(("diamond", cx - r, cy - r, 2 * r, 2 * r))

    def cylinder(self, x, y, w, h, cls=""):
        e = 5  # half height of the ellipse
        klass = "bx" + (" " + cls if cls else "")
        self.parts.append('<path class="%s" d="M%g %g A%g %g 0 0 1 %g %g L%g %g A%g %g 0 0 1 %g %g Z"/>'
                          % (klass, x, y + e, w / 2.0, e, x + w, y + e, x + w, y + h - e, w / 2.0, e, x, y + h - e))
        self.parts.append('<path class="%s" d="M%g %g A%g %g 0 0 0 %g %g"/>' % (klass + " nofill", x, y + e, w / 2.0, e,
                                                                             x + w, y + e))
        self.boxes.append(("cyl", x, y, w, h))
        self._grow(y + h)

    def text(self, x, y, s, cls="t", bold=False, anchor="start"):
        """One line of text whose box starts at y. Returns the next y."""
        w = text_width(s, FS, bold)
        left = x if anchor == "start" else (x - w / 2.0 if anchor == "middle" else x - w)
        self.parts.append('<text class="%s" x="%g" y="%g"%s%s>%s</text>' % (
            cls, x, y + FS * 1.05, ' font-weight="600"' if bold else "",
            ' text-anchor="%s"' % anchor if anchor != "start" else "", esc(s)))
        self.texts.append((left, y, w, LH, s))
        self._grow(y + LH)
        return y + LH

    def lines(self, x, y, lines, cls="t", bold=False, anchor="start", href=None):
        self.open_link(href)
        for ln in lines:
            y = self.text(x, y, ln, cls, bold, anchor)
        self.close_link(href)
        return y

    def path(self, points, cls="ln"):
        pts = []
        for p in points:
            if not pts or pts[-1] != p:
                pts.append(p)
        if len(pts) < 2:
            return
        self.parts.append('<path class="%s" d="M%s"/>' % (cls, " L".join("%g %g" % p for p in pts)))
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            self.segs.append((x1, y1, x2, y2, cls))
            self._grow(max(y1, y2))

    def head(self, x, y, direction, cls="ah", a=4):
        """Arrowhead with its tip at (x, y), pointing right, left, down or up."""
        if direction == "right":
            tri = [(x - 2 * a, y - a), (x, y), (x - 2 * a, y + a)]
        elif direction == "left":
            tri = [(x + 2 * a, y - a), (x, y), (x + 2 * a, y + a)]
        elif direction == "down":
            tri = [(x - a, y - 2 * a), (x, y), (x + a, y - 2 * a)]
        else:
            tri = [(x - a, y + 2 * a), (x, y), (x + a, y + 2 * a)]
        self.parts.append('<path class="%s" d="M%s Z"/>' % (cls, " L".join("%g %g" % p for p in tri)))

    def arrow(self, points, cls="ln", head_cls="ah"):
        """A line ending in an arrowhead. The last segment gives the direction."""
        self.path(points, cls)
        (x1, y1), (x2, y2) = points[-2], points[-1]
        if y1 == y2:
            d = "right" if x2 > x1 else "left"
        else:
            d = "down" if y2 > y1 else "up"
        self.head(x2, y2, d, head_cls, 5 if "main" in cls else 4)

    def svg(self, label, cls, height=None, *, interactive=False):
        h = (height if height is not None else self.bottom) + 2
        return ('<svg class="fig %s" role="%s" aria-label="%s" viewBox="0 0 %g %g" width="%g" height="%g">%s</svg>'
                % (cls, "group" if interactive else "img", attr(label), self.width, h, self.width, h,
                   "".join(self.parts)))


def line_cls(main=False, dashed=False, warn=False):
    """One meaning per line: thick for the confirmed normal path, dashed for what is not confirmed. A dashed
    line is never thick."""
    return "ln" + (" main" if main and not dashed else "") + (" dash" if dashed else "") + (" warn" if warn else "")


def head_cls(main=False, warn=False):
    return "ah" + (" warn" if warn else "")


# ---------------------------------------------------------------------------
# Contract index
# ---------------------------------------------------------------------------


class Ctx(object):
    def __init__(self, contract, base_dir, lang, result):
        self.c = contract
        self.base_dir = base_dir
        self.lang = lang
        self.L = LABELS[lang]
        self.result = result
        self.walk = contract.get("walk") or {}
        self.comp = self.walk.get("components") or {}
        self.pic = contract.get("picture") or None
        self.build = render_build.C.compare(contract, lang) if render_build.C.has_observations(contract) else None
        self.by_id = {}
        for key in ("sources", "excerpts", "user_types", "requirements", "constraints", "decisions",
                    "hypotheses", "open_items", "operations"):
            for o in contract.get(key) or []:
                self._add(o)
        for h in (contract.get("design") or {}).get("handoff_points") or []:
            self._add(h)
        for key in ("user_conditions", "predictions", "mismatches", "observations", "tasks"):
            for o in self.walk.get(key) or []:
                self._add(o)
        for key in check_contract.COMPONENT_LISTS:
            for o in self.comp.get(key) or []:
                self._add(o)
        for frame in self.comp.get("frames") or []:
            self._add(frame)
        self.task_of = {}
        for t in self.walk.get("tasks") or []:
            for s in t.get("states") or []:
                self._add(s)
                self.task_of[s.get("id")] = t
            for tr in t.get("transitions") or []:
                self._add(tr)
                self.task_of[tr.get("id")] = t
        if self.pic:
            flow = self.pic.get("service_flow") or {}
            for key in ("lanes", "steps", "edges"):
                for o in flow.get(key) or []:
                    self._add(o)
            for part in STRUCTURE_PARTS:
                for o in (self.pic.get("structure") or {}).get(part) or []:
                    self._add(o)
            for key in ("channels", "data_flows", "intent_links", "entities", "relations"):
                for o in self.pic.get(key) or []:
                    self._add(o)
        for r in contract.get("rounds") or []:
            for o in r.get("answers") or []:
                self._add(o)
        self.issues = {}
        for v in result.get("violations") or []:
            self.issues.setdefault(v.get("item"), []).append(v)
        self._units = None
        self.scope_index = render_scope.S.Index(contract)
        self.flow_groups = flow_sections.step_groups(self.scope_index, flow_model(self))

    def _add(self, obj):
        oid = obj.get("id") if isinstance(obj, dict) else None
        if oid and oid not in self.by_id:
            self.by_id[oid] = obj

    def get(self, oid):
        return self.by_id.get(oid) or {}

    # -- questions ---------------------------------------------------------

    def units(self):
        """Questions to answer, one per issue (same grouping as the checker), critical first.
        Each unit gets its display number (question_round.display_numbers): the label the page shows, the same in
        every round."""
        if self._units is None:
            us = check_contract.question_units(self.c)
            nums = self.numbers()
            for u in us:
                u["n"] = Q.unit_number(nums, u, self.c) or 0
            sev = {"critical": 0, "minor": 1}
            if self.c.get("start_policy") == "core_questions":
                us.sort(key=lambda u: (not u["core"], u["n"]))
            else:
                us.sort(key=lambda u: (sev.get(u["severity"], 1), u["n"]))
            self.unit_of = {}
            for u in us:
                u["anchor"] = u["primary"].get("anchor")
                for m in [u["primary"]] + u["mismatches"]:
                    self.unit_of[m.get("id")] = u
            self._units = us
        return self._units

    def numbers(self):
        if getattr(self, "_numbers", None) is None:
            self._numbers = Q.display_numbers(self.c)
        return self._numbers

    def unit(self, qid):
        self.units()
        return self.unit_of.get(qid)

    def need(self, kind):
        return self.L["need_choice"] if kind == "options" else self.L["need_planning"]

    def badge_word(self, kind):
        return self.L["badge_choice"] if kind == "options" else self.L["badge_planning"]

    def proposals(self):
        """Proposed decisions with their display numbers: what the agent filled in and the user confirms."""
        if getattr(self, "_props", None) is None:
            nums = self.numbers()["proposal"]
            self._props = sorted([d for d in self.c.get("decisions") or [] if d.get("status") == "proposed"],
                                 key=lambda d: nums.get(d["id"], 0))
            self.prop_n = {d["id"]: nums[d["id"]] for d in self._props}
        return self._props

    def hyp_cards(self):
        """Unchecked hypotheses with their display numbers."""
        if getattr(self, "_hyps", None) is None:
            nums = self.numbers()["hypothesis"]
            self._hyps = sorted(self.unverified_hypotheses(), key=lambda h: nums.get(h["id"], 0))
            self.hyp_n = {h["id"]: nums.get(h["id"], 0) for h in self._hyps}
        return self._hyps

    def is_proposal(self, rid):
        self.proposals()
        return rid in self.prop_n

    def marks_for(self, refs, kinds=("question", "hypothesis", "proposal")):
        """Every orange mark the refs call for, once each: (short text, long text, href).
        A question gives its number and kind, a hypothesis 'needs checking', a proposal 'needs checking'."""
        L = self.L
        self.proposals()
        self.hyp_cards()
        out, seen = [], set()
        for r in refs or []:
            href = None
            if "question" in kinds:
                u = self.unit(r)
                if u is None and r.startswith("HYP-") and self.get(r).get("open_item"):
                    u = self.unit(self.get(r)["open_item"])
                if u:
                    href = "#q%d" % u["n"]
                    short = "%d %s" % (u["n"], self.badge_word(u["kind"]))
                    long_ = "%s, %s" % (L["see_q"].format(n=u["n"]), self.need(u["kind"]))
            if href is None and "hypothesis" in kinds and r in self.hyp_n:
                href = "#h%d" % self.hyp_n[r]
                short = long_ = "%s, %s" % (L["hyp_n"].format(n=self.hyp_n[r]), L["check_word"])
            if href is None and "proposal" in kinds and r in self.prop_n:
                href = "#p%d" % self.prop_n[r]
                short = long_ = "%s, %s" % (L["prop_n"].format(n=self.prop_n[r]), L["check_word"])
            if href and href not in seen:
                seen.add(href)
                out.append((short, long_, href))
        return out

    def mark_of(self, refs, kinds=("question", "hypothesis", "proposal")):
        """The first orange mark for an item that waits on something: (long text, href) or (None, None)."""
        ms = self.marks_for(refs, kinds)
        return (ms[0][1], ms[0][2]) if ms else (None, None)

    def round_plan(self):
        """The questions of this round (question_round.plan), or None when the contract does not use rounds and
        has no importance recorded."""
        if getattr(self, "_plan", "x") == "x":
            self._plan = Q.plan(self.c)
        return self._plan

    def last_round(self):
        """The latest round whose answers this contract version or an earlier one applies, or None. A version that
        only adds questions after a round keeps showing what that round decided."""
        ver = (self.c.get("version") or {}).get("number") or 0
        done = [r for r in self.c.get("rounds") or [] if r.get("answers") and (r.get("version") or ver + 1) <= ver]
        return max(done, key=lambda r: r.get("number", 0)) if done else None

    def new_decisions(self):
        r = self.last_round()
        out = []
        for ch in (r or {}).get("changes") or []:
            for d in ch.get("decisions") or []:
                if d not in out and self.get(d).get("status") in ("decided", "discretion"):
                    out.append(d)
        return out

    def unverified_hypotheses(self):
        return [h for h in self.c.get("hypotheses") or [] if h.get("status") == "unverified"]

    def step_label(self, sid):
        return self.get(sid).get("label") or ""

    def where(self, anchor):
        L = self.L
        o = self.get(anchor)
        if anchor and anchor.startswith("STEP-") and o:
            return L["where_step"].format(s=o.get("label", ""))
        if anchor and anchor.startswith("FLOW-") and o:
            return L["where_line"].format(a=self.step_label(o.get("from")), b=self.step_label(o.get("to")))
        return L["where_none"]

    def task_href(self, refs, lane=None):
        """Link target for a flow step: the task its refs belong to. When the refs reach several tasks, the
        task of the step's role (lane) wins, so that a volunteer's step opens the volunteer's task."""
        tasks = []
        for r in refs or []:
            t = self.by_id.get(r) if r.startswith("TASK-") else self.task_of.get(r)
            if t is not None and t.get("id") not in [x.get("id") for x in tasks]:
                tasks.append(t)
        if not tasks:
            return None
        uts = set()
        if lane:
            uts = set(self.get(lane).get("user_types") or [])
        for t in tasks:
            mine = {self.get(u).get("user_type") for u in t.get("user_conditions") or []}
            if uts and mine & uts:
                return "#" + t["id"]
        return "#" + tasks[0]["id"]

    def actor_name(self, actor, task=None):
        if actor == "system":
            return self.L["system"]
        if actor == "user":
            if task is not None:
                uts = {self.get(u).get("user_type") for u in task.get("user_conditions") or []}
                if len(uts) == 1:
                    ut = uts.pop()
                    if ut in self.by_id:
                        return self.get(ut).get("name") or self.L["user"]
            return self.L["user"]
        return self.get(actor).get("name") or self.L["user"]

    def source_line(self, src_id, line):
        path = self.get(src_id).get("path")
        if not path or os.path.isabs(path) or ".." in path.replace("\\", "/").split("/"):
            return None
        try:
            with open(os.path.join(self.base_dir, path), encoding="utf-8") as f:
                lines = f.read().splitlines()
        except (IOError, OSError, UnicodeDecodeError):
            return None
        if isinstance(line, int) and 1 <= line <= len(lines):
            return lines[line - 1]
        return None


# ---------------------------------------------------------------------------
# Picture 1: the whole service flow
# ---------------------------------------------------------------------------

WIDE = 1240             # width of the wide pictures (the page column at 1280)
NARROW = 356            # width of the narrow pictures (390 minus the page padding)
NODE_PY = 7
NODE_H = 2 * LH + 2 * NODE_PY
MARK_H = 20             # one badge or caption line under a node (an 18 px tag 2 px under the line above)
LANE_W = 96             # lane names (wide)
DIA = 7                 # half diagonal of a branch diamond


def flow_model(ctx):
    """Steps, edges, lanes and the normal paths of picture.service_flow: `chains` (one per role that starts on its
    own) and `chain` (all of them one after another)."""
    flow = (ctx.pic or {}).get("service_flow") or {}
    steps = [s for s in flow.get("steps") or []]
    by = {s["id"]: s for s in steps}
    edges = [e for e in flow.get("edges") or [] if e.get("from") in by and e.get("to") in by]
    lanes = list(flow.get("lanes") or [])
    main_out = {}
    main_in = set()
    for e in edges:
        if e.get("kind") == "main":
            main_out.setdefault(e["from"], e)
            main_in.add(e["to"])
    heads = [s["id"] for s in steps if s["id"] in main_out and s["id"] not in main_in]
    if not heads:
        heads = [s["id"] for s in steps if s.get("kind") == "start"][:1]
    chains, taken = [], set()
    for head in heads:
        chain = []
        cur = head
        while cur and cur not in chain and cur not in taken:
            chain.append(cur)
            e = main_out.get(cur)
            cur = e["to"] if e else None
        taken.update(chain)
        chains.append(chain)
    # `chains` holds one normal path per role that starts on its own; `chain` is all of them one after another, so
    # every consumer that numbers, lists or orders the normal path sees every role's path
    chain = [sid for c in chains for sid in c]
    main_ids = {main_out[s]["id"] for c in chains for s in c if s in main_out and main_out[s]["to"] in c}
    return {"steps": steps, "by": by, "edges": edges, "lanes": lanes, "chain": chain, "chains": chains,
            "main": main_ids}


def flow_href(ctx, step, service):
    if service:
        return "#" + ctx.flow_groups[step["id"]][0]
    return ctx.task_href(step.get("refs"), step.get("lane"))


def edge_dashed(ctx, e):
    """A line is drawn dashed when it is not confirmed: it rests on a question, a hypothesis or a proposal."""
    return any(r.startswith(("OPEN-", "HYP-")) or ctx.is_proposal(r) for r in e.get("refs") or [])


def badge_text(ctx, v):
    return json.dumps(v, sort_keys=True, ensure_ascii=False)


def step_marks(ctx, model):
    """Lines under each step: question badges, proposal badges (from a dashed line into it) and the outside
    caption."""
    marks = {s["id"]: [] for s in model["steps"]}
    seen = {s["id"]: set() for s in model["steps"]}

    def add(sid, short, href, kind):
        if sid in marks and href not in seen[sid]:
            seen[sid].add(href)
            marks[sid].append(("badge", {"text": short, "href": href, "kind": kind}))
    for u in ctx.units():
        a = u["anchor"]
        sid = a if a in marks else (ctx.get(a).get("from") if a and a.startswith("FLOW-") else None)
        if sid in marks:
            add(sid, "%d %s" % (u["n"], ctx.badge_word(u["kind"])), "#q%d" % u["n"], mark_kind(u["kind"]))
    # Proposals are marked in picture 1 where they make a line uncertain (a dashed line); the steps they shape
    # carry them in pictures 2 and 4 and in the screen concepts.
    for e in model["edges"]:
        for short, _, href in ctx.marks_for(e.get("refs"), ("proposal",)):
            add(e["to"], short, href, "check")
    # Tags of one kind under one step share one tag ("1, 7 planning"); each number stays its own link. The
    # shape tells the kind, the key spells it out.
    L = ctx.L
    for sid, ms in marks.items():
        merged, at = [], {}
        for kind, v in ms:
            k = v["kind"]
            num = v["href"][2:]
            if k not in at:
                at[k] = len(merged)
                merged.append(("badge", {"kind": k, "items": [], "word": L["mark_" + k],
                                         "prefix": L["mark_check_prefix"] if k == "check" else ""}))
            merged[at[k]][1]["items"].append([num, v["href"], v["text"]])
        for kind, v in merged:
            v["text"] = (v["prefix"] + ", ".join(i[0] for i in v["items"]) + " " + v["word"]).strip()
        marks[sid] = merged
    for s in model["steps"]:
        if s.get("kind") == "outside":
            marks[s["id"]].append(("caption", ctx.L["outside"]))
    return marks


def mark_kind(unit_kind):
    """Shape of an orange mark: a filled tag for a blank that needs planning, an outlined tag for a choice among
    options, a dashed tag for an assumption or a proposal to check. One colour, three shapes."""
    return "choice" if unit_kind == "options" else "plan"


MARK_CLS = {"plan": ("mark fill", "wf"), "choice": ("mark", "w"), "check": ("mark dash", "w")}


def node_cls(step):
    return "out" if step.get("kind") == "outside" else ""


def mark_lines(kind, v, w):
    """Lines of one mark under a node of width w."""
    if kind == "badge":
        return wrap(v["text"], max(w - 12, 40))
    return wrap(v, max(w, 40))


def split_marks(marks, w):
    """A shared tag that does not fit on one line at width w is split back into one tag per item."""
    out = []
    for kind, v in marks:
        if kind == "badge" and v.get("items") and len(v["items"]) > 1 and len(wrap(v["text"], max(w - 12, 40))) > 1:
            for it in v["items"]:
                one = dict(v, items=[it])
                one["text"] = (v["prefix"] + it[0] + " " + v["word"]).strip()
                out.append((kind, one))
        else:
            out.append((kind, v))
    return out


MARK_GAP = 6            # space between two tags that share a line under a node
MARK_SLACK = 48         # a line of tags may reach this far past the node's right edge (into the column gap)


def mark_reach(x, w, nxt=None):
    """The right end a line of tags under a node at x may reach: MARK_SLACK into the gap, never closer than 6 px
    to the next node of the same row (nxt, its left x)."""
    r = x + w + MARK_SLACK
    return min(r, nxt - 6) if nxt is not None else r


def _mark_layout(marks, x, y, w, reach=None):
    """([(kind, value, lines, box)], height) of the marks under a node, top to bottom. Tags of one line each that
    fit side by side up to `reach` (default: the node's width) share a line, so tags of different kinds under one
    step take one line, not one each. Captions always take a line of their own."""
    limit = x + w if reach is None else reach
    out = []
    y0 = y
    cur_x, row_h = None, 0
    for kind, v in split_marks(marks, w):
        lines = mark_lines(kind, v, w)
        h = MARK_H + (len(lines) - 1) * LH
        bw = (max(text_width(t) for t in lines) + 12) if kind == "badge" else max(text_width(t) for t in lines)
        if kind == "badge" and len(lines) == 1 and cur_x is not None and cur_x + bw <= limit:
            out.append((kind, v, lines, (cur_x, y + 2, bw, h - 2)))
            cur_x += bw + MARK_GAP
            row_h = max(row_h, h)
            continue
        y += row_h
        out.append((kind, v, lines, (x, y + 2, bw, h - 2)))
        row_h = h
        cur_x = (x + bw + MARK_GAP) if kind == "badge" and len(lines) == 1 else None
    return out, (y + row_h - y0)


def mark_boxes(marks, x, y, w, reach=None):
    """(kind, value, lines, box) of each mark under a node, top to bottom (see _mark_layout)."""
    return _mark_layout(marks, x, y, w, reach)[0]


def marks_height(marks, w, reach=None):
    """Height of the marks under a node; reach as in mark_boxes, relative to the node's left x."""
    return _mark_layout(marks, 0, 0, w, reach)[1]


def draw_marks(ctx, f, x, y, marks, w=10000, reach=None):
    """Badges and captions under a node (a long badge wraps to the node's width; one-line tags share a line up to
    reach). Returns the next y."""
    for kind, v, lines, (bx, by, bw, bh) in mark_boxes(marks, x, y, w, reach):
        if kind == "badge" and v.get("items"):
            box_cls, text_cls = MARK_CLS[v["kind"]]
            f.rect(bx, by, bw, bh, box_cls, pill=False)
            ty = by + (bh - len(lines) * LH) / 2.0
            if len(lines) == 1:
                # one line: every number is its own link, the shared word follows
                # The shared words (prefix and kind) belong to the first item's link, so no orange word is
                # without a link.
                tx = bx + 6
                first = v["items"][0][1]
                if v["prefix"]:
                    f.open_link(first)
                    f.text(tx, ty, v["prefix"].strip(), text_cls)
                    f.close_link(first)
                    tx += text_width(v["prefix"])
                for i, (num, href, _) in enumerate(v["items"]):
                    more_ = i + 1 < len(v["items"])
                    f.open_link(href)
                    f.text(tx, ty, num + ("," if more_ else ""), text_cls)
                    f.close_link(href)
                    tx += text_width(num + (", " if more_ else " "))
                if v["word"]:
                    f.open_link(first)
                    f.text(tx, ty, v["word"], text_cls)
                    f.close_link(first)
            else:
                href = v["items"][0][1]
                f.open_link(href)
                f.lines(bx + 6, ty, lines, text_cls)
                f.close_link(href)
        elif kind == "badge":
            box_cls, text_cls = MARK_CLS[v.get("kind", "choice")]
            f.open_link(v["href"])
            f.rect(bx, by, bw, bh, box_cls, pill=False)
            f.lines(bx + 6, by + (bh - len(lines) * LH) / 2.0, lines, text_cls)
            f.close_link(v["href"])
        else:
            f.lines(bx, by - 2 + (MARK_H - LH) / 2.0, lines, "m")
        y = max(y, by + bh)
    return y


NUM_R = 8               # radius of the order number on the normal path


def num_box(x, y):
    """Box of the order number drawn on the top left corner of a step at (x, y)."""
    return (x + 1 - NUM_R, y + 1 - NUM_R, 2 * NUM_R, 2 * NUM_R)


def draw_num(f, x, y, n):
    """The step's place on the normal path: a black disc with a white number on the step's top left corner, so it
    reads apart from the orange question tags (shape and colour both differ)."""
    cx, cy = x + 1, y + 1
    f.parts.append('<circle class="num" cx="%g" cy="%g" r="%g"/>' % (cx, cy, NUM_R))
    f.boxes.append(("num",) + num_box(x, y))
    f.text(cx, cy - LH / 2.0, str(n), "nt", bold=True, anchor="middle")


def draw_step(ctx, f, step, x, y, w, h=None, *, service=False):
    """A flow step node: rounded ends for start and end, a rectangle otherwise."""
    pill = step.get("kind") in ("start", "end")
    h = NODE_H if h is None else h
    diamond = service and step.get("kind") == "decision"
    if service:
        lines, cut = wrap(step.get("label", ""), w * .62 if diamond else w - 12), False
        f.parts.append('<g class="flow-step" data-step="%s" data-kind="%s">' %
                       (attr(step["id"]), attr(step.get("kind", ""))))
    else:
        lines, cut = clip(step.get("label", ""), w - 12, int(round((h - 2 * NODE_PY) / LH)))
    href = flow_href(ctx, step, service)
    f.open_link(href)
    if cut:
        f.parts.append("<title>%s</title>" % esc(step.get("label", "")))
    ty = y + (h - len(lines) * LH) / 2.0
    if diamond:
        f.decision(x, y, w, h)
        f.lines(x + w / 2, ty, lines, "t", anchor="middle")
    else:
        f.rect(x, y, w, h, node_cls(step), pill=pill)
        f.lines(x + 6, ty, lines, "t")
    f.close_link(href)
    if service:
        f.parts.append("</g>")


def flow_node_height(step, width):
    decision = step.get("kind") == "decision"
    lines = wrap(step.get("label", ""), width * .62 if decision else width - 12)
    line_height = len(lines) * LH + (LH if decision and len(lines) > 1 else 0)
    return max(NODE_H, line_height + 2 * NODE_PY)


def decision_inset(half_axis, offset, half_span):
    return half_axis * abs(offset) / half_span


SPACE = 16              # least distance between two parallel lines of different connections
CH_PAD = 11             # a channel's last track keeps this far from the row under it (clear of the order numbers)
LABEL_PAD = 3


def flow_wide(ctx):
    """Swimlane flowchart, left to right. Returns (svg, fig)."""
    m = flow_model(ctx)
    marks = step_marks(ctx, m)
    key = json.dumps([m["steps"], m["edges"], m["lanes"], sorted(m["main"]), ctx.lang,
                      {k: [(a, v if a != "badge" else badge_text(ctx, v)) for a, v in vs] for k, vs in marks.items()}],
                     sort_keys=True, ensure_ascii=False)
    lay = _WIDE_CACHE.get(key)
    if lay is None:
        lay = WideFlow(ctx, m, marks)
        if lay.ncols > 9:
            f = vflow(ctx, m, marks, 720, NX)
            f.vertical = True
            return f.svg(ctx.L["fig1"], "flow1 wide", interactive=True), f
        lay.solve()
        _WIDE_CACHE[key] = lay
    f = lay.draw(ctx)
    return f.svg(ctx.L["fig1"], "flow1 wide", lay.total, interactive=True), f


_WIDE_CACHE = {}


def seg_list(points):
    out = []
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        if (x1, y1) != (x2, y2):
            out.append((x1, y1, x2, y2))
    return out


def rect_hit(seg, box, pad=1.0):
    x1, y1, x2, y2 = seg
    bx, by, bw, bh = box
    return (min(x1, x2) < bx + bw - pad and max(x1, x2) > bx + pad
            and min(y1, y2) < by + bh - pad and max(y1, y2) > by + pad)


def boxes_overlap(a, b, pad=0.0):
    return (min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > -pad
            and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > -pad)


def line_conflicts(segs_by_edge):
    """(crossings, close parallels) between lines of different connections.
    A crossing is a horizontal and a vertical line that meet (touching counts). Two parallel lines closer than
    SPACE whose extents overlap are a close parallel."""
    items = [(eid, s) for eid, ss in segs_by_edge.items() for s in ss]
    cross = []
    close = []
    for i in range(len(items)):
        ea, a = items[i]
        for j in range(i + 1, len(items)):
            eb, b = items[j]
            if ea == eb:
                continue
            ah, bh = a[1] == a[3], b[1] == b[3]
            if ah != bh:
                h, v = (a, b) if ah else (b, a)
                hx0, hx1 = sorted((h[0], h[2]))
                vy0, vy1 = sorted((v[1], v[3]))
                if hx0 - 0.5 <= v[0] <= hx1 + 0.5 and vy0 - 0.5 <= h[1] <= vy1 + 0.5:
                    cross.append((ea, eb))
            elif ah:
                lo = max(min(a[0], a[2]), min(b[0], b[2]))
                hi = min(max(a[0], a[2]), max(b[0], b[2]))
                if hi - lo > 0.5 and abs(a[1] - b[1]) < SPACE - 0.01:
                    close.append((ea, eb, abs(a[1] - b[1])))
            else:
                lo = max(min(a[1], a[3]), min(b[1], b[3]))
                hi = min(max(a[1], a[3]), max(b[1], b[3]))
                if hi - lo > 0.5 and abs(a[0] - b[0]) < SPACE - 0.01:
                    close.append((ea, eb, abs(a[0] - b[0])))
    return cross, close


class WideFlow(object):
    """Lanes as bands, steps in columns by their order on the normal path. Every connection is routed with
    horizontal and vertical lines through the gaps between columns and the channels between rows, then the
    choices (exit of a diamond, track in a gap or channel, way around for lines back) are searched so that no
    two lines cross and parallel lines keep SPACE apart. Condition labels sit as near the start as they fit."""

    def __init__(self, ctx, m, marks):
        self.m = m
        self.marks = marks
        self.by = m["by"]
        self.edges = m["edges"]
        self.main = m["main"]
        self.dashed = {e["id"]: edge_dashed(ctx, e) for e in self.edges}
        self.edge_by = {e["id"]: e for e in self.edges}
        self._ranks()
        self._rows()
        lanes = self.lanes
        self.lane_w = int(min(112, max([64] + [text_width(ln.get("label", ""), FS, True) + 18 for ln in lanes])))
        self.extra = {}            # channel -> extra height for labels
        self.no_pack = set()       # steps whose tags keep to the node's width (a line would cross a packed tag)
        self.mark_shift = {}       # step -> px its line of tags starts left of the node (a line blocks the right)
        self.extra_gap = {}        # gap -> extra width for labels
        self.options = {e["id"]: self._route_options(e) for e in self.edges}
        self.column_ports = {
            min((edge["from"], edge["to"]), key=self.row_of.__getitem__)
            for edge in self.edges if self.options[edge["id"]] == ["col"]
        }

    # -- grid ----------------------------------------------------------------

    def _ranks(self):
        m, by = self.m, self.by
        rank = {}
        for chain in m.get("chains") or [m["chain"]]:
            rank.update({sid: i for i, sid in enumerate(chain)})
        changed = True
        while changed:
            changed = False
            for e in self.edges:
                if e.get("kind") != "return" and e["from"] in rank and e["to"] not in rank:
                    # What follows an end step hangs below it, in the same column.
                    rank[e["to"]] = rank[e["from"]] + (0 if by[e["from"]].get("kind") == "end" else 1)
                    changed = True
        for e in self.edges:
            if e["from"] in rank and e["to"] not in rank:
                rank[e["to"]] = rank[e["from"]] + 1
        for s in m["steps"]:
            rank.setdefault(s["id"], 0)
        self.rank = rank
        self.ncols = max(rank.values()) + 1 if rank else 1

    def _rows(self):
        m, by, rank = self.m, self.by, self.rank
        lanes = list(m["lanes"])
        lane_ids = [ln["id"] for ln in lanes]
        for s in m["steps"]:
            if s.get("lane") not in lane_ids:
                lane_ids.append(s.get("lane"))
                lanes.append({"id": s.get("lane"), "label": ""})
        taken, sub = set(), {}
        order = m["chain"] + [s["id"] for s in m["steps"] if s["id"] not in m["chain"]]
        for sid in order:
            lane, r = by[sid].get("lane"), rank[sid]
            k = 0
            # a step hanging below an end step goes under it
            if any(e["to"] == sid and by[e["from"]].get("kind") == "end" for e in self.edges):
                src = [e["from"] for e in self.edges if e["to"] == sid][0]
                if by[src].get("lane") == lane:
                    k = sub.get(src, 0) + 1
            while (lane, r, k) in taken:
                k += 1
            taken.add((lane, r, k))
            sub[sid] = k
        rows = []
        for lid in lane_ids:
            n = max([sub[s["id"]] + 1 for s in m["steps"] if s.get("lane") == lid] + [1])
            rows += [(lid, k) for k in range(n)]
        self.lanes, self.lane_ids, self.rows = lanes, lane_ids, rows
        self.row_of = {sid: rows.index((by[sid].get("lane"), sub[sid])) for sid in by}
        self.cell = {(self.row_of[sid], rank[sid]): sid for sid in by}

    # -- routes -----------------------------------------------------------------

    def _clear(self, row, c0, c1):
        return all((row, c) not in self.cell for c in range(c0 + 1, c1))

    def _column_clear(self, col, r0, r1):
        lo, hi = sorted((r0, r1))
        return all((r, col) not in self.cell for r in range(lo + 1, hi))

    def _route_options(self, e):
        s, t = e["from"], e["to"]
        cs, ct = self.rank[s], self.rank[t]
        rs, rt = self.row_of[s], self.row_of[t]
        if cs == ct and rs != rt and self._column_clear(cs, rs, rt):
            return ["col"]
        if ct > cs:
            opts = []
            if rs == rt and self._clear(rs, cs, ct):
                opts.append("straight")
            elif self._clear(rt, cs, ct):
                opts.append("jog")
            opts.append("chan")
            return opts
        return ["outer_bottom", "outer_top"]

    def _ports(self, sid):
        """Exits of a step. A decision leaves through the tips of its diamond, another step through its right
        side (or its bottom for a line round the outside)."""
        if self.by[sid].get("kind") == "decision":
            return ["right", "top", "bottom"]
        return ["right", "right_up", "right_down", "bottom"]

    def _port_ok(self, e, route, port):
        rs, rt = self.row_of[e["from"]], self.row_of[e["to"]]
        dec = self.by[e["from"]].get("kind") == "decision"
        if route == "col":
            return port == "col"
        if port == "col":
            return False
        if route == "outer_bottom":
            return port == "bottom"
        if route == "straight":
            return port == "right"
        if route == "outer_top":
            return port in (("right", "top") if dec else ("right", "right_up"))
        if port == "top":
            return dec and rt < rs
        if port == "bottom":
            return dec and rt > rs
        if port == "right_up":
            return not dec and rt < rs
        if port == "right_down":
            return not dec and rt > rs
        return port == "right"

    def combos(self, sid):
        """Every way to give the lines that leave a step a route and an exit, each exit used once."""
        outs = [e for e in self.edges if e["from"] == sid]
        ports = self._ports(sid) + ["col"]
        per = [[(r, p) for r in self.options[e["id"]] for p in ports if self._port_ok(e, r, p)] or [("chan", "right")]
               for e in outs]
        out = []
        for combo in itertools.product(*per):
            ps = [p for _, p in combo if p != "col"]
            if len(ps) == len(set(ps)):
                out.append(combo)
            if len(out) >= 400:
                break
        return outs, out

    def variables(self):
        """Initial choice per line: (route, exit)."""
        choice = {}
        for sid in sorted(self.by, key=_id_key):
            outs, combos = self.combos(sid)
            if not outs:
                continue
            first = combos[0] if combos else [("chan", "right")] * len(outs)
            for e, rp in zip(outs, first):
                choice[e["id"]] = list(rp)
        return choice

    # -- geometry -----------------------------------------------------------------

    def layout(self, choice, gap_order, chan_order):
        """Compute columns, rows and every line for one set of choices. Returns a dict."""
        by, rank, row_of = self.by, self.rank, self.row_of
        ncols, nrows = self.ncols, len(self.rows)
        fixed = {}      # gap -> uses the x7 position (a diamond tip line)
        free = {}       # gap -> [edge ids] with a free track
        chans = {}      # channel -> [edge ids]
        need = {}       # edge -> list of ("gap", j) / ("chan", c)
        for e in self.edges:
            eid = e["id"]
            route, port = choice[eid]
            s, t = e["from"], e["to"]
            cs, ct, rt = rank[s], rank[t], row_of[t]
            n = []
            if route in ("jog", "chan", "outer_top"):
                if port in ("top", "bottom"):
                    fixed[cs] = True
                else:
                    n.append(("gap", cs))
            if route == "chan":
                n.append(("chan", rt))
            if route == "outer_top":
                n.append(("chan", 0))
            if route == "outer_bottom":
                n.append(("chan", nrows))
                n.append(("gap", ct - 1))
                if self.by[s].get("kind") == "decision":
                    fixed[cs] = True
            for kind, k in n:
                (free if kind == "gap" else chans).setdefault(k, []).append(eid)
            need[eid] = n
        ymid = {sid: self.row_of[sid] for sid in by}

        def gap_key(eid, j):
            # Lines going up: the one that starts higher runs on the left; lines going down: on the right.
            e = self.edge_by[eid]
            s_, t_ = e["from"], e["to"]
            if rank[s_] != j:            # a line coming round the outside enters its target last
                return (2, 0, eid)
            up = ymid[t_] < ymid[s_]
            return (0 if up else 1, ymid[s_] if up else -ymid[s_], eid)
        for k, lst in free.items():
            want = gap_order.get(k)
            if want and sorted(want) == sorted(lst):
                free[k] = list(want)
            else:
                free[k] = sorted(lst, key=lambda eid: gap_key(eid, k))
        for k, lst in chans.items():
            want = chan_order.get(k)
            if want and sorted(want) == sorted(lst):
                chans[k] = list(want)
            else:
                chans[k] = sorted(lst)
        diam = {rank[s] for s in by if by[s].get("kind") == "decision"}
        gw = {}
        base = {}
        for j in range(-1, ncols):
            b = 2 * DIA + 9 if (fixed.get(j) or j in diam) else SPACE
            nfree = len(free.get(j, []))
            w = b + SPACE * nfree if nfree else (b + 9 if fixed.get(j) or j in diam else 0)
            base[j] = b
            gw[j] = max(w, 28 if 0 <= j < ncols - 1 else (12 if j == -1 else 8)) + self.extra_gap.get(j, 0)
        lane_w = self.lane_w
        node_w = int(min(150, (WIDE - lane_w - sum(gw.values())) / float(ncols)))
        row_nodes = {}
        for st in self.m["steps"]:
            r = row_of[st["id"]]
            row_nodes[r] = max(row_nodes.get(r, NODE_H), flow_node_height(st, node_w))
        nh = {sid: row_nodes[row_of[sid]] for sid in by}

        def colx(c):
            return lane_w + sum(gw[j] for j in range(-1, c)) + c * node_w

        def gap_left(j):
            return colx(j) + node_w if j >= 0 else lane_w

        def track_x(j, eid):
            return gap_left(j) + base[j] + SPACE * free[j].index(eid)

        # how far a line of tags under each node may reach: into the gap, short of the next node of the row
        reach = {}
        for sid in by:
            nxt = [colx(rank[o]) for o in by if row_of[o] == row_of[sid] and rank[o] > rank[sid]]
            reach[sid] = (colx(rank[sid]) + node_w if sid in self.no_pack else
                          mark_reach(colx(rank[sid]), node_w, min(nxt) if nxt else colx(ncols) + 6))
            if sid in self.column_ports:
                reach[sid] = min(reach[sid], colx(rank[sid]) + node_w - 21)

        # vertical geometry
        row_h = {}
        for r in range(nrows):
            nm = max([marks_height(self.marks[sid], node_w, reach[sid] - colx(rank[sid]) + self.mark_shift.get(sid, 0))
                      for sid in by if row_of[sid] == r] + [0])
            row_h[r] = row_nodes.get(r, NODE_H) + nm
        ch_h = {}
        for c in range(nrows + 1):
            n = len(chans.get(c, []))
            if n and c == nrows:   # under the last row: no order number below to keep clear of
                ch_h[c] = 8 + SPACE * (n - 1) + 6 + self.extra.get(c, 0)
            else:
                ch_h[c] = (CH_PAD + SPACE * n if n else (10 if 0 < c < nrows else 6)) + self.extra.get(c, 0)
        y = 4
        chan_top, row_y = {}, {}
        for r in range(nrows + 1):
            chan_top[r] = y
            y += ch_h[r]
            if r == nrows:
                break
            row_y[r] = y
            y += row_h[r]
        total = y + 4

        def chan_y(c, eid):
            k = chans[c].index(eid)
            if c == nrows:
                return chan_top[c] + 8 + SPACE * k
            return chan_top[c] + ch_h[c] - CH_PAD - SPACE * k

        pos = {sid: (colx(rank[sid]), row_y[row_of[sid]]) for sid in by}
        mid = {sid: pos[sid][1] + nh[sid] / 2.0 for sid in by}
        # entry offsets on the left side and on the top
        left_in, top_in = {}, {}
        for e in self.edges:
            route = choice[e["id"]][0]
            if route in ("straight", "jog", "outer_bottom"):
                left_in.setdefault(e["to"], []).append(e)
            elif route in ("chan", "outer_top"):
                top_in.setdefault(e["to"], []).append(e)
        entry = {}
        for t, es in left_in.items():
            es = sorted(es, key=lambda x: (x["id"] not in self.main, mid[x["from"]]))
            entry[es[0]["id"]] = 0
            rest = es[1:]
            ups = sorted([x for x in rest if mid[x["from"]] < mid[t]], key=lambda x: -mid[x["from"]])
            downs = sorted([x for x in rest if mid[x["from"]] >= mid[t]], key=lambda x: mid[x["from"]])
            for i, x in enumerate(ups):
                entry[x["id"]] = -SPACE * (i + 1)
            for i, x in enumerate(downs):
                entry[x["id"]] = SPACE * (i + 1)
        for t, es in top_in.items():
            es = sorted(es, key=lambda x: -rank[x["from"]])
            for i, x in enumerate(es):
                entry[x["id"]] = 14 + SPACE * i
        paths = {}
        for e in self.edges:
            eid = e["id"]
            route, port = choice[eid]
            s, t = e["from"], e["to"]
            (sx, sy), (tx, ty) = pos[s], pos[t]
            dec = by[s].get("kind") == "decision"
            x7 = sx + node_w + DIA
            right = sx + node_w + (2 * DIA if dec else 0)
            sm, tm = mid[s], mid[t]
            if port == "right":
                p0 = (right, sm)
            elif port == "right_up":
                p0 = (right, sm - SPACE)
            elif port == "right_down":
                p0 = (right, sm + SPACE)
            elif port == "top":
                p0 = (x7, sm - DIA)
            elif port == "bottom":
                p0 = (x7, sm + DIA) if dec else (sx + node_w - 14, sy + nh[s] + marks_height(self.marks[s], node_w, reach[s] - sx + self.mark_shift.get(s, 0)))
            else:
                p0 = None
            if route == "straight":
                pts = [(right, sm), (tx, tm)]
            elif route == "col":
                xc = sx + node_w - 14

                def under(sid, y0):
                    # the line leaves (or reaches) the box itself unless a mark under it is in the way
                    mx = pos[sid][0] - self.mark_shift.get(sid, 0)
                    boxes = mark_boxes(self.marks[sid], mx, y0 + nh[sid], node_w, reach[sid])
                    if any(b[3][0] + b[3][2] + 6 > xc for b in boxes):
                        return y0 + nh[sid] + marks_height(self.marks[sid], node_w, reach[sid] - mx)
                    return y0 + nh[sid]
                if row_of[t] > row_of[s]:
                    pts = [(xc, under(s, sy)), (xc, ty)]
                else:
                    pts = [(xc, sy), (xc, under(t, ty))]
            elif route == "jog":
                ey = tm + entry.get(eid, 0)
                xg = x7 if port in ("top", "bottom") else track_x(rank[s], eid)
                pts = [p0, (xg, p0[1]), (xg, ey), (tx, ey)]
            elif route in ("chan", "outer_top"):
                c = row_of[t] if route == "chan" else 0
                yc = chan_y(c, eid)
                xg = x7 if port in ("top", "bottom") else track_x(rank[s], eid)
                xe = tx + entry.get(eid, 14)
                pts = [p0, (xg, p0[1]), (xg, yc), (xe, yc), (xe, ty)]
            else:  # outer_bottom
                yb = chan_y(nrows, eid)
                xg = track_x(rank[t] - 1, eid)
                ey = tm + entry.get(eid, 0)
                pts = [p0, (p0[0], yb), (xg, yb), (xg, ey), (tx, ey)]
            clean = []
            for p in pts:
                if not clean or clean[-1] != p:
                    clean.append(p)
            paths[eid] = clean
        nodes = {}
        for sid in by:
            x, yy = pos[sid]
            nodes[sid] = (x, yy, node_w, nh[sid])
        markboxes = []
        for sid in by:
            x, yy = pos[sid]
            for _, _, _, box in mark_boxes(self.marks[sid], x - self.mark_shift.get(sid, 0), yy + nh[sid], node_w,
                                           reach[sid]):
                markboxes.append((sid, box))
        for sid in self.m["chain"]:
            x, yy = pos[sid]
            markboxes.append((sid, num_box(x, yy)))
        diamonds = {}
        for sid in by:
            if by[sid].get("kind") == "decision":
                x, yy = pos[sid]
                diamonds[sid] = (x + node_w + DIA, mid[sid])
        return {"paths": paths, "nodes": nodes, "marks": markboxes, "pos": pos, "node_w": node_w, "node_h": nh,
                "total": total, "reach": reach,
                "chan_top": chan_top, "row_y": row_y, "row_h": row_h, "ch_h": ch_h, "colx": colx, "free": free,
                "chans": chans, "diamonds": diamonds, "width": colx(ncols)}

    def cost(self, g):
        segs = {eid: seg_list(p) for eid, p in g["paths"].items()}
        cross, close = line_conflicts(segs)
        hits = 0
        for eid, ss in segs.items():
            e = next(x for x in self.edges if x["id"] == eid)
            for sid, box in g["nodes"].items():
                for s in ss:
                    if rect_hit(s, box):
                        hits += 1
            for sid, box in g["marks"]:
                for s in ss:
                    if rect_hit(s, box, 0.0):
                        hits += 1
            for sid, (cx, cy) in g["diamonds"].items():
                if sid == e["from"]:
                    continue
                for s in ss:
                    if rect_hit(s, (cx - DIA, cy - DIA, 2 * DIA, 2 * DIA), 0.0):
                        hits += 1
        length = sum(abs(s[2] - s[0]) + abs(s[3] - s[1]) for ss in segs.values() for s in ss)
        over = max(0, g["width"] - WIDE)
        return 1000 * (len(cross) + hits) + 100 * len(close) + 10 * over + length / 1000.0 + g["total"] / 100.0

    def solve(self):
        choice = self.variables()
        gap_order, chan_order = {}, {}
        for _round in range(4):
            best = self._search(choice, gap_order, chan_order)
            choice, gap_order, chan_order = best
            g = self.layout(choice, gap_order, chan_order)
            labels, failed = self.place_labels(g)
            if not failed:
                break
            # make room near the start of the labels that did not fit, then route again
            for e in failed:
                rs = self.row_of[e["from"]]
                rt = self.row_of[e["to"]]
                c = rs if rt < rs else rs + 1
                if choice[e["id"]][0] == "outer_bottom":
                    c = len(self.rows)
                self.extra[c] = self.extra.get(c, 0) + int(LH) + 6
                if choice[e["id"]][0] == "straight":
                    j = self.rank[e["from"]]
                    self.extra_gap[j] = self.extra_gap.get(j, 0) + 24
        # Give back room made for labels in an earlier round when every label still fits without it.
        step = int(LH) + 6
        base_cost = self.cost(self.layout(choice, gap_order, chan_order))
        for store, unit in ((self.extra, step), (self.extra_gap, 24)):
            for k in sorted(store):
                while store[k] > 0:
                    store[k] -= unit
                    g = self.layout(choice, gap_order, chan_order)
                    c = self.cost(g)
                    if self.place_labels(g)[1] or c > base_cost + 1e-9:
                        store[k] += unit
                        break
                    base_cost = c
        # A tag that reaches into the gap must not lie under a line: such a step keeps its tags to its width.
        for _n in range(len(self.by)):
            g = self.layout(choice, gap_order, chan_order)
            segs = [s_ for p_ in g["paths"].values() for s_ in seg_list(p_)]
            bad = {sid for sid, box in g["marks"] if sid in g["nodes"] and sid not in self.no_pack
                   and box[0] + box[2] > g["nodes"][sid][0] + g["node_w"] + 0.5
                   and any(rect_hit(s_, box, 0.0) for s_ in segs)}
            if not bad:
                break
            for sid in sorted(bad, key=_id_key):
                if not self._shift_marks(sid, choice, gap_order, chan_order):
                    self.no_pack.add(sid)
        self.choice, self.gap_order, self.chan_order = choice, gap_order, chan_order
        self.geo = self.layout(choice, gap_order, chan_order)
        self.labels, self.failed = self.place_labels(self.geo)
        self.total = self.geo["total"]

    def _shift_marks(self, sid, choice, gap_order, chan_order):
        """Start the line of tags under sid left of the node, into the free gap on its left, so that the tags
        keep one line and end short of the line that blocks their right end. True when a shift is found that
        keeps every tag clear of every line, node and other tag and leaves the picture no taller."""
        def tags(g):
            nx, ny, _, nh_ = g["nodes"][sid]
            return [b for s_, b in g["marks"] if s_ == sid and b[1] >= ny + nh_ - 0.5]

        g0 = self.layout(choice, gap_order, chan_order)
        rows0 = len(set(round(b[1]) for b in tags(g0)))
        x = g0["nodes"][sid][0]
        rank = self.rank[sid]
        room = x - (g0["colx"](rank - 1) + g0["node_w"] if rank > 0 else self.lane_w) - 6
        for shift in range(4, int(room) + 1, 4):
            self.mark_shift[sid] = shift
            g = self.layout(choice, gap_order, chan_order)
            mine = tags(g)
            if len(set(round(b[1]) for b in mine)) > rows0:
                continue
            segs = [s_ for p_ in g["paths"].values() for s_ in seg_list(p_)]
            others = [b for k, b in g["nodes"].items() if k != sid] + [b for s_, b in g["marks"] if s_ != sid]
            if (g["total"] <= g0["total"] + 1e-9 and min(b[0] for b in mine) >= self.lane_w + 2
                    and not any(rect_hit(s_, (b[0] - 4, b[1], b[2] + 8, b[3]), 0.0) for s_ in segs for b in mine)
                    and not any(boxes_overlap(a, b) for a in others for b in mine)):
                return True
        self.mark_shift.pop(sid, None)
        return False

    def _search(self, choice, gap_order, chan_order):
        choice = {k: list(v) for k, v in choice.items()}
        gap_order = dict(gap_order)
        chan_order = dict(chan_order)
        best = self.cost(self.layout(choice, gap_order, chan_order))
        for _pass in range(6):
            improved = False
            # route and exit per step: try every assignment of the exits of one step at once
            for sid in sorted(self.by, key=_id_key):
                outs, alts = self.combos(sid)
                if len(alts) < 2:
                    continue
                for combo in alts:
                    trial = {k: list(v) for k, v in choice.items()}
                    for e, rp in zip(outs, combo):
                        trial[e["id"]] = list(rp)
                    c = self.cost(self.layout(trial, gap_order, chan_order))
                    if c < best - 1e-9:
                        best, choice, improved = c, trial, True
            g = self.layout(choice, gap_order, chan_order)
            for kind, store, cur in (("gap", gap_order, g["free"]), ("chan", chan_order, g["chans"])):
                for k in sorted(cur):
                    lst = cur[k]
                    if len(lst) < 2 or len(lst) > 5:
                        continue
                    for perm in itertools.permutations(lst):
                        trial = dict(store)
                        trial[k] = list(perm)
                        args = (choice, trial, chan_order) if kind == "gap" else (choice, gap_order, trial)
                        c = self.cost(self.layout(*args))
                        if c < best - 1e-9:
                            best, improved = c, True
                            store[k] = list(perm)
            if not improved:
                break
        return choice, gap_order, chan_order

    # -- labels ------------------------------------------------------------------

    def place_labels(self, g):
        """Each condition label goes next to its line, as near the line's start as it fits without touching a
        step, a mark, a line or another label."""
        node_w = g["node_w"]
        obstacles = [b for b in g["nodes"].values()] + [b for _, b in g["marks"]]
        for sid, (cx, cy) in g["diamonds"].items():
            obstacles.append((cx - DIA, cy - DIA, 2 * DIA, 2 * DIA))
        segs_of = {eid: seg_list(p) for eid, p in g["paths"].items()}
        placed = {}
        boxes = []
        failed = []
        lane_text = self.lane_boxes(g)
        for e in sorted(self.edges, key=lambda x: (x["id"] not in self.main, _id_key(x["id"]))):
            if not e.get("label"):
                continue
            own = segs_of[e["id"]]
            others = [s_ for eid, ss in segs_of.items() if eid != e["id"] for s_ in ss]
            shapes = []
            for width in (max(node_w * 2, 120), max(node_w * 1.5, 90), max(node_w - 6, 60)):
                ls = wrap(e["label"], width)
                if not shapes or ls != shapes[-1]:
                    shapes.append(ls)
            spot = None
            for seg in own:
                x1, y1, x2, y2 = seg
                n = int(max(abs(x2 - x1), abs(y2 - y1)) // 3) + 1
                for i in range(n + 1):
                    tpos = i / float(n) if n else 0
                    px, py = x1 + (x2 - x1) * tpos, y1 + (y2 - y1) * tpos
                    cands = []
                    for lines in shapes:
                        w = max(text_width(t) for t in lines)
                        h = len(lines) * LH
                        if y1 == y2:
                            cands += [(px + (0 if x2 > x1 else -w), py - LABEL_PAD - h, lines, w, h),
                                      (px + (0 if x2 > x1 else -w), py + LABEL_PAD, lines, w, h)]
                        else:
                            cands += [(px + LABEL_PAD + 2, py - (h if y2 < y1 else 0), lines, w, h),
                                      (px - LABEL_PAD - 2 - w, py - (h if y2 < y1 else 0), lines, w, h)]
                    for cx, cy, lines, w, h in cands:
                        box = (cx, cy, w, h)
                        if cx < 0 or cx + w > g["width"] or cy < 0 or cy + h > g["total"]:
                            continue
                        if any(boxes_overlap(box, b, 1) for b in obstacles + boxes + lane_text):
                            continue
                        if any(rect_hit(s_, (cx - 1, cy + 2, w + 2, h - 4), 0.0) for s_ in own):
                            continue
                        # keep clear of other lines, so the label reads as this line's
                        if any(rect_hit(s_, (cx - 5, cy - 3, w + 10, h + 6), 0.0) for s_ in others):
                            continue
                        spot = (cx, cy, lines, w, h)
                        break
                    if spot:
                        break
                if spot:
                    break
            if spot is None:
                failed.append(e)
                continue
            cx, cy, lines, w, h = spot
            placed[e["id"]] = ((cx, cy), lines)
            boxes.append((cx, cy, w, h))
        return placed, failed

    def lane_boxes(self, g):
        out = []
        for i, lid in enumerate(self.lane_ids):
            top, bot = self.lane_span(g, i)
            name = next((ln.get("label", "") for ln in self.lanes if ln["id"] == lid), "")
            lines = wrap(name, self.lane_w - 14, FS, True)
            out.append((8, top + (bot - top - len(lines) * LH) / 2.0, max([text_width(t, FS, True) for t in lines]
                                                                         + [0]), len(lines) * LH))
        return out

    def lane_span(self, g, i):
        firsts = [self.rows.index((lid, 0)) for lid in self.lane_ids]
        top = 0 if i == 0 else g["chan_top"][firsts[i]]
        if i + 1 < len(self.lane_ids):
            bot = g["chan_top"][firsts[i + 1]]
        else:
            last = len(self.rows) - 1
            bot = g["row_y"][last] + g["row_h"][last] + 6
        return top, bot

    # -- drawing ------------------------------------------------------------------

    def draw(self, ctx):
        g = self.geo
        f = Fig(g["width"])
        for i, lid in enumerate(self.lane_ids):
            top, bot = self.lane_span(g, i)
            if i % 2 == 0:
                f.band(0, top, g["width"], bot - top)
            name = next((ln.get("label", "") for ln in self.lanes if ln["id"] == lid), "")
            lines = wrap(name, self.lane_w - 14, FS, True)
            f.lines(8, top + (bot - top - len(lines) * LH) / 2.0, lines, "t", bold=True)
        for s in self.m["steps"]:
            x, y = g["pos"][s["id"]]
            sid = s["id"]
            draw_step(ctx, f, s, x, y, g["node_w"], g["node_h"][sid], service=True)
            draw_marks(ctx, f, x - self.mark_shift.get(s["id"], 0), y + g["node_h"][s["id"]], self.marks[s["id"]],
                       g["node_w"], g["reach"][s["id"]])
        for n, sid in enumerate(self.m["chain"], 1):
            x, y = g["pos"][sid]
            draw_num(f, x, y, n)
        for sid, (cx, cy) in g["diamonds"].items():
            ports = [g["paths"][e["id"]][0][0] for e in self.edges if e["from"] == sid]
            right = max(ports, default=0)
            if right >= cx:
                f.path([(cx - DIA, cy), (right, cy)])
        for e in self.edges:
            main = e["id"] in self.main
            dashed = self.dashed[e["id"]]
            cls = line_cls(main, dashed, dashed)
            path = list(g["paths"][e["id"]])
            self.connect_decisions(path, e)
            f.parts.append('<g data-edge="%s">' % attr(e["id"]))
            f.arrow(path, cls, head_cls(main and not dashed, dashed))
            if e["id"] in self.labels:
                (lx, ly), lines = self.labels[e["id"]]
                f.lines(lx, ly, lines, "t")
            f.parts.append("</g>")
        f.bottom = max(f.bottom, g["total"])
        return f

    def connect_decisions(self, path, edge):
        g = self.geo
        for sid, i, adjacent in ((edge["from"], 0, 1), (edge["to"], -1, -2)):
            if sid not in g["diamonds"]:
                continue
            x, y, w, h = g["nodes"][sid]
            px, py = path[i]
            center_x, center_y = x + w / 2, y + h / 2
            if i == 0 and px > x + w:
                if py != center_y:
                    path.insert(0, (px, center_y))
                continue
            if py == path[adjacent][1]:
                inset = decision_inset(w / 2, py - center_y, h / 2)
                path[i] = (x + inset if px <= x else x + w - inset, py)
            else:
                inset = decision_inset(h / 2, px - center_x, w / 2)
                path[i] = (px, y + inset if py <= center_y else y + h - inset)


NX = 96                 # lane names (narrow)
RAIL = 18               # the line's x inside a column
INDENT = 46             # branches sit this far right of the column they leave
VGAP = 20               # vertical gap that carries an arrow


def flow_narrow(ctx):
    """The service flow as a vertical flowchart for a phone. Returns (svg, fig)."""
    m = flow_model(ctx)
    f = vflow(ctx, m, step_marks(ctx, m), NARROW, NX)
    return f.svg(ctx.L["fig1"], "flow1 narrow", interactive=True), f


def vflow(ctx, m, marks, W, NX):
    """Vertical flowchart: the main chain down the left, branches indented under a diamond,
    lines back to steps drawn elsewhere as named arrows. NX: width of the lane names (0 for none)."""
    L = ctx.L
    NARROW = W
    by, edges, chain = m["by"], m["edges"], m["chain"]
    chains = m.get("chains") or [chain]
    later_heads = {c[0] for c in chains[1:] if c}
    lane_name = {ln["id"]: ln.get("label", "") for ln in m["lanes"]}
    f = Fig(W)
    drawn = {}
    out = {}
    for e in edges:
        out.setdefault(e["from"], []).append(e)
    chain_set = set(chain)
    service = bool(NX)

    def height(sid, x):
        return flow_node_height(by[sid], W - x) if service else NODE_H

    def inset(sid, x):
        if not service or by[sid].get("kind") != "decision":
            return 0
        half_width = (W - x) / 2
        return decision_inset(height(sid, x) / 2, RAIL - half_width, half_width)

    def arrow(edge, pts, main=False):
        dashed = edge_dashed(ctx, edge)
        warn = dashed and service
        if service:
            f.parts.append('<g data-edge="%s">' % attr(edge["id"]))
        f.arrow(pts, line_cls(main, dashed, warn), head_cls(main and not dashed, warn))
        if service:
            f.parts.append("</g>")

    def node(sid, x, y):
        s = by[sid]
        if NX:
            lines = wrap(lane_name.get(s.get("lane"), ""), NX - 12, FS, True)
            f.lines(0, y + NODE_PY, lines, "m", bold=True)
        h = height(sid, x)
        draw_step(ctx, f, s, x, y, NARROW - x, h, service=service)
        drawn[sid] = (x, y)
        yy = y + h
        if marks[sid]:
            yy = draw_marks(ctx, f, x + RAIL + 10, yy + 2, marks[sid], NARROW - x - RAIL - 10)
        if service and out.get(sid):
            f.path([(x + RAIL, y + h - inset(sid, x)), (x + RAIL, yy)], line_cls())
        return yy

    def goto(e, y, xline, ytop):
        """A line back to (or on to) a step drawn elsewhere: its condition, then the step's name."""
        tgt = by[e["to"]]
        up = e["to"] in drawn
        if e.get("label"):
            y = f.lines(xline + 10, y, wrap(e["label"], NARROW - xline - 10), "t")
        txt = (L["goto"] if up else L["goto_down"]).format(s=tgt.get("label", ""))
        lines = wrap(("\u2191 " if up else "\u2193 ") + txt, NARROW - xline - 12)
        mid = y + LH / 2.0
        arrow(e, [(xline, ytop), (xline, mid), (xline + 8, mid)])
        return f.lines(xline + 12, y, lines, "t", href=flow_href(ctx, tgt, service)), mid

    def junction(sid, x, bottom):
        rail = x + RAIL
        cy = bottom + 8 + DIA
        bus = rail + DIA + 10
        if not service and by[sid].get("kind") == "decision":
            f.path([(rail, bottom), (rail, cy - DIA)], line_cls())
            f.diamond(rail, cy)
            f.path([(rail + DIA, cy), (bus, cy)], line_cls())
            return cy, bus, cy + DIA
        f.path([(rail, bottom), (rail, cy), (bus, cy)], line_cls())
        return cy, bus, cy

    def follow(sid, x, bottom):
        """Everything that leaves a branch step, in its own column. A step with several ways out gets a
        diamond (or a fork) and its branches indented side by side on a bus, as on the main column, so that
        two branches never read as one after the other."""
        rail = x + RAIL
        outs = out.get(sid, [])
        if len(outs) > 1 or (outs and by[sid].get("kind") == "decision"):
            bus_top, bus, _ = junction(sid, x, bottom)
            yy = bus_top + DIA + 8
            for e in outs:
                bot, mid = branch(e, x + INDENT, yy, bus, bus_top)
                bus_top = mid
                yy = bot + 10
            return yy - 10
        for e in outs:
            if e["to"] in drawn or e["to"] in chain_set:
                bottom = goto(e, bottom + 6, rail, bottom)[0] + 4
                continue
            top = bottom + VGAP
            y = bottom + 4
            if e.get("label"):
                y = f.lines(rail + 8, y, wrap(e["label"], NARROW - rail - 10), "t")
                top = y + 6
            arrow(e, [(rail, bottom), (rail, top + inset(e["to"], x))])
            bottom = follow(e["to"], x, node(e["to"], x, top))
        return bottom

    def branch(e, x, y, bus, bus_top):
        """One branch off the main column. Returns (bottom, y where it leaves the bus)."""
        if e["to"] in drawn or e["to"] in chain_set or (service and W - x < 132):
            return goto(e, y, bus, bus_top)
        if e.get("label"):
            y = f.lines(bus + 10, y, wrap(e["label"], NARROW - bus - 10), "t") + 4
        mid = y + height(e["to"], x) / 2
        arrow(e, [(bus, bus_top), (bus, mid), (x, mid)])
        return follow(e["to"], x, node(e["to"], x, y)), mid

    x0 = NX
    # Picture 1 numbers its normal path; the task flowcharts do not.
    numbered = bool(NX)
    y = 2 + (NUM_R if numbered else 0)
    for i, sid in enumerate(chain):
        if sid in later_heads:  # the normal path of another role that starts on its own
            y += 2 * VGAP
        bottom = node(sid, x0, y)
        if numbered:
            draw_num(f, x0, y, i + 1)
        rail = x0 + RAIL
        nxt = chain[i + 1] if i + 1 < len(chain) else None
        main_e = next((e for e in out.get(sid, []) if e["to"] == nxt and e["id"] in m["main"]), None)
        others = [e for e in out.get(sid, []) if e is not main_e]
        start = bottom
        y = bottom
        if others:
            bus_top, bus, start = junction(sid, x0, bottom)
            yy = bus_top + DIA + 8
            for e in others:
                bot, bus_top = branch(e, x0 + INDENT, yy, bus, bus_top)
                yy = bot + 10
            y = yy - 10
        if main_e is None:
            continue
        top = y + VGAP
        if main_e.get("label"):
            lines = wrap(main_e["label"], NARROW - rail - 10)
            f.lines(rail + 8, y + 6, lines, "t")
            top = y + 6 + len(lines) * LH + 8
        arrow(main_e, [(rail, start), (rail, top + inset(nxt, x0))], main=True)
        y = top
    # a step is unreached only when no start (the head of any normal path, or any start step) leads to it
    reach = [c[0] for c in chains if c] + [s["id"] for s in m["steps"] if s.get("kind") == "start"]
    reached = set()
    while reach:
        sid = reach.pop()
        if sid not in reached:
            reached.add(sid)
            reach += [e["to"] for e in out.get(sid, [])]
    later = [s for s in m["steps"] if s["id"] not in drawn and s["id"] in reached]
    if later:
        y += 2
        for s in later:
            if s["id"] not in drawn:
                bottom = node(s["id"], x0, y)
                y = (follow(s["id"], x0, bottom) if service else bottom) + 10
    rest = [s for s in m["steps"] if s["id"] not in drawn]
    if rest:
        y = f.text(0, y + 12, L["unreached_any"] if len(chains) > 1 else L["unreached"], "m") + 4
        for s in rest:
            if s["id"] not in drawn:
                bottom = node(s["id"], x0, y)
                y = (follow(s["id"], x0, bottom) if service else bottom) + 10
    return f


# ---------------------------------------------------------------------------
# Picture 2: the four components
# ---------------------------------------------------------------------------

ITEM_PY = 7


def item_is_handoff(it):
    return any(r.startswith("HAND-") for r in it.get("refs") or [])


def draw_item(ctx, f, it, x, y, w):
    """One component item. Returns the bottom y. What is not settled is orange and names what settles it:
    a question, an assumption or a proposal, each linked to its card."""
    L = ctx.L
    st = it.get("status")
    store = it.get("kind") == "store"
    lines = wrap(it.get("label", ""), w - 16)
    marks = []
    if st in ("open", "not_specified", "proposed"):
        kinds = ("proposal",) if st == "proposed" else ("question", "hypothesis")
        for _, long_, href in ctx.marks_for(it.get("refs"), kinds):
            if st == "not_specified":
                long_ = "%s, %s" % (L["not_specified"], long_)
            marks.append((wrap(long_, w - 16), href))
    top_pad = 8 if store else 0
    h = 2 * ITEM_PY + (len(lines) + sum(len(m[0]) for m in marks)) * LH + top_pad
    cls = "warn" if marks else ""
    if store:
        f.cylinder(x, y, w, h, cls)
    else:
        f.rect(x, y, w, h, cls)
    ty = f.lines(x + 8, y + ITEM_PY + top_pad, lines, "t")
    for ml, href in marks:
        ty = f.lines(x + 8, ty, ml, "w", href=href)
    return y + h


def zone_items(ctx, part):
    return list((ctx.pic.get("structure") or {}).get(part) or [])


def draw_zone(ctx, f, part, x, y, w):
    """A component as a band with its items. Returns the bottom y."""
    L = ctx.L
    items = zone_items(ctx, part)
    parts_y = []
    yy = f.text(x + 10, y + 8, L["zone"][part], "t", bold=True)
    yy = f.lines(x + 10, yy, wrap(L["zone_sub"][part], w - 20), "m") + 6
    main = [it for it in items if not (part == "design" and item_is_handoff(it))]
    hand = [it for it in items if part == "design" and item_is_handoff(it)]
    for it in main:
        yy = draw_item(ctx, f, it, x + 10, yy, w - 20) + 8
    if hand:
        yy = f.lines(x + 10, yy + 2, wrap(L["handoff_zone"], w - 20), "t", bold=True) + 4
        for it in hand:
            yy = draw_item(ctx, f, it, x + 10, yy, w - 20) + 8
    if not items:
        yy = f.lines(x + 10, yy, wrap(L["not_specified"], w - 20), "m") + 8
    parts_y.append(yy)
    return yy + 2


def relation_rows(ctx, f, cx, y):
    """Relations as rows: an arrow from one component's column to another's, its name above it."""
    rels = (ctx.pic.get("structure") or {}).get("relations") or []
    for rel in rels:
        a, b = cx.get(rel.get("from")), cx.get(rel.get("to"))
        if a is None or b is None or a == b:
            continue
        lo, hi = min(a, b), max(a, b)
        lab = wrap(rel.get("label", ""), max(hi - lo - 16, 120))
        mid = (lo + hi) / 2.0
        y = f.lines(mid, y, lab, "t", anchor="middle")
        f.arrow([(a, y + 6), (b, y + 6)], line_cls(), head_cls())
        y += 18
    return y


def structure_wide(ctx):
    gap = 20
    zw = (WIDE - 3 * gap) / 4.0
    f = Fig(WIDE)
    # Bands first: their height is known after the items are laid out, so draw items into a scratch figure.
    bottoms = []
    for i, part in enumerate(STRUCTURE_PARTS):
        g = Fig(WIDE)
        bottoms.append(draw_zone(ctx, g, part, i * (zw + gap), 0, zw))
    h = max(bottoms)
    for i, part in enumerate(STRUCTURE_PARTS):
        f.band(i * (zw + gap) + .5, .5, zw - 1, h)
        draw_zone(ctx, f, part, i * (zw + gap), 0, zw)
    return f.svg(ctx.L["structure_views"][1], "struct wide", height=h), f


def structure_narrow(ctx):
    f = Fig(NARROW)
    y = 0
    for part in STRUCTURE_PARTS:
        g = Fig(NARROW)
        h = draw_zone(ctx, g, part, 0, 0, NARROW)
        f.band(.5, y + .5, NARROW - 1, h)
        draw_zone(ctx, f, part, 0, y, NARROW)
        y += h + 12
    return f.svg(ctx.L["structure_views"][1], "struct narrow"), f


def structure_relations(ctx, wide):
    L = ctx.L
    width, mode = (WIDE, "wide") if wide else (NARROW, "narrow")
    f = Fig(width)
    y = f.text(10, 8, L["relations"], "t", bold=True) + 6
    if wide:
        gap = 20
        zw = (width - 3 * gap) / 4.0
        cx = {part: i * (zw + gap) + zw / 2.0 for i, part in enumerate(STRUCTURE_PARTS)}
        for part, x in cx.items():
            f.text(x, y, L["zone"][part], "m", anchor="middle")
        y = relation_rows(ctx, f, cx, y + LH + 4)
    else:
        left, right = 10, NARROW - 10
        for rel in (ctx.pic.get("structure") or {}).get("relations") or []:
            a = L["zone"].get(rel.get("from"), "")
            b = L["zone"].get(rel.get("to"), "")
            wa = text_width(a, FS, True)
            f.text(left, y, a, "t", bold=True)
            f.text(right, y, b, "t", bold=True, anchor="end")
            wb = text_width(b, FS, True)
            f.arrow([(left + wa + 8, y + LH / 2.0), (right - wb - 8, y + LH / 2.0)], line_cls(), head_cls())
            y = f.lines(left, y + LH, wrap(rel.get("label", ""), right - left), "m") + 10
    f.band(.5, .5, width - 1, y, cls="structure-relations")
    return f.svg(L["relations"], "struct " + mode, height=y), f


# ---------------------------------------------------------------------------
# Picture 3: where information goes
# ---------------------------------------------------------------------------


def endpoint(ctx, eid):
    """(label, kind) of a data movement end: role, store, item or outside channel."""
    o = ctx.get(eid)
    if eid.startswith("LANE-"):
        return o.get("label", ""), "role"
    if eid.startswith("CH-"):
        return o.get("label", ""), "channel"
    return o.get("label", ""), "store" if o.get("kind") == "store" else "item"


def store_retention(ctx, eid):
    """Retention of a store, shown once under it: (lines of (text, cls, href))."""
    o = ctx.get(eid)
    if not eid.startswith("PART-") or o.get("kind") != "store":
        return []
    ret = o.get("retention") or {}
    if not ret:
        return []
    if ret.get("text") == "undecided":
        ms = ctx.marks_for(ret.get("refs"), ("question",))
        if ms:
            return [("%s (%s)" % (ctx.L["kept_undecided"], ms[0][1]), "w", ms[0][2])]
        return [(ctx.L["kept_undecided"], "m", None)]
    return [(ctx.L["kept"].format(r=ret.get("text", "")), "m", None)]


def item_wait_marks(ctx, eid):
    """Orange words under a participant that is itself not settled (a list nobody has put in the service yet)."""
    o = ctx.get(eid)
    if not eid.startswith("PART-") or o.get("status") not in ("open", "not_specified", "proposed"):
        return []
    kinds = ("proposal",) if o.get("status") == "proposed" else ("question", "hypothesis")
    return [(long_, "w", href) for _, long_, href in ctx.marks_for(o.get("refs"), kinds)]


def move_dashed(ctx, mv):
    return any(r.startswith(("OPEN-", "HYP-")) or ctx.is_proposal(r) for r in mv.get("refs") or [])


def move_marks(ctx, mv):
    return [(long_, "w", href) for _, long_, href in ctx.marks_for(mv.get("refs"))]


def draw_endpoint(ctx, f, eid, x, y, w):
    """Header of a participant, with the retention of a store and what a participant waits on.
    Returns the bottom y."""
    label, kind = endpoint(ctx, eid)
    lines = wrap(label, w - 16, FS, kind == "role")
    h = 2 * ITEM_PY + len(lines) * LH
    cx = x + w / 2.0
    if kind == "role":
        yb = f.lines(cx, y + ITEM_PY, lines, "t", bold=True, anchor="middle") + ITEM_PY
    elif kind == "channel":
        y2 = f.lines(cx, y, wrap(ctx.L["channel"], w - 8), "m", anchor="middle")
        yb = f.lines(cx, y2, lines, "t", bold=True, anchor="middle") + ITEM_PY
    elif kind == "store":
        h += 8
        f.cylinder(x + 6, y, w - 12, h)
        f.lines(cx, y + ITEM_PY + 8, lines, "t", anchor="middle")
        yb = y + h
    else:
        o = ctx.get(eid)
        f.rect(x + 6, y, w - 12, h, "warn" if o.get("status") in ("open", "not_specified", "proposed") else "")
        f.lines(cx, y + ITEM_PY, lines, "t", anchor="middle")
        yb = y + h
    yb += 2
    for text, cls, href in store_retention(ctx, eid) + item_wait_marks(ctx, eid):
        yb = f.lines(cx, yb, wrap(text, w - 8), cls, anchor="middle", href=href)
    return yb


def data_parties(ctx):
    order = []
    for mv in ctx.pic.get("data_flows") or []:
        for k in ("from", "to"):
            if mv.get(k) and mv[k] not in order:
                order.append(mv[k])
    return order


def data_wide(ctx):
    L = ctx.L
    parties = data_parties(ctx)
    moves = ctx.pic.get("data_flows") or []
    n = max(len(parties), 1)
    cw = WIDE / float(n)
    f = Fig(WIDE)
    head_b = 0
    for i, pid in enumerate(parties):
        head_b = max(head_b, draw_endpoint(ctx, f, pid, i * cw, 0, cw))
    cx = {pid: i * cw + cw / 2.0 for i, pid in enumerate(parties)}
    y = head_b + 14
    blocked = {pid: [] for pid in parties}   # y ranges where a guide must stop for text
    for mv in moves:
        a, b = cx.get(mv.get("from")), cx.get(mv.get("to"))
        if a is None or b is None:
            continue
        lo, hi = min(a, b), max(a, b)
        width = max(hi - lo - 16, cw - 24)
        lab = wrap(mv.get("label", ""), width)
        y0 = y
        mid = (lo + hi) / 2.0
        y = f.lines(mid, y, lab, "t", anchor="middle")
        ly = y + 6
        dashed = move_dashed(ctx, mv)
        if a == b:
            f.arrow([(a, ly), (a + 24, ly), (a + 24, ly + 10), (a + 6, ly + 10)], line_cls(dashed=dashed), head_cls())
            ly += 10
        else:
            f.arrow([(a, ly), (b, ly)], line_cls(dashed=dashed), head_cls())
        y = ly + 6
        words = list(lab)
        for text, cls, href in move_marks(ctx, mv):
            ml = wrap(text, width)
            words += ml
            y = f.lines(mid, y, ml, cls, anchor="middle", href=href)
        # guides stop where this row's words are
        tl = mid - max(text_width(t) for t in words) / 2.0 - 4
        tr = mid + max(text_width(t) for t in words) / 2.0 + 4
        for pid, x in cx.items():
            if tl <= x <= tr:
                blocked[pid].append((y0 - 2, ly - 3))
                blocked[pid].append((ly + 3, y + 2))
        y += 12
    for pid, x in cx.items():
        cur = head_b + 4
        for a, b in sorted(blocked[pid]):
            if a > cur:
                f.path([(x, cur), (x, a)], "gd")
            cur = max(cur, b)
        if y - 6 > cur:
            f.path([(x, cur), (x, y - 6)], "gd")
    return f.svg(L["fig3"], "data wide"), f


def data_narrow(ctx):
    L = ctx.L
    f = Fig(NARROW)
    y = 0
    shown = set()
    for mv in ctx.pic.get("data_flows") or []:
        y = mini_party(ctx, f, mv.get("from", ""), 0, y, shown)
        top = y + 2
        lab = wrap(mv.get("label", ""), NARROW - 30)
        yy = f.lines(24, top + 4, lab, "t")
        for text, cls, href in move_marks(ctx, mv):
            yy = f.lines(24, yy, wrap(text, NARROW - 30), cls, href=href)
        f.arrow([(10, top), (10, yy + 4)], line_cls(dashed=move_dashed(ctx, mv)), head_cls())
        y = mini_party(ctx, f, mv.get("to", ""), 0, yy + 6, shown) + 18
    return f.svg(L["fig3"], "data narrow"), f


def mini_party(ctx, f, eid, x, y, shown):
    """A participant in the narrow picture. A store's retention and what an item waits on are printed the first
    time it appears."""
    label, kind = endpoint(ctx, eid)
    first = eid not in shown
    shown.add(eid)
    if kind == "role":
        return f.lines(x, y, wrap(label, NARROW, FS, True), "t", bold=True)
    if kind == "channel":
        return f.lines(x, y, wrap("%s: %s" % (ctx.L["channel"], label), NARROW), "t")
    lines = wrap(label, NARROW * 0.6 - 16)
    h = 2 * ITEM_PY + len(lines) * LH + (8 if kind == "store" else 0)
    o = ctx.get(eid)
    if kind == "store":
        f.cylinder(x, y, NARROW * 0.6, h)
        f.lines(x + 8, y + ITEM_PY + 8, lines, "t")
    else:
        f.rect(x, y, NARROW * 0.6, h, "warn" if o.get("status") in ("open", "not_specified", "proposed") else "")
        f.lines(x + 8, y + ITEM_PY, lines, "t")
    y += h
    if first:
        for text, cls, href in store_retention(ctx, eid) + item_wait_marks(ctx, eid):
            y = f.lines(x, y + 2, wrap(text, NARROW), cls, href=href)
    return y


# ---------------------------------------------------------------------------
# Picture 4: intent, rule, experience
# ---------------------------------------------------------------------------

# Picture 4 shows three kinds of line: differs from the intent, not decided (a blank, or an assumption or proposal
# still to check) and matches. Lines are sorted in that order; inside a kind the contract order is kept.
ALIGN_KIND = {"conflict": "conflict", "blank": "blank", "unverified": "blank", "aligned": "aligned"}
KIND_ORDER = ("conflict", "blank", "aligned")
ALIGN_ORDER = {"conflict": 0, "blank": 1, "unverified": 1, "aligned": 2}


def align_kind(al):
    return ALIGN_KIND.get(al, "blank")


def intent_lines(ctx):
    links = list(ctx.pic.get("intent_links") or [])
    return sorted(links, key=lambda ln: ALIGN_ORDER.get(ln.get("alignment"), 1))


def intent_counts(ctx):
    n = {k: 0 for k in KIND_ORDER}
    for ln in ctx.pic.get("intent_links") or []:
        n[align_kind(ln.get("alignment"))] += 1
    return n


def intent_marks(ctx, ln):
    L = ctx.L
    al = ln.get("alignment")
    kind = align_kind(al)
    word = L["al_" + kind]
    refs = list(ln.get("refs") or []) + list((ln.get("rule") or {}).get("refs") or [])
    new = [(L["new_tag"], "intent-new", "#round-new")] \
        if set(refs) & set(ctx.new_decisions()) else []
    if kind == "aligned":
        return [(word, "intent-status", None)] + new
    marks = ctx.marks_for(refs)
    # the kind word links to the first card that settles the line
    out = [(word, "intent-status", marks[0][2] if marks else None)]
    for _, long_, href in marks:
        out.append((long_, "intent-reference", href))
    return out + new


def risk_icon(f, x, y):
    """A filled triangle in front of the words 'differs from the intent'."""
    f.parts.append('<path class="tri" d="M%g %g L%g %g L%g %g Z"/>' % (x, y + 14, x + 6, y + 3, x + 12, y + 14))
    f.boxes.append(("tri", x, y + 3, 12, 11))


def intent_bar(ctx, W):
    """Bar over picture 4: the number of lines of each kind, as segments and words. Returns (svg, fig)."""
    L = ctx.L
    n = intent_counts(ctx)
    total = sum(n.values()) or 1
    f = Fig(W)
    x = 0.0
    cls = {"conflict": "seg risk", "blank": "seg warn", "aligned": "seg ok"}
    for k in KIND_ORDER:
        if not n[k]:
            continue
        w = W * n[k] / float(total)
        f.parts.append('<rect class="%s" x="%g" y="0" width="%g" height="12"/>' % (cls[k], x, max(w - 2, 1)))
        f.boxes.append(("seg", x, 0, w, 12))
        x += w
    x, y = 0, 18
    for k in KIND_ORDER:
        text = L["bar_item"].format(w=L["al_" + k], n=n[k])
        w = text_width(text, FS, True) + 18 + (16 if k == "conflict" else 0)
        if x and x + w > W:
            x, y = 0, y + LH + 2
        f.parts.append('<rect class="%s" x="%g" y="%g" width="12" height="12"/>' % (cls[k], x, y + 3))
        tx = x + 18
        if k == "conflict":
            risk_icon(f, tx, y)
            tx += 16
        f.text(tx, y, text, {"conflict": "r", "blank": "t", "aligned": "t"}[k], bold=True)
        x += w + 18
    return f.svg(L["fig4"], "bar " + ("wide" if W == WIDE else "narrow"), y + LH), f


def exp_observed(ctx, ln):
    """Notes of the valid observations of an intent line's experience (compare_build.py), in record order. Empty
    without observations."""
    if not ctx.build:
        return []
    refs = set((ln.get("experience") or {}).get("refs") or [])
    valid = set(ctx.build["valid"])
    out = []
    for o in ctx.walk.get("observations") or []:
        ch = o.get("check") or {}
        if o.get("id") not in valid:
            continue
        if (ch.get("kind") == "experience" and ch.get("line") == ln.get("id")) or \
                (ch.get("kind") == "prediction" and ch.get("prediction") in refs):
            out.append(o.get("note", ""))
    return out


def intent_experience(ctx, ln):
    label = esc((ln.get("experience") or {}).get("label", ""))
    if not ctx.build:
        return label
    T = render_build.TEXT[ctx.lang]
    notes = exp_observed(ctx, ln)
    parts = []
    if notes:
        parts.append(f'<strong>{esc(T["obs_tag"])}</strong>')
        parts.extend(f'<p>{esc(render_build.no_ids(note))}</p>' for note in notes)
    parts.append(f'<strong>{esc(T["pred_tag"])}</strong><p>{label}</p>')
    return "".join(parts)


def intent_row(ctx, line):
    alignment = line.get("alignment") or "blank"
    kind = align_kind(alignment)
    marks = []
    for text, cls, href in intent_marks(ctx, line):
        icon = '<span aria-hidden="true">&#9651;</span> ' if kind == "conflict" and cls == "intent-status" else ""
        if href:
            marks.append(f'<a class="{cls}" href="{attr(href)}">{icon}{esc(text)}</a>')
        else:
            marks.append(f'<span class="{cls}">{icon}{esc(text)}</span>')
    values = [esc((line.get(key) or {}).get("label", "")) for key in ("intent", "rule")]
    values.append(intent_experience(ctx, line))
    comparison = "".join(f'<div><dt>{esc(ctx.L[key])}</dt><dd>{value}</dd></div>'
                         for key, value in zip(("col_intent", "col_rule", "col_exp"), values))
    note = f'<p class="intent-note">{esc(line["note"])}</p>' if line.get("note") else ""
    return (f'<article class="intent-row" data-alignment="{attr(alignment)}">'
            f'<p class="intent-marks">{" ".join(marks)}</p>'
            f'<dl class="intent-comparison">{comparison}</dl>{note}</article>')


# ---------------------------------------------------------------------------
# Task flowcharts (details)
# ---------------------------------------------------------------------------


def outgoing(task, allowed=None):
    out = {}
    for tr in task.get("transitions") or []:
        if allowed is not None and tr.get("id") not in allowed:
            continue
        out.setdefault(tr.get("from"), []).append(tr)
    return out


def shortest(task, a, targets, allowed=None):
    out = outgoing(task, allowed)
    prev = {a: None}
    queue = [a]
    while queue:
        cur = queue.pop(0)
        if cur in targets:
            path = [cur]
            while prev[path[-1]] is not None:
                path.append(prev[path[-1]])
            return list(reversed(path))
        for tr in out.get(cur, []):
            nxt = tr.get("to")
            if nxt not in prev:
                prev[nxt] = cur
                queue.append(nxt)
    return None


def spine_of(task, allowed=None):
    """States of the main path: start, the via states in order, then a done state, using only allowed steps.
    When the done state cannot be reached, as far as the path goes."""
    start = task.get("start")
    done = set(task.get("done") or [])
    states = {s.get("id"): s for s in task.get("states") or []}
    if start not in states:
        return [], False
    path = [start]
    for v in list(task.get("via") or []) + [None]:
        seg = shortest(task, path[-1], done if v is None else {v}, allowed)
        if seg is None:
            break
        path += seg[1:]
    else:
        if len(set(path)) == len(path):
            return path, True
    if not task.get("via"):
        seg = shortest(task, start, done, allowed)
        if seg:
            return seg, True
    if len(path) > 1 and len(set(path)) == len(path):
        return path, False
    best = [start]
    for s in task.get("states") or []:
        if s.get("kind") == "failure" or s.get("id") in done:
            continue
        seg = shortest(task, start, {s.get("id")}, allowed)
        if seg and len(seg) > len(best):
            best = seg
    return best, False


def permitted(ctx, tr, user_type):
    perm = (tr.get("permission") or {}).get("ref")
    if not perm:
        return True
    granted = ctx.get(perm).get("granted_to") or []
    actor = tr.get("actor")
    if actor == "user":
        return user_type in granted
    if actor and actor.startswith("UT-"):
        return actor in granted
    return True


def allowed_steps(ctx, task):
    out = set()
    for uc in task.get("user_conditions") or []:
        ut = ctx.get(uc).get("user_type")
        out |= {t.get("id") for t in task.get("transitions") or [] if permitted(ctx, t, ut)}
    return out


def tr_hyp_ids(ctx, tr):
    out = []
    for p in PARTS:
        ref = (tr.get(p) or {}).get("ref")
        for b in ctx.get(ref).get("basis") or [] if ref else []:
            if isinstance(b, str) and b.startswith(("HYP-", "OPEN-")) and b not in out:
                out.append(b)
                oi = ctx.get(b).get("open_item") if b.startswith("HYP-") else None
                if oi and oi not in out:
                    out.append(oi)
    return out


def task_model(ctx, task):
    """A task as the vertical flowchart's input: states are nodes, steps are labelled lines."""
    L = ctx.L
    allowed = allowed_steps(ctx, task)
    spine, _ = spine_of(task, allowed)
    done = set(task.get("done") or [])
    steps = []
    for st in task.get("states") or []:
        kind = st.get("kind")
        # A deliberate end (a rule stops the task) is drawn like every other end.
        planned_end = kind == "failure" and (st.get("end") or {}).get("reason")
        k = "start" if kind == "start" else ("end" if st.get("id") in done or planned_end else
                                              ("wait" if kind == "waiting" else "action"))
        label = st.get("name", "")
        if kind == "failure":
            label = "%s: %s" % (L["fail"], label)
        steps.append({"id": st.get("id"), "lane": None, "kind": k, "label": label, "refs": []})
    edges = []
    for tr in task.get("transitions") or []:
        who = ctx.actor_name(tr.get("actor"), task)
        edges.append({"id": tr.get("id"), "from": tr.get("from"), "to": tr.get("to"),
                      "kind": "branch", "label": "%s: %s" % (who, tr.get("action", "")),
                      "refs": []})
    main = set()
    for a, b in zip(spine, spine[1:]):
        e = next((e for e in edges if e["from"] == a and e["to"] == b and e["id"] in allowed), None)
        if e:
            e["kind"] = "main"
            main.add(e["id"])
    by = {s["id"]: s for s in steps}
    edges = [e for e in edges if e["from"] in by and e["to"] in by]
    marks = {s["id"]: [] for s in steps}
    seen = {s["id"]: set() for s in steps}

    def add_unit(sid, qid):
        for short, _, href in ctx.marks_for([qid], ("question",)):
            if href not in seen[sid]:
                seen[sid].add(href)
                u = next((x for x in ctx.units() if "#q%d" % x["n"] == href), None)
                marks[sid].append(("badge", {"text": short, "href": href,
                                             "kind": mark_kind(u["kind"]) if u else "choice"}))
    for st in task.get("states") or []:
        mis = (st.get("end") or {}).get("mismatch")
        if mis:
            add_unit(st["id"], mis)
    for tr in task.get("transitions") or []:
        if tr.get("to") not in marks:
            continue
        for q in tr_hyp_ids(ctx, tr):
            add_unit(tr["to"], q)
        if tr.get("id") not in allowed:
            marks[tr["to"]].append(("note", L["not_allowed"]))
    for xp in ctx.walk.get("predictions") or []:
        if xp.get("task") != task.get("id") or not xp.get("path"):
            continue
        last = ctx.get(xp["path"][-1]).get("to")
        if last in marks:
            mis = (xp.get("intent") or {}).get("mismatch")
            if mis:
                add_unit(last, mis)
    for sid in marks:
        marks[sid].sort(key=lambda x: (x[0] != "badge", x[1]["href"][1] if x[0] == "badge" else "",
                                       int(x[1]["href"][2:]) if x[0] == "badge" else 0))
    return {"steps": steps, "by": by, "edges": edges, "lanes": [], "chain": spine, "main": main}, marks


def task_flow(ctx, task, mode):
    m, marks = task_model(ctx, task)
    width = 334 if mode == "narrow" else 640
    f = vflow(ctx, m, marks, width, 0)
    return f.svg(ctx.L["task_flow"].format(t=task.get("name", "")), "task " + mode), f


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------

CSS = """
:root{--bg:#ffffff;--fg:#1f2937;--muted:#4b5563;--line:#1f2937;--band:#f2f3f5;--out:#f7f7f8;--guide:#d6d9de;
--warn:#c2410c;--risk:#b91c1c;color-scheme:light dark}
@media (prefers-color-scheme: dark){:root{--bg:#121417;--fg:#e5e7eb;--muted:#a7adb7;--line:#c9ced6;--band:#1c1f24;
--out:#181b1f;--guide:#3a3f47;--warn:#fb923c;--risk:#f87171}}
*{box-sizing:border-box}
html{background:var(--bg);color:var(--fg)}
body{margin:0;font:15px/1.55 system-ui,-apple-system,"Segoe UI","Apple SD Gothic Neo","Noto Sans KR",sans-serif;
 background:var(--bg);color:var(--fg);overflow-wrap:anywhere}
html[lang="ko"] body{word-break:keep-all}
main{max-width:1280px;margin:0 auto;padding:8px 20px 24px}
@media (max-width:600px){main{padding:12px 16px 24px}}
h1{font-size:22px;margin:0 0 2px}
h2{font-size:18px;margin:26px 0 4px;padding-top:10px;border-top:1px solid var(--line)}
h3{font-size:16px;margin:16px 0 4px}
p{margin:4px 0}
a{color:var(--fg)}
.m{color:var(--muted)}
.w{color:var(--warn)}
.leadrow{display:flex;flex-wrap:wrap;align-items:center;gap:4px 14px;margin:0 0 4px}
.lead{margin:0}
.facts{display:flex;flex-wrap:wrap;gap:6px;margin:0;padding:0;list-style:none}
.facts li{border:1px solid var(--line);border-radius:3px;padding:0 8px;font-size:14px}
.counts{font-size:14px;margin:2px 0}
nav.ov ol{list-style:none;margin:6px 0 0;padding:0;border-top:1px solid var(--guide)}
nav.ov li a{display:grid;grid-template-columns:15.5em 1fr auto;gap:12px;align-items:baseline;padding:1px 0;
 text-decoration:none;border-bottom:1px solid var(--guide)}
nav.ov li a:hover .ovs,nav.ov li a:focus .ovs{text-decoration:underline}
.ovn{font-weight:600;font-size:15px;line-height:1.35}.ovs{font-size:16px;line-height:1.35}.ovc{font-size:14px;color:var(--muted)}
nav.ov li.alert a{display:block;color:var(--risk);font-size:16px;line-height:1.35}
@media (max-width:600px){nav.ov li a{grid-template-columns:1fr;gap:0;padding:3px 0}}
.tri,svg .tri{fill:var(--risk)}
.sum{font-size:16px;line-height:1.4;margin:2px 0}
.agg{font-size:14px;margin:0 0 4px}
.agg .note{margin:0 0 0 12px;color:var(--muted)}
.iw{display:none}
@media (min-width:900px){.iw{display:inline}.in{display:none}}
.nb{display:inline-block;min-width:20px;height:20px;line-height:20px;border-radius:10px;background:var(--line);
 color:var(--bg);text-align:center;font-size:14px;font-weight:600;margin-right:4px}
.figsec h2{margin-top:8px;padding-top:4px}
.flow-detail{margin:14px 0 20px;padding:0 10px 8px;border:1px solid var(--guide);border-radius:3px}
.flow-detail>h3{margin-top:8px}
.flow-detail .tag{white-space:normal}
.note{font-size:14px;color:var(--muted);margin:0 0 6px}
.fig{display:block;max-width:100%;height:auto;margin:6px 0}
.fig.wide{display:none}.only-wide{display:none}
@media (min-width:900px){.fig.wide{display:block}.fig.narrow{display:none}.only-wide{display:block}.only-narrow{display:none}}
.chain{font-size:14px;margin:4px 0 6px}
svg text{font-size:13px;font-family:system-ui,-apple-system,"Segoe UI","Apple SD Gothic Neo","Noto Sans KR",sans-serif}
svg .t{fill:var(--fg)}svg .m{fill:var(--muted)}svg .w{fill:var(--warn)}
svg .band{fill:var(--band);stroke:none}
svg .bx{fill:var(--bg);stroke:var(--line);stroke-width:1;vector-effect:non-scaling-stroke}
svg .bx.out{fill:var(--out);stroke:var(--muted)}
svg .bx.warn,svg .bx.mark{stroke:var(--warn)}
svg .bx.mark.fill{fill:var(--warn)}svg .wf{fill:var(--bg)}svg .bx.mark.dash{stroke-dasharray:3 2}
svg circle.num{fill:var(--line);stroke:none}svg .nt{fill:var(--bg)}
svg .bx.risk{stroke:var(--risk);stroke-width:2}svg .r{fill:var(--risk)}
svg .ln.risk{stroke:var(--risk)}svg .ah.risk{fill:var(--risk)}
svg .seg.risk{fill:var(--risk)}svg .seg.warn{fill:var(--warn)}svg .seg.ok{fill:var(--guide)}
.qs h3.sub{grid-column:1/-1;margin:4px 0 0}
svg .bx.nofill{fill:none}
svg .ln{fill:none;stroke:var(--line);stroke-width:1;vector-effect:non-scaling-stroke}
svg .ln.main{stroke-width:2.5}
svg .ln.dash{stroke-dasharray:5 4}
svg .ln.warn{stroke:var(--warn)}
svg .ah{fill:var(--line);stroke:none}svg .ah.warn{fill:var(--warn)}
svg .gd{fill:none;stroke:var(--guide);stroke-width:1;vector-effect:non-scaling-stroke}
svg a:hover .bx,svg a:focus .bx{stroke-width:2}
svg a:hover text,svg a:focus text{text-decoration:underline}
.key{display:flex;flex-wrap:wrap;gap:2px 14px;font-size:14px;margin:2px 0 0;padding:0;list-style:none}
.key li{display:flex;align-items:center;gap:6px}
.key svg{flex:none}
.qs{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(380px,100%),1fr));gap:10px;margin:8px 0}
.q{border:1px solid var(--warn);border-radius:3px;padding:8px 12px}
.q h3{margin:0 0 4px;font-size:15px}
.tag{color:var(--warn);font-weight:600;border:1px solid var(--warn);border-radius:2px;padding:0 5px;margin-right:6px;
 white-space:nowrap;text-decoration:none}
.tagf{background:var(--warn);color:var(--bg)}.tagd{border-style:dashed}
.ql{list-style:none;margin:6px 0;padding:0;border-top:1px solid var(--guide)}
.ql li a{display:grid;grid-template-columns:10.5em 1fr minmax(0,17em);gap:10px;padding:2px 0;align-items:baseline;
 border-bottom:1px solid var(--guide);text-decoration:none}
.ql li a:hover .qt,.ql li a:focus .qt{text-decoration:underline}
.ql .tag{justify-self:start;max-width:100%;white-space:normal}.ql .qw{color:var(--muted);font-size:14px}
.first{color:var(--warn);font-size:14px;margin-right:6px}
@media (max-width:600px){.ql li a{grid-template-columns:1fr;gap:2px;padding:4px 0}}
details.cards>summary{font-size:16px}
details.more>summary{font-weight:400;font-size:14px;color:var(--muted)}
.q.r{border-color:var(--line)}
.tagn{color:var(--fg);border-color:var(--line)}
.nl{margin:4px 0;padding:0;list-style:none}.nl li{border-top:1px solid var(--guide);padding:4px 0}
pre.form{font:14px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace;white-space:pre-wrap;border:1px solid var(--line);
 border-radius:3px;padding:8px 10px;margin:6px 0;background:var(--out);color:var(--fg)}
.opts{margin:4px 0;padding:0;list-style:none}
.opts li{border-top:1px solid var(--guide);padding:4px 0}
.opts b{font-weight:600}
details{margin:6px 0}
summary{cursor:pointer;font-weight:600}
details.sec>summary{font-size:18px}
.card{border:1px solid var(--guide);border-radius:3px;padding:6px 10px;margin:6px 0}
.blocks{margin:4px 0;padding-left:0;list-style:none}
.blocks li{padding:2px 0}
.kind{display:inline-block;min-width:3.5em;color:var(--muted)}
table{border-collapse:collapse;width:100%;font-size:14px;margin:6px 0}
th,td{border:1px solid var(--guide);padding:3px 6px;text-align:left;vertical-align:top}
.tbl{overflow-x:auto;max-width:100%}
blockquote{margin:4px 0;padding:2px 10px;border-left:1px solid var(--line)}
.code{font:14px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--muted)}
:target{outline:1px solid var(--warn);outline-offset:2px}
footer{margin-top:24px;font-size:14px;color:var(--muted)}
@media print{details::details-content{content-visibility:visible;display:contents}.fig.wide{display:block!important}
 .fig.narrow{display:none!important}}
"""


class Page(object):
    def __init__(self, ctx):
        self.ctx = ctx
        self.out = []
        self.figs = []   # (place, mode, Fig)
        self.sections = {}   # section id -> {"summary": [...], "q": n, "c": n}
        self.figure_refs = {}

    def w(self, s):
        self.out.append(s)

    def fig(self, place, fn):
        for mode, f in (("narrow", fn[1]), ("wide", fn[0])):
            svg, fg = f(self.ctx)
            self.figs.append((place, mode, fg))
            self.w(svg)
        return fg


def key_glyph(kind):
    """Small picture for the reading key."""
    if kind == "pill":
        body = '<rect class="bx" x="1" y="3" width="30" height="14" rx="7"/>'
    elif kind == "rect":
        body = '<rect class="bx" x="1" y="3" width="30" height="14" rx="1"/>'
    elif kind == "out":
        body = '<rect class="bx out" x="1" y="3" width="30" height="14" rx="1"/>'
    elif kind == "diamond":
        body = '<path class="bx" d="M16 2 L24 10 L16 18 L8 10 Z"/>'
    elif kind == "cyl":
        body = ('<path class="bx" d="M6 5 A10 3 0 0 1 26 5 L26 15 A10 3 0 0 1 6 15 Z"/>'
                '<path class="bx nofill" d="M6 5 A10 3 0 0 0 26 5"/>')
    elif kind == "main":
        body = '<path class="ln main" d="M1 10 L31 10"/>'
    elif kind == "thin":
        body = '<path class="ln" d="M1 10 L31 10"/>'
    elif kind == "dash":
        body = '<path class="ln dash warn" d="M1 10 L31 10"/>'
    elif kind == "num":
        body = '<circle class="num" cx="16" cy="10" r="8"/><text class="nt" x="16" y="14.5" text-anchor="middle" ' \
               'font-weight="600">1</text>'
    elif kind == "plan":
        body = '<rect class="bx mark fill" x="1" y="3" width="30" height="14" rx="2"/>'
    elif kind == "choice":
        body = '<rect class="bx mark" x="1" y="3" width="30" height="14" rx="2"/>'
    elif kind == "check":
        body = '<rect class="bx mark dash" x="1" y="3" width="30" height="14" rx="2"/>'
    else:
        body = '<rect class="bx mark" x="1" y="3" width="30" height="14" rx="3"/>'
    return '<svg class="kg" width="32" height="20" viewBox="0 0 32 20" aria-hidden="true">%s</svg>' % body


def used_glyphs(figs):
    """The reading key lists only what the pictures it stands under actually draw."""
    parts = " ".join(" ".join(f.parts) for f in figs)
    kinds = {b[0] for f in figs for b in f.boxes}
    used = set()
    if "pill" in kinds:
        used.add("pill")
    if re.search(r'<rect class="bx"[^>]*rx="2"', parts):
        used.add("rect")
    if "bx out" in parts:
        used.add("out")
    if "diamond" in kinds:
        used.add("diamond")
    if "cyl" in kinds:
        used.add("cyl")
    if 'class="ln main"' in parts:
        used.add("main")
    if 'class="ln"' in parts:
        used.add("thin")
    if "ln dash" in parts:
        used.add("dash")
    if 'class="num"' in parts:
        used.add("num")
    if "bx mark fill" in parts:
        used.add("plan")
    if 'class="bx mark"' in parts:
        used.add("choice")
    if "bx mark dash" in parts:
        used.add("check")
    if "bx warn" in parts:
        used.add("warn")
    return used


def render_key(p, figs):
    L = p.ctx.L
    used = used_glyphs(figs)
    mini = L["key_mini"]
    marks = [(kind, text) for kind, text in L["key"] if kind in mini and kind in used]
    if marks:
        p.w('<ul class="key-mini" aria-label="%s">' % attr(L["key_title"]))
        for kind, text in marks:
            p.w('<li title="%s">%s<span>%s</span></li>' % (attr(text), key_glyph(kind), esc(mini[kind])))
        p.w("</ul>")
    p.w('<details class="key-details"><summary>%s</summary>' % esc(L["key_title"]))
    p.w('<ul class="key" aria-label="%s">' % attr(L["key_title"]))
    for kind, text in L["key"]:
        if kind in used:
            p.w("<li>%s<span>%s</span></li>" % (key_glyph(kind), esc(text)))
    p.w("</ul></details>")


SECTIONS = [("fig-flow", "toc_flow"), ("tasks", "tasks"), ("round", "toc_round"), ("questions", "toc_questions"),
            ("fig-structure", "toc_structure"), ("fig-data", "toc_data"), ("fig-intent", "toc_intent"),
            (render_scope.SECTION_ID, "toc_scope"),
            (render_build.SECTION_ID, "toc_build")]


def summary_sentences(ctx, key):
    """The agent's summary of one picture: a list of sentences (empty without picture material)."""
    return [x.get("text", "") for x in ((ctx.pic or {}).get("summaries") or {}).get(key) or [] if x.get("text")]


def figure_marks(markup):
    hrefs = set(re.findall(r'\bhref="#([qhp]\d+)"', markup))
    return {h for h in hrefs if h[0] == "q"}, {h for h in hrefs if h[0] != "q"}


def agg_flow(ctx, fg):
    m = flow_model(ctx)
    outs = {}
    for e in m["edges"]:
        outs[e["from"]] = outs.get(e["from"], 0) + 1
    q, _ = figure_marks("".join(fg.parts))
    outside = sum(s.get("kind") == "outside" for s in m["steps"])
    note = ((", 서비스 밖 단계 %d개" if ctx.lang == "ko" else ", %d steps outside the service") % outside
            if outside else "")
    return ctx.L["agg_flow"].format(s=len(m["steps"]) - outside, outside=note,
                                   b=sum(1 for v in outs.values() if v > 1), q=len(q))


def agg_structure(ctx):
    items = [it for part in STRUCTURE_PARTS for it in (ctx.pic.get("structure") or {}).get(part) or []]
    st = [it.get("status") for it in items]
    return ctx.L["agg_structure"].format(n=len(items), d=sum(1 for x in st if x in ("decided", "discretion")),
                                         p=st.count("proposed"), o=sum(1 for x in st if x in ("open", "not_specified")))


def data_totals(ctx):
    stores = [item for part in STRUCTURE_PARTS for item in zone_items(ctx, part) if item.get("kind") == "store"]
    und = sum(1 for it in stores if (it.get("retention") or {}).get("text") == "undecided")
    return {"m": len(ctx.pic.get("data_flows") or []), "s": len(stores), "u": und}


def agg_intent(ctx):
    n = intent_counts(ctx)
    return ctx.L["agg_intent"].format(a=n["aligned"], c=n["conflict"], b=n["blank"])


def count_words(L, q, c):
    if not q and not c:
        return L["ov_none"]
    return L["ov_count_check"].format(q=q, c=c) if c else L["ov_count"].format(q=q)


def render_brief(p, flow, judgment):
    ctx = p.ctx
    proj = ctx.c.get("project") or {}
    summary = first_sentence(proj.get("summary") or "")[0]
    if not summary:
        summary = next(iter(summary_sentences(ctx, "service_flow")), "")
    impacts = {row["question"]: row for row in judgment["question_impact"]}
    cards = []
    for candidate in ctx.round_plan()["ask"]:
        kind, number = render_briefing.question_ref(ctx, candidate)
        context = (first_sentence(candidate.get("situation"))[0]
                   or ctx.where(candidate.get("anchor")))
        cards.append(render_briefing.Decision(
            render_briefing.item_key(kind, number), render_briefing.numbered(ctx, kind, number),
            candidate, candidate["question"], round_card(p, candidate, impacts.get(candidate["id"])),
            context))
    warnings = []
    for line in intent_lines(ctx) if ctx.pic else []:
        if align_kind(line.get("alignment")) != "conflict":
            continue
        note = line.get("note") or (line.get("experience") or {}).get("label", "")
        units = {unit["id"]: unit for ref in line.get("refs") or [] if (unit := ctx.unit(ref))}
        targets = [(uid, "#q%d" % u["n"], render_briefing.numbered(ctx, "question", u["n"]))
                   for uid, u in units.items()]
        warnings.append((first_sentence(note)[0], targets))
    if cards:
        body, css = render_question_opening.render(ctx, flow, summary, judgment, cards, warnings, esc)
        heading = '<div class="page-head"><h1>%s</h1>%s</div>' % (
            esc(proj.get('name', '')), render_briefing.navigation(ctx, proj.get('name', ''), judgment))
    else:
        body, css = render_briefing.render(ctx, flow, summary, judgment, cards, warnings, esc)
        heading = '<h1>%s</h1>' % esc(proj.get('name', ''))
    return '<header id="top">%s%s</header>' % (heading, body), css


def render_head(p):
    ctx, L, c = p.ctx, p.ctx.L, p.ctx.c
    out = ['<section id="overview"><h2>%s</h2><div class="leadrow">' % esc(L["overview"])]
    _, rest = first_sentence((c.get("project") or {}).get("summary", ""))
    if rest:
        out.append('<p class="lead">%s</p>' % esc(rest))
    facts = (ctx.pic or {}).get("facts") or []
    if facts:
        out.append('<ul class="facts">%s</ul>' % "".join("<li>%s</li>" % esc(f.get("label", "")) for f in facts))
    out.append("</div>")
    st = ctx.result.get("status")
    if st == "fail":
        out.append('<p class="counts w">%s</p>' % esc(L["checker_fail"].format(n=len(ctx.result.get("violations") or []))))
    elif st == "insufficient_input":
        out.append('<p class="counts w">%s</p>' % esc(L["checker_insufficient"]))
    out.append('<nav class="ov" aria-label="%s"><ol>' % attr(L["overview"]))
    model_before = {"fig-structure": render_information_models.SCREEN_SECTION,
                    "fig-intent": render_information_models.RELATION_SECTION}
    sections = []
    for sid, key in SECTIONS:
        model = model_before.get(sid)
        if model in p.sections:
            sections.append((model, None))
        sections.append((sid, key))
    for sid, key in sections:
        sec = p.sections.get(sid)
        if sec is None and sid in (render_scope.SECTION_ID, render_build.SECTION_ID):
            continue
        sec = sec or {}
        sent = (sec.get("summary") or [""])[0]
        ovc = sec.get("ovc") or count_words(L, sec.get("q", 0), sec.get("c", 0))
        out.append('<li><a href="#%s"><span class="ovn">%s</span><span class="ovs">%s</span><span class="ovc">%s</span>'
                   '</a></li>' % (sid, esc(sec.get("title") or L[key]), esc(sent), esc(ovc)))
    out.append("</ol></nav></section>")
    return "\n".join(out)


def open_figure(p, sid, title):
    L = p.ctx.L
    p.w('<section class="figsec" id="%s"><h2>%s</h2>' % (sid, esc(L[title])))
    if not p.ctx.pic:
        p.w('<p class="m">%s</p></section>' % esc(L["no_picture"]))
        p.sections[sid] = {"summary": [], "q": 0, "c": 0}
        return False
    return True


def figure_summary(p, sid, sentences, markup):
    q, chk = figure_marks(markup)
    p.sections[sid] = {"summary": sentences, "q": len(q), "c": len(chk)}
    p.figure_refs[sid] = q | chk


def picture_summary(p, sentences):
    if sentences:
        p.w('<p class="sum">%s</p>' % esc(" ".join(sentences)))


def picture_note(p, count, note):
    p.w('<p class="agg"><b>%s</b><span class="note">%s</span></p>' % (esc(count), esc(note)))


def render_flow_figure(p, flow):
    sid = "fig-flow"
    if not open_figure(p, sid, "fig1"):
        return
    ctx, L = p.ctx, p.ctx.L
    sents = summary_sentences(ctx, "service_flow")
    picture_summary(p, sents)
    drawn = [("narrow", *flow_narrow(ctx)), ("wide", *flow_wide(ctx))]
    wide = drawn[1][2]
    figure_summary(p, sid, sents, "".join(wide.parts))
    wide_note = L["fig1_note_narrow"] if wide.vertical else L["fig1_note"]
    p.w('<p class="agg"><b>%s</b><span class="note iw">%s</span><span class="note in">%s</span></p>' % (
        esc(agg_flow(ctx, wide)), esc(wide_note), esc(L["fig1_note_narrow"])))
    chains = [c for c in flow.get("chains") or [flow["chain"]] if c]
    n = 0
    for path in chains:
        names = []
        for step in path:
            n += 1
            names.append('<span class="nb">%d</span>%s' % (n, esc(ctx.step_label(step))))
        title = L["normal_path"]
        if len(chains) > 1:  # one normal path per role that starts on its own, named by the first role on it
            lanes = {ln.get("id"): ln for ln in flow["lanes"]}
            ids = [flow["by"][sid].get("lane") for sid in path]
            lane = next((x for x in ids if not lanes.get(x, {}).get("system")), ids[0])
            name = lanes.get(lane, {}).get("label", "")
            title = "%s (%s)" % (title, name) if name else title
        p.w('<p class="chain only-narrow"><b>%s</b>: %s</p>' % (esc(title), " \u2192 ".join(names)))
    for mode, svg, fg in drawn:
        p.figs.append((sid, mode, fg))
        p.w(svg)
    render_key(p, [fg for _, _, fg in drawn])
    p.w("</section>")


def render_structure_figure(p, flow):
    sid = "fig-structure"
    if not open_figure(p, sid, "fig2"):
        return
    ctx, L = p.ctx, p.ctx.L
    sents = summary_sentences(ctx, "structure")
    picture_summary(p, sents)
    picture_note(p, agg_structure(ctx), L["fig2_note"])
    views = tuple(zip(("backend", "components", "relations"), L["structure_views"]))
    p.w('<div class="structure-views">')
    for i, (key, name) in enumerate(views):
        p.w(render_briefing.radio(f"show-{key}", "structure-view", f"structure-{key}", name, checked=i == 0))
    p.w(f'<div class="mode-tabs structure-tabs" role="group" aria-label="{attr(L["structure_switch"])}">')
    p.w("".join(f'<label for="show-{key}">{esc(name)}</label>' for key, name in views))
    p.w('</div><div class="view-panel" id="structure-backend">')
    p.w(render_architecture.render(ctx, flow))
    p.w('</div><div class="view-panel" id="structure-components">')
    wide = p.fig(sid, (structure_wide, structure_narrow))
    figure_summary(p, sid, sents, "".join(wide.parts))
    p.w('</div><div class="view-panel" id="structure-relations">')
    if (ctx.pic.get("structure") or {}).get("relations"):
        p.fig(sid + "-relations", (lambda c: structure_relations(c, True), lambda c: structure_relations(c, False)))
    else:
        p.w('<p class="m">%s</p>' % esc(L["no_relations"]))
    p.w('</div></div></section>')


def render_data_figure(p):
    sid = "fig-data"
    if not open_figure(p, sid, "fig3"):
        return
    ctx, L = p.ctx, p.ctx.L
    sents = summary_sentences(ctx, "data_flows")
    totals = data_totals(ctx)
    first, rest = first_sentence(sents[0]) if sents else (L["data_summary"].format(**totals), "")
    picture_summary(p, [first])
    if totals["u"]:
        p.w('<p class="data-retention">%s</p>' % esc(L["data_retention"].format(**totals)))
    p.w('<details class="data-sequence"><summary>%s</summary>' % esc(L["data_sequence"]))
    picture_summary(p, ([rest] if rest else []) + sents[1:])
    picture_note(p, L["agg_data"].format(**totals), L["fig3_note"])
    wide = p.fig(sid, (data_wide, data_narrow))
    figure_summary(p, sid, sents, "".join(wide.parts))
    p.w('</details></section>')


def render_intent_figure(p):
    sid = "fig-intent"
    if not open_figure(p, sid, "fig4"):
        return
    ctx, L = p.ctx, p.ctx.L
    sents = summary_sentences(ctx, "intent_links")
    for mode, width in (("narrow", NARROW), ("wide", WIDE)):
        svg, fg = intent_bar(ctx, width)
        p.figs.append((sid + "-bar", mode, fg))
        p.w(svg)
    rows = {kind: [] for kind in KIND_ORDER}
    for line in intent_lines(ctx):
        rows[align_kind(line.get("alignment"))].append(intent_row(ctx, line))
    p.w("".join(rows["conflict"]))
    p.w('<details class="intent-details"><summary>%s</summary>' % esc(L["intent_details"]))
    picture_summary(p, sents)
    picture_note(p, agg_intent(ctx), L["fig4_note"])
    for kind in ("blank", "aligned"):
        p.w("".join(rows[kind]))
    p.w('</details>')
    figure_summary(p, sid, sents, "".join(row for group in rows.values() for row in group))
    p.w("</section>")


def first_sentence(text):
    """(title, rest): a question card is titled with one sentence, the rest goes under it."""
    text = (text or "").strip()
    m = re.search(r"[.?!\u3002](?=\s)", text)
    if not m:
        return text, ""
    return text[:m.end()], text[m.end():].strip()


def tag_cls(kind):
    """HTML tag of a question, an assumption or a proposal: the same three shapes as in picture 1."""
    return "tag " + {"plan": "tagf", "choice": "tago", "check": "tagd"}[kind]


def unit_title(u):
    prim = u["primary"]
    q = prim.get("question") or ""
    if not q:
        return first_sentence(prim.get("basis") or "")
    return first_sentence(q)


def more(parts, L):
    """Long explanations of a card, folded under one line."""
    parts = [x for x in parts if x]
    if not parts:
        return ""
    return '<details class="more"><summary>%s</summary>%s</details>' % (esc(L["more"]), "".join(parts))


def question_card(p, u):
    ctx, L = p.ctx, p.ctx.L
    prim = u["primary"]
    q, rest = unit_title(u)
    first = (" %s." % L["first"]) if first_question(ctx, u) else ""
    p.w('<div class="q" id="q%d"><h3>%d. %s</h3>' % (u["n"], u["n"], esc(q)))
    p.w('<p><span class="%s">%s</span>%s %s: %s</p>' % (tag_cls(mark_kind(u["kind"])), esc(ctx.need(u["kind"])),
                                                     esc(first), esc(L["where"]), esc(ctx.where(u["anchor"]))))
    long_ = []
    if prim.get("start_impact"):
        long_.append('<p class="m">%s</p>' % esc(prim["start_impact"]["reason"]))
    if rest:
        long_.append("<p>%s</p>" % esc(rest))
    if prim.get("id", "").startswith("MIS-") and prim.get("question") and prim.get("basis"):
        long_.append("<p><b>%s</b>: %s</p>" % (esc(L["why_open"]), esc(prim["basis"])))
    if u["kind"] == "options":
        effects = prim.get("option_effects") or []
        p.w('<p><b>%s</b></p><ul class="opts">' % esc(L["options"]))
        for i, opt in enumerate(u.get("options") or []):
            eff = effects[i] if i < len(effects) else L["no_effect"]
            p.w("<li><b>%s</b>: %s<br>%s</li>" % (esc(L["option_n"].format(n=i + 1)), esc(opt), esc(eff)))
        p.w("</ul>")
        test = ((prim.get("handling") or {}).get("small_test") or {}).get("test")
        if test:
            long_.append('<p class="m">%s</p>' % esc(test))
    else:
        rep = prim.get("situation_report")
        if rep:
            long_.append("<p><b>%s</b>: %s</p>" % (esc(L["situation"]), esc(rep)))
    for mis in u["mismatches"]:
        if mis is prim:
            continue
        if mis.get("basis"):
            long_.append('<p class="m">%s: %s</p>' % (esc(L["related"]), esc(mis["basis"])))
    p.w(more(long_, L))
    p.w('<p><a href="#fig-flow">%s</a></p></div>' % esc(L["back_flow"]))


def hypothesis_card(p, n, h):
    ctx, L = p.ctx, p.ctx.L
    p.w('<div class="q" id="h%d"><h3>%s. %s</h3>' % (n, esc(L["hyp_n"].format(n=n)), esc(h.get("statement", ""))))
    p.w('<p><span class="%s">%s</span></p>' % (tag_cls("check"), esc(L["need_check"])))
    long_ = ["<p><b>%s</b>: %s</p>" % (esc(L["hyp_why"]), esc(h.get("basis", "")))]
    chk = (h.get("check") or {}).get("description")
    if chk:
        long_.append("<p><b>%s</b>: %s</p>" % (esc(L["how_to_check"]), esc(chk)))
    p.w(more(long_, L))
    p.w('<p><a href="#fig-intent">%s</a></p></div>' % esc(L["back_intent"]))


def proposal_card(p, n, d):
    ctx, L = p.ctx, p.ctx.L
    p.w('<div class="q" id="p%d"><h3>%s. %s</h3>' % (n, esc(L["prop_n"].format(n=n)), esc(d.get("title", ""))))
    p.w('<p><span class="%s">%s</span> %s</p>' % (tag_cls("check"), esc(L["need_check"]), esc(L["prop_ask"])))
    p.w("<p><b>%s</b>: %s</p>" % (esc(L["prop_what"]), esc(d.get("choice", ""))))
    long_ = ["<p><b>%s</b>: %s</p>" % (esc(L["prop_why"]), esc(d.get("rationale", "")))]
    if d.get("rework"):
        label = render_scope.B.PROPOSAL_WORDS[ctx.lang]["rework"]
        long_.append("<p><b>%s</b>: %s</p>" % (esc(label), esc(d["rework"])))
    quotes = [ctx.get(e).get("quote", "") for e in d.get("evidence") or [] if ctx.get(e).get("quote")]
    if quotes:
        long_.append("<p><b>%s</b>:</p>%s" % (esc(L["prop_words"]), "".join(
            "<blockquote>%s</blockquote>" % esc(q) for q in quotes)))
    else:
        long_.append('<p class="m">%s</p>' % esc(L["prop_none"]))
    p.w(more(long_, L))
    p.w('<p><a href="#fig-flow">%s</a></p></div>' % esc(L["back_flow"]))


def mark_place(p, href):
    """Where a mark is shown: the step of picture 1 that carries it, or the pictures that show it."""
    ctx, L = p.ctx, p.ctx.L
    m = flow_model(ctx) if ctx.pic else None
    if m:
        for sid, marks in step_marks(ctx, m).items():
            if any(k == "badge" and any(it[1] == "#" + href for it in v.get("items", [])) for k, v in marks):
                return L["where_step"].format(s=ctx.step_label(sid))
    pics = [label for place, label in L["pic_short"].items() if href in p.figure_refs.get(place, ())]
    return L["where_pics"].format(p=", ".join(pics)) if pics else L["where_none"]


def question_summary(ctx):
    """The summary of the section of questions, made from the contract: counts by kind, then the questions that
    block the scope of the build until they are answered. [(html of one sentence)]"""
    L = ctx.L
    units = ctx.units()
    o = sum(1 for u in units if u["kind"] == "options")
    h, pr = len(ctx.hyp_cards()), len(ctx.proposals())
    if units:
        out = [esc(L["q_sum"].format(n=len(units), b=len(units) - o, o=o, h=h, p=pr))]
    else:
        out = [esc(L["q_sum_none"].format(h=h, p=pr))]
    crit = [u for u in units if first_question(ctx, u)]
    if crit:
        links = ", ".join('<a href="#q%d">%s</a>' % (u["n"], esc(L["see_q"].format(n=u["n"]))) for u in crit)
        head, tail = L["q_sum_first"].split("{list}")
        out.append(esc(head) + links + esc(tail))
    return out


def first_question(ctx, unit):
    return unit["core"] if ctx.c.get("start_policy") == "core_questions" else unit["severity"] == "critical"


def render_questions(p):
    """The section of questions: its summary, one line per item, then the cards folded under one line."""
    ctx, L = p.ctx, p.ctx.L
    out = ['<section id="questions"><h2>%s</h2>' % esc(L["questions"])]
    units = ctx.units()
    hyps = ctx.hyp_cards()
    props = ctx.proposals()
    sents = question_summary(ctx)
    p.sections["questions"] = {"summary": [re.sub(r"<[^>]+>", "", html.unescape(sents[0]))],
                               "q": len(units), "c": len(hyps) + len(props)}
    out.append('<p class="sum">%s</p>' % " ".join(sents))
    if not units and not hyps and not props:
        out.append("<p>%s</p></section>" % esc(L["questions_none"]))
        return "\n".join(out)
    rows = []
    core_policy = ctx.c.get("start_policy") == "core_questions"
    asked = {c["id"] for c in ctx.round_plan()["ask"]}
    if asked:
        out.append('<p><a href="#brief-decisions">%s</a></p>' % esc(render_briefing.WORDS[ctx.lang]["decide"]))
    for u in units:
        q, _ = unit_title(u)
        first = '<b class="first">%s</b>' % esc(L["first"]) if first_question(ctx, u) else ""
        rows.append(('#q%d' % u["n"], mark_kind(u["kind"]), "%d %s" % (u["n"], ctx.need(u["kind"])), q,
                     "%s: %s" % (L["where"], ctx.where(u["anchor"])), first))
    for n, hy in enumerate(hyps, 1):
        rows.append(("#h%d" % n, "check", "%s, %s" % (L["hyp_n"].format(n=n), L["check_word"]), hy.get("statement", ""),
                     "%s: %s" % (L["where"], mark_place(p, "h%d" % n)), ""))
    if not core_policy:
        for d in props:
            n = ctx.prop_n[d["id"]]
            rows.append(("#p%d" % n, "check", "%s, %s" % (L["prop_n"].format(n=n), L["check_word"]),
                         first_sentence(d.get("choice", ""))[0], "%s: %s" % (L["where"], mark_place(p, "p%d" % n)), ""))
    out.append('<ol class="ql" aria-label="%s">' % attr(L["q_list"]))
    for href, kind, tag, text, where, first in rows:
        out.append('<li><a href="%s"><span class="%s">%s</span><span class="qt">%s%s</span><span class="qw">%s</span>'
                   '</a></li>' % (href, tag_cls(kind), esc(tag), first, esc(text), esc(where)))
    out.append("</ol>")
    if core_policy:
        out.append(render_scope.proposal_groups(ctx.c, ctx.lang))
    out.append('<details class="cards"><summary>%s</summary><div class="qs">' % esc(
        L["q_cards"].format(n=len(units) + len(hyps) + len(props))))
    sub = Page(ctx)
    if units:
        sub.w('<h3 class="sub">%s</h3>' % esc(L["q_head"]))
    for u in units:
        question_card(sub, u)
    if hyps:
        sub.w('<h3 class="sub">%s</h3>' % esc(L["hyp_head"]))
    for n, h in enumerate(hyps, 1):
        hypothesis_card(sub, n, h)
    if props:
        sub.w('<h3 class="sub">%s</h3>' % esc(L["prop_head"]))
    for d in props:
        proposal_card(sub, ctx.prop_n[d["id"]], d)
    out += sub.out
    out.append("</div></details></section>")
    return "\n".join(out)


# ---------------------------------------------------------------------------
# This round: the questions to answer now, the answer form, what the last round decided
# ---------------------------------------------------------------------------


def cand_title(ctx, c):
    if c["kind"] == "proposal":
        return "%s: %s" % (ctx.L["kind_proposal"], c.get("title") or c["question"])
    return unit_title({"primary": ctx.get(c["id"])})[0] if c["id"].startswith("MIS-") else first_sentence(
        c["question"])[0]


def parent_label(ctx, pid):
    o = ctx.get(pid)
    if pid.startswith("OPEN-"):
        return o.get("question", "")
    if pid.startswith("DEC-"):
        return "%s: %s" % (ctx.L["kind_proposal"], o.get("title", ""))
    if pid.startswith("HYP-"):
        return "%s: %s" % (ctx.L["hyp_head"], o.get("statement", ""))
    return o.get("question") or first_sentence(o.get("basis", ""))[0]


def ledger_href(ctx, cid):
    u = ctx.unit(cid)
    if u:
        return "#q%d" % u["n"]
    ctx.proposals()
    return "#p%d" % ctx.prop_n[cid] if cid in ctx.prop_n else None


ROUND_IMPACT = {
    "ko": ("질문과 연결된 단계", "이 답을 기다리는 이후 단계", "이 답을 기다리는 이후 단계가 없습니다."),
    "en": ("Steps this question affects", "Later steps waiting for this answer", "No later step waits for this answer."),
}

CORE_ROUND_SUM = {"ko": "열린 핵심 질문 {t}건 가운데 이번에 답할 질문은 {n}건입니다.",
                  "en": "This round asks {n} of {t} open core questions."}


def round_impact(ctx, impact):
    if not impact or not impact["steps_direct"]:
        return ""
    direct, waiting, none = ROUND_IMPACT[ctx.lang]
    parts = []
    for title, ids in ((direct, impact["steps_direct"]), (waiting, impact["steps_waiting"])):
        labels = "".join("<li>%s</li>" % esc(render_scope.B.clean(ctx.step_label(sid))) for sid in ids)
        body = "<ul>%s</ul>" % labels if labels else "<span>%s</span>" % esc(none)
        parts.append('<div><b>%s</b>%s</div>' % (esc(title), body))
    return '<div class="round-impact">%s<span aria-hidden="true">&#8594;</span>%s</div>' % tuple(parts)


def render_option_outcome(ctx, outcome, result):
    ko = ctx.lang == 'ko'
    names = [render_scope.B.clean(ctx.step_label(sid)) for sid in result['steps_released']]
    rows = [('더 착수할 단계' if ko else 'Additional startable steps',
             str(result['releases']) + ('단계' if ko else ' steps') + (': ' + ', '.join(names) if names else '')),
            ('저장' if ko else 'Storage', outcome['storage']),
            ('화면' if ko else 'Screens', outcome['screens']),
            ('뒤따르는 질문' if ko else 'Follow-up questions', ', '.join(
                parent_label(ctx, q) if q in Q.index(ctx.c) else q for q in outcome['raises']) or ('없음' if ko else 'None')),
            ('추가 작업 (착수 미판정)' if ko else 'Additional work (unassessed)',
             ', '.join(outcome['adds_steps']) or ('없음' if ko else 'None'))]
    return '<div class="option-outcome"><dl>' + ''.join('<div><dt>%s</dt><dd>%s</dd></div>' %
            (esc(label), esc(value)) for label, value in rows) + '</dl></div>'


def round_card(p, c, impact=None):
    ctx, L = p.ctx, p.ctx.L
    F = Q.FORM[ctx.lang]
    kind = "check" if c["kind"] == "proposal" else mark_kind(c["kind"])
    need = L["kind_proposal"] if c["kind"] == "proposal" else ctx.need(c["kind"])
    href = ledger_href(ctx, c["id"])
    if c["kind"] == "proposal":
        where = mark_place(p, href[1:]) if href else L["where_none"]
    else:
        where = ctx.where(c.get("anchor"))
    outcomes = ctx.get(c['id']).get('option_outcomes') or []
    option_counts = render_scope.S.option_judgments(ctx.c, c['id'], ctx.lang) if outcomes else []
    compare = ctx.c.get("start_policy") == "core_questions" and c["kind"] == "options"
    out = ['<div class="q r%s">' % (" compare-options" if compare else "")]
    first = ' <b class="first">%s</b>' % esc(L["blocking"]) if c["blocking"] else ""
    out.append('<p><span class="%s">%s</span>%s %s: %s</p>' % (tag_cls(kind), esc(need), first, esc(L["where"]),
                                                             esc(where)))
    out.append(round_impact(ctx, impact))
    if not outcomes:
        assumption = "질문 해결 가정 / 안별 계산 미확정" if ctx.lang == "ko" else "Assuming this question is resolved / Option calculation unavailable"
        if impact:
            count = (': 연결 {t}단계, 더 착수 {r}단계' if ctx.lang == 'ko' else ': {t} affected steps, {r} additional startable steps')
            assumption += count.format(t=impact['touches'], r=impact['releases'])
        out.append('<p class="m">%s</p>' % esc(assumption))
    unit = ctx.unit(c["id"])
    proposal = ctx.get(unit["primary"].get("default_proposal")) if unit else {}
    if proposal.get("status") == "proposed" and proposal.get("choice"):
        vis = render_executive.WORDS[ctx.lang]
        out.append('<p class="exec-proposal"><strong>%s</strong> <a href="%s">%s</a></p>' %
                   (esc(vis["proof"]), attr(ledger_href(ctx, proposal["id"])), esc(proposal["choice"])))
    imp = c["importance"]
    if c.get("importance_recorded"):
        out.append('<p class="m">%s</p>' % esc(L["why_now"].format(
            f=L["lvl"][imp["failure_impact"]], r=L["lvl"][imp["reach"]], c=L["lvl"][imp["change_cost"]])))
    if c["kind"] in ("options", "proposal"):
        if c["kind"] == "proposal":
            d = ctx.get(c["id"])
            out.append("<p><b>%s</b>: %s</p>" % (esc(L["prop_what"]), esc(d.get("choice", ""))))
            out.append(more(["<p><b>%s</b>: %s</p>" % (esc(L["prop_why"]), esc(d.get("rationale", "")))], L))
        out.append('<ul class="opts option-effects">' if compare else '<ul class="opts">')
        for i, opt in enumerate(c["options"], 1):
            if c["kind"] == "proposal":
                eff = L["prop_effect"]
            else:
                eff = c["effects"][i - 1] if i - 1 < len(c["effects"]) else L["no_effect"]
            rec = ""
            if i == 1:
                rec = " (%s)" % esc(L["recommended"])
            why = ""
            if i == 1 and c.get("recommendation"):
                why = '<br><span class="m">%s</span>' % esc(c["recommendation"])
            label = "<b>%s%s</b>: %s" % (esc(F["option"].format(n=i)), rec, esc(opt))
            out.append("<li>%s%s: %s%s" % (round_interaction.radio(c, i, label),
                                                       esc(L["if_chosen"]), esc(eff), why))
            if outcomes:
                out.append(render_option_outcome(ctx, outcomes[i - 1], option_counts[i - 1]))
            out.append("</li>")
        none_fit = L["prop_none_fit"] if c["kind"] == "proposal" else L["none_fit_text"]
        if compare:
            out.append('</ul><ul class="opts">')
        out.append('<li>%s<p class="m">%s</p></li>' % (round_interaction.radio(c, F["none_fit"], esc(L["none_fit_row"])),
                                              esc(none_fit)))
        out.append('<li><span class="m"><b>%s</b>: %s</span></li></ul>' % (esc(L["comment_row"]), esc(L["comment_text"])))
        out.append(round_interaction.text_field(c, "comment", ctx.lang))
    else:
        if c.get("situation"):
            out.append("<p><b>%s</b>: %s</p>" % (esc(L["to_decide"]), esc(c["situation"])))
        if proposal.get("status") != "proposed":
            blank = "제안 없음, 답이 필요합니다" if ctx.lang == "ko" else "No proposal, an answer is needed"
            out.append('<p class="exec-status">%s</p>' % esc(blank))
        out.append('<p class="m">%s</p>' % esc(L["blank_answer"]))
        out.append(round_interaction.text_field(c, "answer", ctx.lang))
    if href:
        out.append('<p><a href="%s">%s</a></p>' % (href, esc(L["in_ledger"])))
    out.append("</div>")
    return "".join(out)


def answer_quotes(ctx, ans, only=None):
    """The answer lines word for word (non-empty fields only)."""
    out = []
    for eid in ans.get("excerpts") or []:
        if only is not None and eid not in only:
            continue
        q = ctx.get(eid).get("quote", "")
        _, value = Q.field_of_quote(q)
        if value:
            out.append("<blockquote>%s</blockquote>" % esc(q))
    return "".join(out)


def render_prev_round(ctx):
    """What the answers of the last round decided (marked as newly decided) and what stays open."""
    L = ctx.L
    r = ctx.last_round()
    if not r:
        return []
    answers = {a.get("id"): a for a in r.get("answers") or []}
    out = ['<div id="round-new"><h3>%s</h3><ul class="nl">' % esc(L["prev_head"].format(r=r.get("number")))]
    for ch in r.get("changes") or []:
        ans = answers.get(ch.get("answer")) or {}
        for did in ch.get("decisions") or []:
            d = ctx.get(did)
            if d.get("status") == "proposed":
                tag = '<span class="%s">%s</span>' % (tag_cls("check"), esc(L["kind_proposal"]))
            else:
                tag = '<span class="tag tagn">%s</span>' % esc(L["new_tag"])
            out.append("<li>%s<b>%s</b>: %s%s</li>" % (tag, esc(d.get("title", "")), esc(d.get("choice", "")),
                                                     answer_quotes(ctx, ans, set(d.get("evidence") or []))))
    for ans in r.get("answers") or []:
        qid = ans.get("question")
        q = ctx.get(qid)
        settled = Q.is_settled(Q.index(ctx.c), qid)
        if ans.get("kind") not in ("no_answer", "none_fit") or settled:
            continue
        title = parent_label(ctx, qid)
        if ans.get("kind") == "no_answer":
            out.append('<li><span class="%s">%s</span>%s <span class="m">%s</span></li>' % (
                tag_cls("plan" if q.get("kind") == "blank" else "choice"), esc(L["no_answer_tag"]), esc(title),
                esc(L["no_answer_text"])))
        else:
            out.append('<li><span class="%s">%s</span>%s <span class="m">%s</span>%s</li>' % (
                tag_cls("plan"), esc(L["none_fit_tag"]), esc(title), esc(L["none_fit_now"]), answer_quotes(ctx, ans)))
    out.append("</ul>")
    if r.get('agent_review'):
        out.append('<h4>%s</h4><ul>' % ('에이전트가 다시 쓸 곳' if ctx.lang == 'ko' else 'Agent review remaining'))
        out.extend('<li>%s</li>' % esc(text) for text in r['agent_review'])
        out.append('</ul>')
    out.append('</div>')
    return out


def render_round(p):
    """The section 'to answer now': its summary, what the last round decided, one card per question of this
    round (recommended option, what the user goes through with each, none fits and a comment), the questions
    that wait, and the answer form as plain text."""
    ctx, L = p.ctx, p.ctx.L
    pl = ctx.round_plan()
    out = ['<section id="round"><h2>%s</h2>' % esc(L["round_title"].format(r=pl["round"]))]
    total = len(pl["ask"]) + len(pl["later"]) + len(pl["waiting"])
    bi = sum(1 for c in pl["ask"] if c["blocking"])
    core_policy = ctx.c.get("start_policy") == "core_questions"
    sents = [(CORE_ROUND_SUM[ctx.lang] if core_policy else L["round_sum"]).format(n=len(pl["ask"]), t=total)]
    sents.append(L["round_sum_block"].format(b=len(pl["blocking"]), bi=bi) if pl["blocking"]
                 else L["round_sum_block_none"])
    if pl["later"] or pl["waiting"]:
        sents.append(L["round_sum_rest"].format(l=len(pl["later"]), w=len(pl["waiting"])))
    p.sections["round"] = {"summary": [sents[0]], "q": len(pl["ask"]), "c": 0}
    out.append('<p class="sum">%s</p>' % esc(" ".join(sents)))
    out += render_prev_round(ctx)
    if not pl["ask"]:
        out.append("<p>%s</p></section>" % esc(L["round_none"]))
        return "\n".join(out)
    out.append('<p><a href="#brief-decisions">%s</a></p>' % esc(render_briefing.WORDS[ctx.lang]["decide"]))
    if pl["waiting"]:
        out.append('<h3>%s</h3><ul class="nl">' % esc(L["waiting_head"]))
        for c in pl["waiting"]:
            out.append('<li>%s <span class="m">%s</span></li>' % (esc(cand_title(ctx, c)), esc(L["waiting_on"].format(
                p=", ".join(parent_label(ctx, x) for x in c["waiting_on"])))))
        out.append("</ul>")
    out.append('<details><summary>%s</summary><p class="note">%s</p>'
               '<pre class="form" id="round-form">%s</pre></details></section>' % (
                   esc(L["form_title"]), esc(L["form_note"]), esc(Q.form_text(ctx.c, pl, ctx.lang))))
    return "\n".join(out)


def render_rounds_evidence(p):
    ctx, L, c = p.ctx, p.ctx.L, p.ctx.c
    rounds = c.get("rounds") or []
    if not rounds:
        return
    p.w("<h3>%s</h3>" % esc(L["rounds"]))
    for r in sorted(rounds, key=lambda x: x.get("number", 0)):
        if r.get("answers") and r.get("version"):
            line = L["round_line"].format(r=r.get("number"), a=r.get("asked_version"), v=r.get("version"))
        else:
            line = L["round_line_open"].format(r=r.get("number"), a=r.get("asked_version"))
        p.w('<div class="card"><p><b>%s</b></p><p>%s: %s</p>' % (esc(line), esc(L["asked"]), idlinks(
            ctx, [a.get("question") for a in r.get("asked") or []])))
        for a in r.get("answers") or []:
            p.w('<p id="%s"><b>%s</b> %s, %s: %s</p>' % (attr(a.get("id")), esc(a.get("id")), idlink(
                ctx, a.get("question")), esc(L["answer_kind"].get(a.get("kind"), "")), idlinks(ctx, a.get("excerpts"))))
        for ch in r.get("changes") or []:
            p.w("<p>%s %s: %s, %s</p>" % (idlink(ctx, ch.get("answer")), esc(L["changed"]),
                                         idlinks(ctx, ch.get("decisions")), idlinks(ctx, ch.get("items"))))
        p.w("</div>")


def notice_text(ctx, tid):
    t = ctx.get(tid)
    n = t.get("notice") or {}
    L = ctx.L
    bits = []
    if n.get("says"):
        bits.append("\u201c%s\u201d" % n["says"])
    if n:
        bits.append(L["progress_shown"] if n.get("progress") == "shown" else L["progress_not_shown"])
        bits.append(L["can_leave"] if n.get("can_leave") else L["cannot_leave"])
    if t.get("duration"):
        bits.append(t["duration"])
    return ", ".join(bits)


def render_flow_sections(p, judgment):
    ctx, L = p.ctx, p.ctx.L
    X = flow_sections.WORDS[ctx.lang]
    tasks = ctx.walk.get("tasks") or []
    screens = ctx.comp.get("screens") or []
    details = render_scope.step_details(ctx.scope_index, judgment["steps"], ctx.lang)
    screen_groups = flow_sections.screen_groups(screens, tasks, ctx.flow_groups, details)
    task_verdicts = {task["id"]: task for task in judgment["tasks"]}
    groups = [(task["id"], task["name"], task) for task in tasks]
    if any(flow_sections.UNASSIGNED in owners for owners in ctx.flow_groups.values()):
        groups.append((flow_sections.UNASSIGNED, X["unassigned"], None))
    p.w('<div id="tasks"><h2>%s</h2><p class="note">%s</p>' % (esc(L["tasks"]), esc(L["tasks_note"])))
    p.w('<div class="role-index">')
    for user in ctx.c.get("user_types") or []:
        related = render_briefing.role_tasks(ctx, user["id"])
        if related:
            links = "".join('<li><a href="#%s">%s</a></li>' % (attr(t["id"]), esc(t["name"])) for t in related)
            p.w('<div id="role-%s"><h3>%s</h3><ul>%s</ul></div>' %
                (attr(user["id"]), esc(user["name"]), links))
    p.w('</div>')
    for tid, name, task in groups:
        steps = [step for step in judgment["steps"] if tid in ctx.flow_groups[step["id"]]]
        ids = {step["id"] for step in steps}
        local_screens = [screen for screen in screens if tid in screen_groups[screen["id"]]]
        screen_refs = {ref for screen in local_screens for ref in screen.get("basis") or []}
        screen_refs.update(block.get("open") for screen in local_screens for block in screen.get("blocks") or [])
        question_ids = {reason["id"] for step in steps for reason in step["reasons"] if reason["kind"] == "question"}
        question_numbers = {unit["n"] for ref in question_ids | screen_refs if ref for unit in [ctx.unit(ref)] if unit}
        question_numbers.update(unit["n"] for unit in ctx.units()
                                if ctx.scope_index.anchor_step(unit["anchor"]) in ids)
        verdict = flow_sections.group_verdict(steps, task_verdicts.get(tid, {}))
        head = flow_sections.heading(name, len(steps), len(question_numbers), verdict, ctx.lang)
        core = " core-readiness" if ctx.c.get("start_policy") == "core_questions" else ""
        p.w('<section class="flow-detail%s" id="%s"><h3>%s</h3>' % (core, attr(tid), esc(head)))
        if steps:
            p.w(render_scope.step_table(steps, details, ctx.lang, defaults=render_scope.proposal_defaults(ctx.c, ctx.lang)))
        if question_numbers:
            p.w('<p>%s %s</p>' % (esc(X["questions"]), " ".join(
                '<a class="%s" href="#q%d">%d %s</a>' %
                (tag_cls(mark_kind(unit["kind"])), unit["n"], unit["n"], esc(ctx.need(unit["kind"])))
                for unit in ctx.units() if unit["n"] in question_numbers)))
        if task:
            render_task(p, task)
        if local_screens:
            p.w('<details><summary>%s</summary><p class="note">%s</p>' % (esc(L["screens"]), esc(L["screens_note"])))
            for screen in local_screens:
                render_screen(p, screen, canonical=tid == screen_groups[screen["id"]][0])
            p.w("</details>")
        p.w("</section>")
    p.w("</div>")
    return [screen for screen in screens if not screen_groups[screen["id"]]]


def render_task(p, task):
    ctx, L = p.ctx, p.ctx.L
    tid = task.get("id")
    names = {s.get("id"): s.get("name", "") for s in task.get("states") or []}
    p.w('<details><summary>%s</summary>' % esc(flow_sections.WORDS[ctx.lang]["task_walk"]))
    p.w("<p><b>%s</b>: %s</p>" % ( esc(L["task_goal"]), esc(task.get("goal", ""))))
    p.w("<p><b>%s</b>: %s</p>" % (esc(L["task_done"]), esc(", ".join(names.get(d, "") for d in task.get("done") or []))))
    for mode in ("narrow", "wide"):
        svg, f = task_flow(ctx, task, mode)
        p.figs.append((tid, mode, f))
        p.w(svg)
    p.w("<details><summary>%s</summary><ol>" % esc(L["steps"]))
    for tr in task.get("transitions") or []:
        bits = ["<b>%s</b>: %s" % (esc(ctx.actor_name(tr.get("actor"), task)), esc(tr.get("action", "")))]
        bits.append("%s: %s" % (esc(L["step_next"]), esc(names.get(tr.get("to"), ""))))
        scr = (tr.get("screen") or {}).get("ref")
        if scr:
            bits.append("%s: %s" % (esc(L["step_screen"]), esc(ctx.get(scr).get("name", ""))))
        tm = (tr.get("time") or {}).get("ref")
        if tm and ctx.get(tm).get("wait"):
            bits.append("%s: %s" % (esc(L["step_wait"]), esc(notice_text(ctx, tm))))
        rec = (tr.get("recovery") or {}).get("ref")
        if rec:
            r = ctx.get(rec)
            bits.append("%s: %s (%s)" % (esc(L["step_fail"]), esc(r.get("name", "")),
                                         esc(L["rec"].get(r.get("kind"), r.get("kind", "")))))
        for xp in ctx.walk.get("predictions") or []:
            if xp.get("task") == tid and (xp.get("path") or [None])[-1] == tr.get("id"):
                lvl = " (%s)" % L["rests_on_assumption"] if xp.get("evidence_level") != "derived" else ""
                bits.append("%s%s: %s" % (esc(L["step_sees"]), esc(lvl), esc(xp.get("scene", ""))))
        p.w('<li id="%s">%s</li>' % (attr(tr.get("id")), "<br>".join(bits)))
    p.w("</ol></details></details>")


def render_screen(p, scr, *, canonical=True):
    ctx, L = p.ctx, p.ctx.L
    hands = (ctx.c.get("design") or {}).get("handoff_points") or []
    target = ' id="%s"' % attr(scr.get("id")) if canonical else ""
    p.w('<div class="card"%s><h3>%s</h3>' % (target, esc(scr.get("name", ""))))
    if scr.get("step") and ctx.get(scr["step"]):
        p.w('<p class="m">%s: <a href="#fig-flow">%s</a></p>' % (esc(L["screen_step"]),
                                                                  esc(ctx.step_label(scr["step"]))))
    blocks = scr.get("blocks") or []
    if not blocks:
        word, href = ctx.mark_of(scr.get("basis"), ("question", "hypothesis"))
        if href:
            p.w('<p><a class="w" href="%s">%s (%s)</a></p>' % (attr(href), esc(L["screen_none"]), esc(word)))
        else:
            p.w('<p class="m">%s</p>' % esc(L["screen_none"]))
    else:
        p.w('<ul class="blocks">')
        for b in blocks:
            extra = ""
            if b.get("open"):
                word, href = ctx.mark_of([b["open"]])
                if href:
                    extra = ' <a class="tag" href="%s">%s</a>' % (attr(href), esc(word))
            p.w('<li><span class="kind">%s</span> %s%s</li>' % (esc(L["block"].get(b.get("kind"), b.get("kind"))),
                                                               esc(b.get("label", "")), extra))
        p.w("</ul>")
    basis = set(scr.get("basis") or [])
    mine = [h for h in hands if scr.get("id") in (h.get("screens") or [])
            or (not h.get("screens") and basis & set(h.get("decisions") or []))]
    if mine:
        p.w("<p>%s: %s</p>" % (esc(L["screen_handoff"]), esc(" ".join(h.get("description", "") for h in mine))))
    p.w("</div>")


def render_screens(p, screens):
    L, c = p.ctx.L, p.ctx.c
    p.w('<section id="screens"><details class="sec"><summary>%s</summary><p class="note">%s</p>'
        % (esc(L["screens"]), esc(L["screens_note"])))
    hands = (c.get("design") or {}).get("handoff_points") or []
    for scr in screens:
        render_screen(p, scr)
    src = (c.get("design") or {}).get("asset_source") or {}
    if src.get("bundle"):
        p.w("<p>%s: %s %s</p>" % (esc(L["design_source"]), esc(src["bundle"]), esc(src.get("version") or "")))
    else:
        p.w("<p>%s: %s</p>" % (esc(L["design_source"]), esc(L["design_none"])))
    if hands:
        p.w("<p>%s:</p><ul>%s</ul>" % (esc(L["screen_handoff"]), "".join(
            "<li>%s</li>" % esc(h.get("description", "")) for h in hands)))
    p.w("</details></section>")


def idlink(ctx, oid):
    if oid in ctx.by_id:
        return '<a href="#%s">%s</a>' % (attr(oid), esc(oid))
    return '<span class="w">%s</span>' % esc(oid)


def idlinks(ctx, ids):
    ids = [i for i in ids or [] if isinstance(i, str)]
    return ", ".join(idlink(ctx, i) for i in ids) if ids else "-"


def citing(ctx):
    used = {}

    def add(ids, owner):
        for e in ids or []:
            if isinstance(e, str) and e.startswith("EX-"):
                used.setdefault(e, [])
                if owner not in used[e]:
                    used[e].append(owner)
    c = ctx.c
    for u in c.get("user_types") or []:
        add(u.get("excerpts"), u.get("id"))
    for r in c.get("requirements") or []:
        add(r.get("excerpts"), r.get("id"))
    for con in c.get("constraints") or []:
        add(con.get("excerpts"), con.get("id"))
    for d in c.get("decisions") or []:
        add(d.get("evidence"), d.get("id"))
    for xp in ctx.walk.get("predictions") or []:
        add(xp.get("evidence"), xp.get("id"))
    for key in check_contract.COMPONENT_LISTS:
        for o in ctx.comp.get(key) or []:
            add(o.get("basis"), o.get("id"))
    for screen in ctx.comp.get("screens") or []:
        add(screen.get("placement_refs"), screen["id"])
    for item in (ctx.comp.get("frames") or []) + ((ctx.pic or {}).get("relations") or []):
        add(item["refs"], item["id"])
    return used


def render_evidence(p):
    _PLAIN["on"] = False
    try:
        _render_evidence(p)
    finally:
        _PLAIN["on"] = True


def _render_evidence(p):
    ctx, L, c = p.ctx, p.ctx.L, p.ctx.c
    p.w('<section id="evidence"><details class="sec"><summary>%s</summary><p class="note">%s</p>'
        % (esc(L["evidence"]), esc(L["evidence_note"])))
    screens = [s for s in ctx.comp.get("screens") or [] if s.get("blocks")]
    vis_words = render_executive.WORDS[ctx.lang]
    p.w('<p class="exec-format">%s</p>' % esc(vis_words["format_f" if screens else "format_a"].format(n=len(screens))))
    p.w("<h3>%s</h3>" % esc(L["requirements"]))
    for r in c.get("requirements") or []:
        p.w('<div class="card" id="%s"><p><b>%s</b> %s, %s</p><p>%s</p><p class="m">%s</p><p>%s: %s</p></div>' % (
            attr(r.get("id")), esc(r.get("id")), esc(L["priority"].get(r.get("priority"), "")),
            esc(L["status_word"].get(r.get("status"), "")), esc(r.get("statement", "")),
            esc(r.get("interpretation", "")), esc(L["evidence_of"]), idlinks(ctx, r.get("excerpts"))))
    for con in c.get("constraints") or []:
        p.w('<div class="card" id="%s"><p><b>%s</b> %s</p><p>%s</p><p class="m">%s</p><p>%s: %s</p></div>' % (
            attr(con.get("id")), esc(con.get("id")), esc(L["constraints"]), esc(con.get("statement", "")),
            esc(con.get("reasoning", "")), esc(L["basis"]), idlinks(ctx, con.get("derived_from"))))
    p.w("<h3>%s</h3>" % esc(L["decisions"]))
    for d in c.get("decisions") or []:
        new = ' <span class="tag tagn">%s</span>' % esc(L["new_tag"]) if d.get("id") in ctx.new_decisions() else ""
        p.w('<div class="card" id="%s"><p><b>%s</b> %s (%s)%s</p><p>%s</p>' % (
            attr(d.get("id")), esc(d.get("id")), esc(d.get("title", "")),
            esc(L["status_word"].get(d.get("status"), "")), new, esc(d.get("choice", ""))))
        for e in d.get("evidence") or []:
            p.w("<blockquote>%s %s</blockquote>" % (idlink(ctx, e), esc(ctx.get(e).get("quote", ""))))
        p.w("<p>%s: %s</p></div>" % (esc(L["requirements"]), idlinks(ctx, d.get("addresses"))))
    p.w("<h3>%s</h3>" % esc(L["hypotheses"]))
    for h in c.get("hypotheses") or []:
        chk = (h.get("check") or {}).get("description")
        p.w('<div class="card" id="%s"><p><b>%s</b> %s, %s</p><p>%s</p><p class="m">%s</p>%s</div>' % (
            attr(h.get("id")), esc(h.get("id")), esc(L["critical"] if h.get("severity") == "critical" else L["minor"]),
            esc(L["status_word"].get(h.get("status"), "")), esc(h.get("statement", "")), esc(h.get("basis", "")),
            ("<p>%s: %s</p>" % (esc(L["how_to_check"]), esc(chk))) if chk else ""))
    p.w("<h3>%s</h3>" % esc(L["user_types"]))
    for u in c.get("user_types") or []:
        p.w('<div class="card" id="%s"><p><b>%s</b> %s</p><p>%s</p><p>%s: %s</p></div>' % (
            attr(u.get("id")), esc(u.get("id")), esc(u.get("name", "")), esc(u.get("description", "")),
            esc(L["evidence_of"]), idlinks(ctx, u.get("excerpts"))))
    ucs = ctx.walk.get("user_conditions") or []
    if ucs:
        p.w("<h3>%s</h3>" % esc(L["user_conditions"]))
        for u in ucs:
            p.w('<div class="card" id="%s"><p><b>%s</b> %s</p><p>%s</p></div>' % (
                attr(u.get("id")), esc(u.get("id")), idlink(ctx, u.get("user_type")), esc(u.get("start_situation", ""))))
    used = citing(ctx)
    srcs = {s.get("id"): s for s in c.get("sources") or []}
    p.w('<h3>%s</h3><p class="m">%s</p>' % (esc(L["excerpts"]), esc(L["excerpts_note"])))
    for ex in c.get("excerpts") or []:
        loc = ex.get("location") or {}
        src = srcs.get(ex.get("source"), {})
        p.w('<div class="card" id="%s"><p><b>%s</b> %s:%s:%s</p><blockquote>%s</blockquote><p>%s: %s</p></div>' % (
            attr(ex.get("id")), esc(ex.get("id")), esc(src.get("path", "")), esc(loc.get("line", "?")),
            esc(loc.get("column", "?")), esc(ex.get("quote", "")), esc(L["used_by"]),
            idlinks(ctx, used.get(ex.get("id")))))
    render_checker(p)
    render_ids(p)
    ver = c.get("version") or {}
    summ = ctx.result.get("summary") or {}
    p.w('<p id="version">%s. %s: <span class="code">%s</span></p>' % (
        esc(L["version"].format(n=ver.get("number", "?"))), esc(L["hash"]), esc(summ.get("hash", "-"))))
    p.w("</details></section>")


def render_checker(p):
    ctx, L = p.ctx, p.ctx.L
    r = ctx.result
    p.w('<h3 id="checker">%s</h3>' % esc(L["checker"]))
    st = r.get("status")
    if st == "pass":
        p.w("<p>%s</p>" % esc(L["checker_pass"]))
    elif st == "insufficient_input":
        p.w('<p class="w">%s</p>' % esc(L["checker_insuff"]))
    else:
        p.w('<p class="w">%s</p>' % esc(L["checker_failed"].format(n=len(r.get("violations") or []))))
    vs = r.get("violations") or []
    if vs:
        p.w("<ul>")
        for v in vs:
            field = " [%s]" % esc(v["field"]) if "field" in v else ""
            p.w('<li>%s%s: <span class="code">%s</span> %s</li>' % (
                idlink(ctx, v.get("item")) if v.get("item") in ctx.by_id else esc(v.get("item", "")), field,
                esc(v.get("code")), esc(v.get("message", ""))))
        p.w("</ul>")
    for title, key in ((L["held"], "held"), (L["warnings"], "warnings")):
        items = r.get(key) or []
        if items:
            p.w("<p><b>%s</b></p><ul>" % esc(title))
            for h in items:
                p.w('<li>%s: <span class="code">%s</span> %s</li>' % (
                    idlink(ctx, h.get("item")) if h.get("item") in ctx.by_id else esc(h.get("item", "")),
                    esc(h.get("code")), esc(h.get("by") or h.get("message", ""))))
            p.w("</ul>")


def readable_name(ctx, oid):
    o = ctx.get(oid)
    for k in ("name", "label", "title", "question", "statement", "quote", "action", "description", "basis", "path",
              "scene", "note", "start_situation"):
        v = o.get(k)
        if isinstance(v, str) and v:
            return v
    if isinstance(o.get("intent"), dict):
        return (o["intent"] or {}).get("label", "")
    if o.get("from") and o.get("to"):
        return "%s \u2192 %s" % (readable_name(ctx, o["from"]) or o["from"], readable_name(ctx, o["to"]) or o["to"])
    return ""


def render_ids(p):
    ctx, L = p.ctx, p.ctx.L
    p.w('<h3 id="ids">%s</h3><div class="tbl"><table><tr><th>id</th><th>%s</th></tr>' % (
        esc(L["ids"]), esc(L["picture_item"])))
    # Every id that has no card of its own gets its row as the link target, so no link on the page is broken.
    present = set(re.findall(r' id="([^"]+)"', "".join(p.out)))
    for oid in sorted(ctx.by_id, key=_id_key):
        m = ID_RE.match(oid)
        kind = L["prefix"].get(m.group(1), m.group(1)) if m else ""
        rid = ' id="%s"' % attr(oid) if oid not in present else ""
        p.w('<tr%s><td>%s</td><td>%s: %s</td></tr>' % (rid, esc(oid), esc(kind), esc(readable_name(ctx, oid)[:120])))
    p.w("</table></div>")


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


def detect_lang(contract):
    proj = contract.get("project") or {}
    return "ko" if HANGUL.search((proj.get("name") or "") + (proj.get("summary") or "")) else "en"


def render(contract, base_dir, lang=None, result=None, with_layout=False):
    """Render a parsed contract. Returns the HTML string (and the figures if asked)."""
    lang = lang or detect_lang(contract)
    if result is None:
        result = check_contract.check(contract, base_dir)
    ctx = Ctx(contract, base_dir, lang, result)
    p = Page(ctx)
    flow = flow_model(ctx)
    judgment = render_scope.S.judge(contract, lang)
    labels = ("전체 질문과 결정", "서비스 개요", "회차 기록", "원문 근거") if lang == "ko" else (
        "All questions and decisions", "Service overview", "Round history", "Source evidence")
    def drawer(label):
        p.w('<details class="brief-drawer"><summary>%s</summary>' % esc(label))
    p.w("")
    drawer(labels[0])
    q_at = len(p.out)
    p.w("")
    p.w("</details>")
    drawer(labels[1])
    overview_at = len(p.out)
    p.w("")
    p.w("</details>")
    drawer("그림 1: 서비스 흐름" if lang == "ko" else "Figure 1: Service flow")
    render_flow_figure(p, flow)
    remaining_screens = render_flow_sections(p, judgment)
    p.w("</details>")
    drawer("그림 2: 서비스 구조" if lang == "ko" else "Figure 2: Service structure")
    screen_tree = render_information_models.screen_tree(ctx)
    if screen_tree:
        p.w(screen_tree)
        p.sections[render_information_models.SCREEN_SECTION] = {"title": render_information_models.LABELS[lang]["tree"]}
    render_structure_figure(p, flow)
    p.w("</details>")
    drawer("그림 3: 데이터 이동" if lang == "ko" else "Figure 3: Data movement")
    render_data_figure(p)
    entity_graph = render_information_models.entity_graph(ctx)
    if entity_graph:
        p.w(entity_graph)
        p.sections[render_information_models.RELATION_SECTION] = {"title": render_information_models.LABELS[lang]["relations"]}
    p.w("</details>")
    drawer("그림 4: 의도와 경험" if lang == "ko" else "Figure 4: Intent and experience")
    render_intent_figure(p)
    p.w("</details>")
    drawer("화면 상세" if lang == "ko" else "Screen details")
    render_screens(p, remaining_screens)
    p.w("</details>")
    drawer(labels[2])
    p.w(render_round(p))
    render_rounds_evidence(p)
    p.w("</details>")
    drawer(labels[3])
    render_evidence(p)
    p.w("</details></div></div>")
    if ctx.pic:
        html_, sent, ovc = render_scope.render(contract, lang, judgment=judgment)
        p.w(html_)
        if sent:
            p.sections[render_scope.SECTION_ID] = {"summary": [sent], "ovc": ovc}
    bhtml, bsent, bovc = render_build.render(contract, lang)
    if bhtml:
        p.w(bhtml)
        p.sections[render_build.SECTION_ID] = {"summary": [bsent], "ovc": bovc}
    brief, brief_css = render_brief(p, flow, judgment)
    p.out[0] = '<div class="brief-sheet">' + brief + '<div class="brief-drawers">'
    p.out[q_at] = render_questions(p)
    p.out[overview_at] = render_head(p)
    p.w('<footer><a href="#top">%s</a></footer>' % esc(ctx.L["back_top"]))
    title = (contract.get("project") or {}).get("name", "Uigwe")
    script, script_hash = round_interaction.script(contract, lang)
    opening_css = (round_interaction.CSS + brief_css if ctx.round_plan()['ask']
                   else brief_css + round_interaction.CSS)
    doc = ['<!DOCTYPE html>\n<html lang="%s"><head><meta charset="utf-8">' % ctx.L["lang"],
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<meta name="color-scheme" content="light dark">',
           "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; "
           "img-src data:; connect-src 'none'; script-src 'sha256-%s'\">" % script_hash,
           "<title>%s</title><style>%s</style></head><body>" % (
               esc(title), (CSS + render_architecture.CSS + render_scope.CSS
                            + (render_information_models.CSS if screen_tree or entity_graph else "")
                            + (render_scope.CORE_CSS if contract.get("start_policy") == "core_questions" else "")
                            + (render_build.CSS if bhtml else "") + render_briefing_style.CSS + opening_css).strip())]
    if not ctx.round_plan()['ask']:
        doc.append(render_briefing.navigation(ctx, title, judgment))
    doc.append("<main>")
    doc += p.out
    doc.append("</main><script>%s</script></body></html>\n" % script)
    out = "\n".join(doc)
    if with_layout:
        return out, p.figs
    return out


def render_file(path, lang=None, base_dir=None):
    with open(path, encoding="utf-8") as f:
        contract = json.load(f)
    return render(contract, base_dir or os.path.dirname(os.path.abspath(path)), lang)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Render a Uigwe contract as one self-contained HTML page.")
    ap.add_argument("contract")
    ap.add_argument("-o", "--output", help="output HTML file (default: standard output)")
    ap.add_argument("--lang", choices=sorted(LABELS), help="page language (default: from the project name)")
    ap.add_argument("--base-dir", help="directory that source paths are relative to (default: contract directory)")
    args = ap.parse_args(argv)
    try:
        out = render_file(args.contract, args.lang, args.base_dir)
    except (IOError, OSError, ValueError) as exc:
        print("uigwe render: cannot read contract: %s" % exc, file=sys.stderr)
        return 1
    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
