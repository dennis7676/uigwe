# Contract format (uigwe-contract/0.3)

The schema is `schema/contract.schema.json`. This page explains the fields and lists every checker rule.

## Chain

```
source file -> excerpt (verbatim quote) -> requirement (interpretation) -> constraint -> decision
                                                    \-> open item / hypothesis (what is not known)
```

## Top-level fields

| Field | Content |
|---|---|
| `contract_format` | Always `uigwe-contract/0.3`. Version 0.2 added the optional `walk` section, version 0.3 the optional `picture` section. Contracts marked 0.1 or 0.2 are rejected with `SCHEMA_ERROR`: change the value to `uigwe-contract/0.3`. A 0.2 contract needs no other change, because `picture` is optional. The question round fields are optional and kept under 0.3 |
| `meta` | Generation time and run id. Excluded from the hash |
| `version` | `number`, optional `previous_hash` (`sha256:...`), `changes` |
| `project` | `name`, `summary` |
| `sources` | Input files: `id` (`SRC-n`), relative `path`, `kind` (`prd`, `concept`, `answers`, `other`) |
| `excerpts` | `id` (`EX-n`), `source`, `location` (`line`, `column`, both 1-based, column in Unicode code points), `quote` |
| `user_types` | `id` (`UT-n`), `name`, `description`, `excerpts` |
| `requirements` | `id` (`REQ-n`), `priority`, `status` (`active`, `withdrawn`), `statement`, `interpretation`, `excerpts`, `user_types`, optional `asserts`, `assumed_numbers` |
| `constraints` | `id` (`CON-n`), `statement`, `derived_from` (requirements), `reasoning`, optional `excerpts`, `assumed_numbers` |
| `decisions` | `id` (`DEC-n`), `component`, `status` (`decided`, `discretion`, `proposed`), `title`, `choice`, `evidence` (excerpts), `addresses` (requirements or constraints), optional `bounds`, `rationale`, `resolves`, `applies_to`, `excluded_user_types`, `assumed_numbers`. See "Decided, proposed, open" below |
| `hypotheses` | `id` (`HYP-n`), `statement`, `basis`, `severity` (`critical`, `minor`), `status` (`unverified`, `confirmed`, `rejected`), `affects`, optional `check` (`small_test`), `open_item` |
| `open_items` | `id` (`OPEN-n`), `question`, `kind` (`options`, `blank`), `options`, `situation_report`, `severity`, `status` (`open`, `resolved`), `resolved_by`, `affects`, `conflict`, optional `anchor` and `option_effects` (see the picture section) |
| `operations` | `id` (`OP-n`), `name`, `kind` (`display`, `submit`, `async`), `for` (requirements), `states` |
| `design` | `asset_source` (`bundle`, `version`, `fallback`) and `handoff_points` (`id` `HAND-n`, `description`, `decisions`, optional `screens`: the `SCR` ids the hand-off is printed on) |
| `walk` | Optional. Walk step data, see below |
| `picture` | Optional. What the Illustrate page draws, see below |
| `rounds` | Optional. Question rounds, see below. Present (even empty) once rounds are in use |

## Decided, proposed, open

Every statement of the contract is one of three things, and the page shows which:

| What | How it is written | How the page shows it |
|---|---|---|
| In the source (settled) | A decision with status `decided`, with the excerpts that say it. `discretion` when the source fixes the outcome and leaves the means to the implementer, with `bounds` | Grey, plain |
| Filled in by the agent (a proposal open to correction) | A decision with status `proposed`, default `choice`, `rationale` and `rework` under the core-question policy. Includes tentative wording when the source explicitly leaves the decision open | Orange dashed mark and a numbered card |
| Not decided (a question) | An open item (`options` or `blank`) | Orange, "needs a choice" or "needs planning", with a card |

Split a decision when one part is in the source and another is not. Keep a requirement's goal (a decided decision) apart from whether it is reached (a hypothesis with a check).

## Required operation states

| Kind | States |
|---|---|
| `display` | `ready`, `empty`, `load_error` |
| `submit` | `success`, `validation_error`, `failure`, `duplicate` |
| `async` | `pending`, `success`, `failure`, `revisit` |

Each state is `{"ref": "<DEC|OPEN|HYP|REQ id>"}` or `{"not_applicable": "<reason>"}`.

## Checker rules

| Code | Meaning |
|---|---|
| `SCHEMA_ERROR` | The contract does not match the schema. Other rules are skipped |
| `DUPLICATE_ID` | An id is used twice |
| `DANGLING_REF` | A reference points to an id that does not exist or has the wrong kind. The message tells three cases apart: "is not made yet" when the id belongs to a section a later step writes (`walk` for `SCR`, `TASK`, `MIS` and the other Walk ids, `picture` for `STEP`, `FLOW`, `PART` and the other picture ids, `rounds` for `ANS`) and that section is still missing; "does not exist" when the section exists and has no such id, or the id is of another kind; and "is a X; this field takes ..." when the id exists but is of the wrong kind |
| `SOURCE_MISSING` | A source file cannot be read |
| `QUOTE_LOCATION_INVALID` | The line or column is outside the source |
| `ALTERED_QUOTE` | The quote differs from the source text at its location |
| `TRUNCATED_QUOTE` | The quote is exact but does not start or end at a sentence boundary |
| `USER_TYPE_UNSOURCED` | A user type has no excerpt |
| `USER_TYPE_UNCOVERED` | No active requirement covers a user type |
| `UNSOURCED_REQUIREMENT` | An active requirement has no excerpt |
| `UNLINKED_REQUIREMENT` | An active must requirement is not reached by any decision (directly or through a constraint), open item or hypothesis |
| `UNSUPPORTED_DECISION` | A decision has no existing evidence excerpt |
| `DISCRETION_WITHOUT_BOUNDS` | A discretion decision has no bounds |
| `UNSUPPORTED_NUMBER` | A number in a requirement statement, constraint statement or decision choice is not in the linked excerpts and is not declared in `assumed_numbers` |
| `REQUIREMENT_CONFLICT` | Two active requirements assert different values for one key, and no decision `resolves` both and no open item registers the `conflict` |
| `MISSING_STATE` | An operation does not account for a required state |
| `NARROWED_USER_TYPE` | A decision's `applies_to` leaves out user types that its requirements cover, without an exclusion backed by evidence |
| `UNSUPPORTED_EXCLUSION` | A user type exclusion has no evidence |
| `HYPOTHESIS_UNHANDLED` | A critical unverified hypothesis has neither a small test nor an open item |
| `OPEN_ITEM_INVALID` | An `options` item has fewer than two options, a `blank` item lists options or has no situation report, or a resolved item has no `resolved_by` |
| `DESIGN_ASSET_INCOMPLETE` | A bundle without a version, or no bundle without the default fallback |
| `PROPOSAL_WITHOUT_REASON` | A `proposed` decision has no `rationale` (why it is proposed and what no source says). A proposal needs no evidence excerpt |

Warning (does not fail the contract):

| Code | Meaning |
|---|---|
| `DECIDED_GUESS_WORD` | The `choice` of a `decided` decision contains a guess word (`보통`, `대개`, `대체로`, `아마`, `예상`, "usually", "typically", "probably", "expected"). Record the guessed part as an unverified hypothesis (see `procedure.md`, Step 1.7) |
| `PROPOSALS_OVER_CAP` | More than 12 decisions have status `proposed`, so the user is asked to confirm more than 12 proposals at once. Keep the ones the start scope depends on most and move the rest to the implementer or to a later round (see `procedure.md`, Step 1.9). The cap is `PROPOSAL_CAP` in `check_contract.py` |

If schema and rules pass but there is no active must requirement, the result is "insufficient input" (exit `2`).

Sentence boundaries for `TRUNCATED_QUOTE`: a quote starts at the start of a line (after an optional list, heading or blockquote marker), after `.`, `!`, `?` or `。` and whitespace, or after a table cell border `|`. It ends before the end of the line, after a terminator followed by whitespace, or before a table cell border.

## Walk section

The Walk step predicts the experience from components, not from the intent. Predictions made before building and observations made after building are separate lists.

```
user condition --+
components ------+--> task (states, transitions) --> prediction (path) --> intent verdict --> mismatch
(screens, data, permissions, timings, recoveries)                                        (small test | planning)
```

| Field | Content |
|---|---|
| `user_conditions` | `id` (`UC-n`), `user_type`, `start_situation`, `knows`, `does_not_know`, optional `device`, `basis` |
| `components.screens` | `id` (`SCR-n`), `name`, optional `description`, `basis`, and for the page: `step` (the `STEP-n` of `picture.service_flow` the screen belongs to) and `blocks` (concept blocks in order: `kind` `input`, `selection`, `list`, `action`, `notice` or `status`, a short `label`, and `open` with the `OPEN`, `HYP` or `MIS` id when the block is not decided, or the `proposed` `DEC` id when it is a proposal). A screen without `blocks` is printed as "not specified" with the question in its `basis` |
| `components.data` | `id` (`DATA-n`), `name`, optional `lifetime`, `basis` |
| `components.permissions` | `id` (`PERM-n`), `name`, `granted_to` (user types), `basis` |
| `components.timings` | `id` (`TIME-n`), `name`, `wait`, optional `duration` (`null` when unknown), `notice` (`says`, `screen`, `progress` `shown`/`not_shown`, `cancellable`, `can_leave`), `basis` |
| `components.recoveries` | `id` (`REC-n`), `name`, `kind` (`retry`, `edit`, `restart`, `contact`, `return_link`, `none`, `undecided`), `basis` |
| `tasks` | `id` (`TASK-n`), `name`, `goal`, `user_conditions`, `requirements`, `start`, `done`, optional `via` (ordered), `states`, `transitions` |
| `tasks[].states` | `id` (`ST-n`), `name`, `kind` (`start`, `step`, `waiting`, `away`, `done`, `failure`), optional `end`: `{"reason", "basis"}` for a deliberate end or `{"mismatch": "MIS-n"}` for a recorded gap |
| `tasks[].transitions` | `id` (`TR-n`), `from`, `to`, `actor` (`user`, `system`, `UT-n`), `action`, and `screen`, `data`, `permission`, `time`, `recovery`, each `{"ref": "<component id>"}` or `{"not_applicable": "<reason>"}` |
| `predictions` | `id` (`XP-n`), `task`, `user_condition`, `path` (ordered transitions), `scene`, `detail` (`situation`, `action`, `visible_response`, `hidden_behavior`, `wait`, `next_actions`, `result`, `verify`), `evidence`, `evidence_level` (`derived`, `hypothesis`), `hypotheses`, `intent` (`refs`, `verdict` `met`/`mismatch`/`unknown`, `mismatch`) |
| `mismatches` | `id` (`MIS-n`), `kind` (`options`, `blank`), `cause` (`requirement`, `design`, `implementation`, `user_hypothesis`), `severity`, `intent_refs`, `predictions`, `basis`, `scope` (tasks), optional `blocks_completion`, `status` (`open`, `resolved`, `accepted`), `handling` (`small_test` with `options` and `test`, or `planning` with a blank `open_item`), `resolved_by`, `question` (one sentence, the title of its card; without it the first sentence of `basis` is used) |
| `mismatches[].observations` | Optional. The observations (`OBS-n`) the mismatch records. A mismatch with observations is a build finding (see "Comparing the build" below) |
| `observations` | Post-build observations, see "Comparing the build" below. Not part of the contract hash |
| `build` | Optional. What the build was made from and what the implementer decided, see below. Not part of the contract hash |

`basis` lists contract ids (`EX`, `REQ`, `CON`, `DEC`, `HYP`, `OPEN`). A component whose basis contains a `HYP` or `OPEN` id is hypothesis-level.

Screen placement is optional. Use `components.frames` to register common layouts or interface areas as `{id, name, refs}` with `FRAME-n` ids. A screen can give a `frame` id, its documented `route`, or a `parent` screen id (`SCR-n`). `parent` represents containment. If the parent belongs to another frame, the tree shows a link to it. Whenever a placement field is present, give its evidence separately in `placement_refs`. Cite a verified excerpt, a decided decision grounded in verified excerpts, a proposed decision, or an open question. The last two are displayed as pending.

### Walk checker rules

| Code | Meaning |
|---|---|
| `TRANSITION_REF_MISSING` | A transition does not name one of screen, data, permission, time, recovery |
| `DONE_STATE_UNREACHABLE` | A done state cannot be reached from the start state |
| `TASK_CANNOT_COMPLETE` | For one user condition, no path goes from the start through the `via` states to a done state, using only transitions that user type (or the named actor) is permitted to do. Held, not reported, while an open critical mismatch with `blocks_completion` has the task in scope |
| `DEAD_END_STATE` | A reachable state with no way to a done state and no `end`. A state whose `end` names a mismatch is held. Not reported when no done state is reachable at all |
| `FAILURE_WITHOUT_RECOVERY` | The same for a state of kind `failure` |
| `WAIT_WITHOUT_NOTICE` | A timing with `wait: true` has no notice, or a transition into a waiting state has no timing |
| `EXPERIENCE_WITHOUT_EVIDENCE_LEVEL` | A prediction has no `evidence_level` |
| `EVIDENCE_LEVEL_MISMATCH` | `derived` with hypotheses or hypothesis-level components on the path or in the evidence, or `hypothesis` without any hypothesis named |
| `EXPERIENCE_INCOMPLETE` | A prediction lacks one of the `detail` fields or its evidence |
| `PATH_BROKEN` | A prediction's path is not a chain of the task's transitions |
| `INTENT_CONTRADICTED` | A prediction marked `met` ends in a state from which the task cannot be finished (without a deliberate end) |
| `MISMATCH_UNRECORDED` | A prediction with verdict `mismatch` names no mismatch |
| `TASK_UNLINKED` | A task is linked to no active must requirement |
| `CRITICAL_MISMATCH_UNHANDLED` | A critical open mismatch has no handling. Its scope stays on hold |
| `MISMATCH_HANDLING_INVALID` | `options` with planning, `blank` with a small test, a small test with fewer than two options, planning that points to a non-blank open item, or a resolved or accepted mismatch without `resolved_by` |

The text output and the `held` list in `--json` output show held findings. The summary lists held tasks: tasks in the scope of an open critical mismatch.

## Picture section

The page draws only what this section says. The renderer adds no line, sentence or name of its own. Write the pictures first, then fill this section with their material. Where no source says something (a product name, a retention period, a processing time, a clinic address), say so with `not_specified` or `undecided`; do not drop the picture.

| Field | Content |
|---|---|
| `facts` | Short marks on what kind of service this is, shown at the top (free, no account, mostly on phones). `label`, `refs` (`EX` or `DEC`, not a proposal) |
| `service_flow.lanes` | Role lanes. `id` (`LANE-n`), `label`, and either `user_types` (`UT-n`) or `system: true` |
| `service_flow.steps` | Steps of the whole service. `id` (`STEP-n`), `lane`, `kind` (`start`, `action`, `decision`, `wait`, `end`, `outside`), `label` (at most 16 characters in Korean, 28 in English), `refs` (`TASK`, `ST`, `TR`, `DEC`, `EX`). `outside` is a step outside the service, such as visiting the clinic, and needs an excerpt. Optional `criterion` (a step two or more lines leave: what decides the line, `DEC`, `EX`, or the `OPEN`/`HYP`/`MIS` that asks it), `notify` (an `end` step: how the user learns the result when no screen of the step or message to its lane shows it; a decision that the user is not told counts), `empty` (`screens`, `rules`, `storage`, `notices`: for a field the step has nothing in, the decision or excerpt that says it has none, or the question that asks it. A `proposed` decision that proposes "none" may be cited; the step is then judged with proposals) |
| `service_flow.edges` | `id` (`FLOW-n`), `from`, `to`, `kind` (`main`, `branch`, `return`; the `main` lines form the normal path, one path per role that starts on its own: each from its own `start` step in its lane to an `end` step, without shared steps), `label` (the condition; required on lines that leave a decision), optional `refs`. A line whose refs include a `HYP` or `OPEN` id or a proposal is drawn dashed (never thick), and a proposal it rests on is marked at the step it leads to. Connect steps only in an order a source gives; a step after the end of the normal path leaves from the end step and is drawn below it |
| `structure` | The four components `ui`, `design`, `structure`, `backend`. Each is a list of items: `id` (`PART-n`), `label`, `status` (`decided`, `proposed`, `open`, `not_specified`), optional `kind` (`part`, or `store` for stored data, drawn as a cylinder), `refs`, and for a store `retention` (`text`: how long it is kept, or `undecided`; `refs`: its source, or the open question that asks it). `proposed` cites the proposed decision; `open` and `not_specified` cite the question. `relations` between components: `from`, `to` (component names), `label` (the relation), `refs`. A design item whose refs include a `HAND` id is marked as handed to the design studio. Data a person holds that no source puts into the service is an `open` item, not a store |
| `channels` | Channels outside the service that data passes through (text message, email): `id` (`CH-n`), `label`, `refs` |
| `architecture` | Optional records `{id, mode, refs}`. The id names an existing screen, backend part, channel, flow step or Walk data item. The mode is `online` for digital service components and channels, or `offline` for manual work, physical materials and visits. Cite verified excerpts or decided decisions with verified evidence that support the mode. Omit an entry when the source leaves the mode open. The diagram labels the mode as needing confirmation. Existing contracts remain valid without this field |
| `data_flows` | One movement of data: `id` (`MOVE-n`), optional `data` (`DATA-n`), `from` and `to` (a `LANE`, a `PART` or a `CH` id), `label` (what is passed), `refs`, optional `kind` (`delete` for a movement that only removes data from the item it reaches). Draw writes as well as reads (a decision saved, a correction saved, a deletion to every store it removes from, marked `kind: delete`). Retention is a property of the store, not of the movement |
| `summaries` | The agent's summary of each picture: `service_flow`, `structure`, `data_flows`, `intent_links`, each a list of one or two sentences `{text, refs}`. A sentence has at most 60 characters, repeats only what its picture shows and nothing that is not in the sources or the contract, names no internal id, and does not state as settled what rests on a question or a proposal (a sentence citing a proposal says "proposal" or "제안"). `refs` cites what it repeats (`EX`, `REQ`, `CON`, `DEC`, `OPEN`, `HYP`, `MIS`, `TR`, `DATA`). The renderer prints it under the section title and the first sentence in the overview at the top, and adds the counts itself |
| `intent_links` | One line from intent to experience: `id` (`LINE-n`), `intent` (`label`, `refs` `REQ` or `EX`), `rule` (`label`, `refs` `DEC`, `CON`, `OPEN` or `HYP`), `experience` (`label`, `refs` `XP`), `alignment` (`aligned`, `conflict`, `unverified`, `blank`), `note` (one sentence), `refs` (`MIS`, `OPEN`, `HYP`). `aligned` only when the line rests on nothing open; `unverified` when it rests on a hypothesis or a proposal |

Questions in the picture:

- Every open question carries `anchor`: the step or line of `service_flow` where it is decided. An open mismatch that is settled through an open item (planning, or the one open item its predictions rest on) is the same question and is placed through that open item. Any other open mismatch carries its own `anchor`.
- A question with options carries `option_effects`: one sentence per option, in option order, on what the user goes through with that option. Describe, do not recommend.
- A flow step may carry `dialogue`, the id of a source excerpt that records words spoken at that step. A storyboard can display the excerpt verbatim.

`picture.entities` and `picture.relations` are optional. An entity has an `id` (`ENT-n`), a `name`, the known `identifier` field name if recorded, and optional `attributes` (main field names). The contract id is used for cross-references. Each relationship has an `id` (`REL-n`), `from` and `to` entity ids, a `label` and `refs`. A confirmed relationship needs `cardinality` (`1:1`, `1:N` or `N:M`), written in endpoint order. The counts express maximum multiplicity. Record `owner` (`from`, `to` or `none`) and `cascade_delete` (whether deleting `from` also deletes linked `to` records) when the source supports them. The refs follow the same evidence rule as screen placement. A proposed decision or open question marks the relation as pending and allows cardinality to be left open.

### Picture checker rules

These run only when `picture` is present.

| Code | Meaning |
|---|---|
| `PICTURE_UNSOURCED` | A fact, step, decided structure item, relation, channel or data movement has no refs; an `outside` step has no excerpt; an `open` structure item names no `OPEN` or `HYP` id |
| `PICTURE_LABEL_TOO_LONG` | A step label is longer than 16 characters (Korean) or 28 (other) |
| `FLOW_BRANCH_UNLABELED` | A line that leaves a decision step has no condition label |
| `FLOW_MAIN_BROKEN` | The `main` lines do not form one path from a `start` step to an `end` step for each role that starts on its own (none, a fork, two main lines into one step, a circle, a path that does not begin at a `start` step or stop at an `end` step, two paths that start in the same lane, or a main line off every path) |
| `STRUCTURE_INCOMPLETE` | One of `ui`, `design`, `structure`, `backend` is missing or empty. Write one `not_specified` item when no source says anything about it |
| `ARCHITECTURE_TARGET` | An architecture record repeats a target or refers to a part outside the backend component |
| `ARCHITECTURE_UNSOURCED` | An architecture mode cites an excerpt that did not verify, or a decision that is open to confirmation or lacks verified evidence |
| `SCREEN_PARENT_CYCLE` | Screen parent references form a cycle |
| `MODEL_UNSOURCED` | A screen placement lacks its own refs, or a frame, placement or data relationship cites a ref without verified evidence or pending status |
| `RELATION_CARDINALITY_MISSING` | A confirmed data relationship has no cardinality |
| `INTENT_LINK_UNEXPLAINED` | A `conflict` or `blank` line cites no `MIS` or `OPEN` id |
| `QUESTION_UNPLACED` | An open question has no `anchor` |
| `OPTION_EFFECTS_MISMATCH` | A question with options has a different number of `option_effects`, or a blank question has some |
| `PROPOSAL_SHOWN_AS_DECIDED` | A fact or a `decided` structure item rests on a proposal, a summary sentence cites a proposal without saying it is one, or a screen block names a decision that is not a proposal as not decided |
| `PROPOSAL_NOT_PICTURED` | A proposal is cited by no picture item (flow step or line, structure item, data movement, intent line, screen block), so the reader cannot see where it applies |
| `ALIGNED_ON_UNSETTLED` | An intent line marked `aligned` rests on an open question, an unchecked hypothesis or a proposal (in its refs or its rule), or its prediction rests on an open question |
| `INTENT_LINK_UNEXPLAINED` | Also: an `unverified` line cites no hypothesis and no proposal |
| `HYPOTHESIS_NOT_PICTURED` | An unchecked hypothesis, counted at the top of the page, has no intent line in picture 4 |
| `UNDECIDED_WITHOUT_QUESTION` | Something shown as not decided has no question: a `not_specified` item, a store whose retention is `undecided`, or a pictured screen without blocks whose basis names no `OPEN` or `HYP` |
| `RETENTION_UNSTATED` | A store has no `retention` |
| `SUMMARY_MISSING` | A picture (`service_flow`, `structure`, `data_flows`, `intent_links`) has no summary |
| `SUMMARY_TOO_LONG` | A summary has more than two sentences, a sentence is longer than 60 characters, or one entry holds two sentences |
| `SUMMARY_HAS_ID` | A summary sentence names an internal id (`DEC-3`) |
| `DANGLING_REF` | As elsewhere, also for lanes (`UT`), anchors, step `dialogue`, screen `step`, block `open`, architecture targets or refs, screen parents and frames, and data relationship endpoints |

Warning (does not fail the contract):

| Code | Meaning |
|---|---|
| `REQ_NOT_PICTURED` | An active must requirement is reached by no ref in `facts`, `service_flow`, `structure`, `data_flows` or `intent_links`. A decision reaches the requirements it addresses, a constraint the requirements it derives from, and an excerpt the requirements that cite it |
| `STORE_WITHOUT_INPUT` | A `decided` or `proposed` store has no movement that writes to it (a movement with `kind: delete` does not count) |
| `PARTICIPANT_UNCONNECTED` | A role lane (not the service lane) or a channel takes part in no data movement |

Warnings appear in the text output as `warning` lines and in `--json` output as `warnings`.

## Question rounds

Fields on open items, mismatches, decisions (proposals) and hypotheses:

| Field | Content |
|---|---|
| `display_number` | Optional on open items, mismatches, decisions and hypotheses: the number the page shows. Without it the number is computed from the whole ledger in id order, closed items included: questions (every open item, then every mismatch that is a question of its own), proposals (every proposed decision and every decision asked as a proposal in a round), hypotheses (unverified, with a check or with an open item). A closed item keeps its number; a new item takes the next free number. Explicit numbers are kept and the computed ones skip them |
| `importance` | `failure_impact`, `reach`, `change_cost`, each `high`, `medium` or `low`: the effect of a wrong answer on the user, how many other decisions rest on it, how hard it is to change after building. Required on every open question, proposal and unchecked hypothesis once `rounds` exists (`IMPORTANCE_MISSING`) |
| `depends_on` | `OPEN`, `DEC`, `HYP` or `MIS` ids that must be settled before this one is asked |
| `recommendation` | Open items only: one sentence on why the first option is recommended |

Order of a round (`scripts/next_questions.py`): a question waits on unsettled `depends_on` entries. With `start_policy: core_questions`, proposal defaults are available and the round asks only core questions. In a legacy contract, open proposals can be asked and critical questions come first. Askable items then sort by importance (high 3, medium 2, low 1, summed), followed by `failure_impact`, `reach`, `change_cost` and contract order. The first 3 are asked (`--budget`). Hypotheses are listed as checks.

`rounds[]`:

| Field | Content |
|---|---|
| `number` | 1, 2, ... The next round is the highest number plus one |
| `asked_version` | Contract version the questions were asked from (the form names it) |
| `version` | Contract version in which the answers are applied |
| `source` | The saved answer file (`SRC` id, kind `answers`) |
| `asked` | In form order: `question` (`OPEN`, `DEC` or `MIS` id) and `pictured` (picture items that pointed at it when it was asked, as `record_answers.py` lists them: flow steps and lines, component items, data movements, intent lines, screens, and the step or line it is placed on) |
| `answers` | `id` (`ANS-n`), `question`, `kind` (`option`, `none_fit`, `free`, `no_answer`), `option` (number, for `option`), `excerpts` (every field of the answer, empty fields included) |
| `changes` | `answer`, `decisions` (made or confirmed from it), `items` (what it changed), optional `note` |

The answer form is plain text: a head with `계약 버전` / `Contract version` and `회차` / `Round`, then one block per question starting `[답할 것 N]` / `[Item N]`, its options, and the field lines `고른 안:` / `Choice:`, `의견:` / `Comment:` (options and proposals) or `답:` / `Answer:` (blank questions). A field runs from its line to the next empty line, field, option or item. A choice is read as a format only: an option number, `맞는 안 없음` / `none fit`, empty, or anything else kept as written.

### Detail interview records

Set `mode: interview` on the round. Omit `mode` for the regular form. On a non-core open item, `interview_batch` marks it for the interview and orders newly added questions after existing batches. It requires an options question, an anchor, a recommendation and effects. `start_impact.level` is `other`. A question closed because of another decision keeps its number, points to that decision in `resolved_by` and explains why it was closed in `closure_reason`.

On an active interview, `asked_version` equals the current contract version. Append to `asked`, `answers` and `changes` as replies are applied, and add `version` after the user confirms the decisions. Each interview answer is `free` or `bulk_accept`. The latter records an explicit instruction to apply the recommendation. It cites the same reply words for every applicable question. Register the journal as kind `answers`, or `test_answers` for fictional test replies. A fact established by lookup belongs in `decisions` with its source excerpt as evidence.

`record_answers.py --single OPEN-N` appends to `interview-N.md` alongside the contract. Each Markdown entry has a metadata comment with the contract version, one-based sequence, question id, answer kind and UTF-8 byte count. The original bytes follow the comment. The source excerpt starts at column 1 on the following line. Use the existing contract convention for source line endings in excerpts (LF). The recorder rejects blank text and refuses a second reply at an occupied sequence. The current writer uses POSIX file locking.

The checker reports `INTERVIEW_QUESTION_INVALID` for incomplete interview question fields and `INTERVIEW_ROUND_INVALID` when the active round or the source disagrees with the contract. It verifies the recorded sequence, versions, answer kinds and excerpts against the journal, and checks that decisions cite those replies. A bulk decision must use the recommended option. The verified option supplies any numeric limit explicitly accepted with it.

### Round checker rules

The checker reads the saved answer file again and maps item N to the N-th `asked` question, so it does not rely on the answer record.

| Code | Meaning |
|---|---|
| `CLOSED_QUESTION_PICTURED` | A picture item, screen or summary sentence names a resolved open item or a resolved or accepted mismatch. Runs with or without rounds |
| `ANSWER_NOT_PICTURED` | A question answered in its latest round is settled by a decision, but an item in its `pictured` list does not cite that decision (or is gone) |
| `UNANSWERED_DECIDED` | A question is settled although every field of its answer is empty, or on "none fits" without a comment, or by a decision whose evidence does not cite the answer (field `evidence`) |
| `OPTION_NOT_CHOSEN` | The answer record says `option` but the file names another or no option, or a question answered with "none fits" or a comment is settled by a decision whose choice is one of the option texts |
| `NONE_FIT_NOT_PLANNING` | An answer says no option fits and the question is still open as a choice; it becomes `blank` with a situation report |
| `ROUND_CHANGE_UNRECORDED` | A decision cites an answer excerpt but the round's `changes` do not list it under that answer, or a round with answers has no `source` or `version`, or the version did not go up |
| `IMPORTANCE_MISSING` | `rounds` exists and an open question, proposal or unchecked hypothesis has no `importance` |
| `DEPENDENCY_CYCLE` | `depends_on` forms a circle |
| `DISPLAY_NUMBER_DUPLICATE` | Two questions, two proposals or two hypotheses show the same number (field `display_number`). Runs with or without rounds |
| `ALTERED_QUOTE` | As elsewhere: an answer excerpt differs from the saved answer file |
| `DANGLING_REF` | As elsewhere, also for `depends_on`, rounds, answers and changes |

Warning:

| Code | Meaning |
|---|---|
| `CHILD_BEFORE_PARENT` | An item is settled while something in its `depends_on` is still open (field: the upper item) |

Intent lines are judged again after the answers: a line that rested on a question can be `aligned` only when its rule is a decision with evidence (a proposal keeps `ALIGNED_ON_UNSETTLED`). The page marks decisions listed in the `changes` of the round applied in the current version as "newly decided", in the section "To answer now", on picture 4 and in the evidence.

## Where building may start (`scripts/start_scope.py`)

The script reads the contract only; it adds no business rule. A step is a step of `picture.service_flow`. It is linked to its `refs`; the questions whose `anchor` is the step or a line that leaves it; the proposals in the `refs` of the lines into it; the screens whose `step` is the step (their `basis` and block `open`); the component items of picture 2 that cite one of these screens, a decided decision of the step or a data item its transitions carry; the parts listed below; and everything these wait on through `depends_on`.

A failure state (`walk.tasks[].states[]`) may carry `notify` the same way as an `end` step.

Parts an implementer needs, per step (each is settled, registered as a question, proposal or hypothesis, or blank):

| Part | Where it comes from |
|---|---|
| Screen states | For each screen of the step, the required states of the operations (the state table above) whose ref is in the screen's basis or blocks. A screen with a `list` block and no `display` operation needs `empty` and `load_error`: blank unless an operation covers them |
| Recovery | For each transition of the step into a `failure` state: its recovery component (kind other than `undecided`, or a basis with an open item), or the state's `end` |
| Retention | For each data movement of picture 3 that cites a transition of the step, leaves from the step's lane (or from a component item on the service lane) and writes to a store, and for each later hop of such a movement through a processing item (below): the store's `retention` |
| Notice | A timing with `wait: true` whose notice is shown on a screen of the step (or, without a screen, whose transitions the step cites): `notice.says`. A movement to a channel made by the step (by transition, or by a shared decision when it cites none): what the message carries |
| Retention (read) | A store the step reads by a movement to its lane (or, on the service lane, to an item), also through a channel the store feeds (a shared link) or through a processing item (below): the store's `retention` |
| Branch criterion | A step that two or more lines leave, one of them labelled: the step's `criterion` |
| Way in | A line into the step whose `refs` hold an open question, proposal or hypothesis |
| Result | An `end` step, and each transition of the step into a `failure` state: `notify`, else the screens of the step and of its transitions (open when their basis or a notice or status block rests on something open), else a message from a channel to the step's lane that shares a decided decision with the step, else (failure) its open mismatch |
| Empty field | Screens (own, of its transitions, or, with neither, a screen whose basis is a decided decision of the step), rules (decided decisions), storage and processing (component items that are the step's own work), notices (notice entries and notice or status blocks of those screens): when one is empty, the step's `empty` entry; without one the field is "not decided". Screens and notices are not needed on the service's own lane |

An item of storage and processing that other steps write to or read from, and this step does not, is listed as the work of those steps (`others_work`), not as this step's work.

When the flow has more than one normal path (one per role that starts on its own), "the normal path" below means all of them. A line of one path never makes a step of another path an input; a store one path writes and another reads does.

What a step takes from other steps (`inputs`): the step a line of picture 1 comes from (when lines of the normal path come in, only they count; lines back do not count; a step outside the service is looked through to the step before it), the step that owns a screen the step uses, and a step that writes a store the step reads or writes (who that is: below). The order of `service_flow.steps`, `edges` and `lanes` takes no part in it: the verdicts of a contract do not change when those lists are reordered.

- **Before and after.** Step A comes before step B when A reaches B along lines that are not lines back and B does not reach A. Inside a loop of such lines, and between two branches that leave one earlier step, the normal path comes first, then the lower id. Two steps that no step reaches both of (the paths of two roles that start on their own) are in no order.
- **Who a step takes a store from.** The writers of a store are the steps that write to it. The writers with no other writer before them make it; each role whose path writes it first makes it. Two rules, one for reading and one for writing:
  - A step that reads the store takes it from every other writer that does not come after it: the writers on its own path before it and the writers on the path of every other role, not only the first one. This holds whether or not the step also writes to the store; writing to a store does not remove what the step reads from it.
  - A step that writes to the store and does not read it: a step that makes the store takes it from no one, and a step that writes after a maker on its own path takes it from the makers before it.
  A step reads a store when a movement of picture 3 brings data from it to the step (see `reads_of`). When a role's step and another role's step each read a store the other writes, they wait on each other (below).
- **Deletions.** A movement with `kind: delete` removes data and makes nothing. A step whose only movements to a store are deletions is not one of its writers: a step that reads the store does not wait for it, and the deleting step takes the store from every writer that does not come after it, as a reader does. The deletion still counts as the step's use of the store (the Retention part, storage and processing). A movement without `kind` is a write, as before.
- **Hops through a processing item.** A movement belongs to a step when it cites one of the step's transitions, or cites none and shares a decision with the step, and leaves from the step's lane (or, on the service lane, from a component item). For a step of a role, a movement that leaves a processing item (a component item that is not a store) which one of the step's movements reaches is the step's next hop when it cites one of the step's transitions, carries the same `data` as the movement before it, or cites no transition and shares a decision with the step; the hops go on through further processing items. So a role's step that writes through a processing item writes the store it reaches, and a role's step that receives data from a processing item reads every store whose data reaches that item by such hops. A hop that cites only transitions of other steps is not the step's. The hops are followed for each item and `data` they reach, so an item reached again with other data is followed again and a loop of items ends; the order of `data_flows` does not change what a step writes or reads.
- **Not an input.** A step that comes after this step is never its input: a screen or store a step shares with a later step is that step's work.
- **Steps that wait on each other.** Inputs across roles can form a circle (one role's step reads a store the other role makes, and the other way round). `start_scope.py` lists each circle in `input_cycles` and prints it on one line. The steps of a circle are judged as one group: when one of them waits, all of them wait, and a step held on its own does not list the others of its group as earlier steps.

With `start_policy: core_questions`, `answer` is "needs an answer first" for a linked core question or unregistered blank. `after` is "build after an earlier step" when an input is held. `proposed` is "build with proposals" when the step can start with linked defaults. `ready` is "can be built now" when the step can start without proposal defaults. Both `ready` and `proposed` count in `steps_ready` and `ready_steps`. `outside` steps are listed separately.

Legacy contracts add `choose` ("build after a choice") and `confirm` ("build after confirming") and count only `ready` as startable.

`unlock` lists every open question that touches a step (it is a reason of the step or of a step it takes from): `touches` (steps), `releases` (steps that would be `ready` if that question alone were answered) and the steps. `unlock_sentence` is the sentence for the first row (most releases, then most steps touched, then the lower number). `next_questions.py` does not use it. `held_tasks` is the list of tasks in the scope of an open critical mismatch; `check_contract.py` takes it from this script.

`--json` adds, for every task, the steps that can be built now with their screens, states, rules (with their source quotes), storage, movements, notices and parts; the steps left out with their reasons; and the verification contract: one check per done state, per failure state and per intent line of picture 4 that rests on a prediction of the task, each with its basis, its source quotes, the steps it needs and whether it can be checked now.

## Hand-off (`scripts/build_handoff.py`, `scripts/check_handoff.py`)

### Core questions and the implementer probe

| Field | Content |
|---|---|
| `start_policy` | New contracts use `core_questions`. A legacy contract without this field keeps the old choice and confirmation holds and does not require `start_impact`. Hand-off generation in both policies requires an implementer probe record. |
| `start_impact` | On the primary `open_items[]` or standalone `walk.mismatches[]` entry for an open question. `level` is `core` when an answer changes a screen or storage structure (a new field or state of stored data counts; a value of a field that already exists does not), `other` otherwise. `reason` says what changes or remains the same. An open question without a classification in a new contract fails `QUESTION_START_IMPACT_MISSING` and is treated as core in a scope preview. A joined mismatch uses the primary question's classification. |
| `default_proposal` | Optional link from a non-core open item to an open proposal. A core question or a link to anything other than an open proposal raises `QUESTION_DEFAULT_INVALID`. |
| `decisions[].rework` | Scope to implement again if a proposal changes. New contracts and probe-derived proposals require `choice`, `rationale`, and `rework`. Blank values raise `PROPOSAL_DETAIL_MISSING`. |
| `decisions[].steps` | Optional explicit service-flow step ids where a proposal applies, alongside its existing picture references. |
| `probe_sources` | On a decision or open item. Each `{run, finding}` identifies a probe run and the finding's one-based position. Retain this source when the decision is confirmed or the question is closed. |
| `implementer_probe` | `{run, input_hash, findings, contract_hash}`, optional `ready_steps`, `set_aside`, `previous_runs`. `input_hash` is the hash printed in the tested draft. `findings` is the ordered list of missing decisions, or an explicit empty list. `contract_hash` binds the record to the verified planning body after registering the results. The checker raises `PROBE_FINDING_UNREGISTERED` if any position lacks exactly one registration in a decision, core question or detail interview question, or a registration names a non-existent position for the run. Optional `ready_steps` records the scope of the tested draft (an empty list when no step could start), and `previous_runs` retains earlier receipts. Run references must be unique. Optional `set_aside` lists findings that are not asked: `{finding, kind, reason}` with `kind` `draft` (about the draft itself) or `held_step` (a non-core decision on steps outside `ready_steps`, with those `steps`). A set-aside entry counts as the finding's registration. `PROBE_SET_ASIDE_INVALID`: a `held_step` entry names no step, or names a step in `ready_steps`. Warning `PROBE_QUESTION_OFF_SCOPE`: an open detail interview question taken from a probe is placed (its `anchor`, or the step a `FLOW` anchor leaves) on a step outside that probe's `ready_steps` |

For registration steps and freshness rules, see [Implementer probe](procedure.md#implementer-probe).

`handoff.json` (format `uigwe-handoff/0.1`): `contract` (`name`, `version`, `hash`), `lang`, `rules`, `discretion` (`may`, `may_not`, the `discretion` decisions and the form to list what the implementer decided), `verdicts`, `steps_judged`, `steps_total`, `outside` (steps outside the service, not built), `sentence`, `unlock`, `unlock_sentence`, `held_tasks`, `scope` and `excluded` (as in `start_scope.py --json`), `decisions` (decided and discretion, with evidence quotes), `proposals` (status `proposed`), `hypotheses` (status `unverified`), `design_studio` (asset source and hand-off points with their screens), `verification_note`, `return_form`, `ids`. `handoff.md` is the same content for a person; its text names no internal id, and the id table at the end does.

The example probe drafts carry `draft: true` in JSON and an explicit draft notice in Markdown. `check_handoff.py` checks their structure. The `build_handoff.py` command writes the actual hand-off only after checking the probe record.

| Code | Meaning |
|---|---|
| `HANDOFF_STALE` | The hand-off names another contract version or hash than the current contract (item `contract`), or `handoff.md` does not name the hash of `handoff.json` (item `markdown`) |
| `HELD_IN_SCOPE` | A step in scope is held (field `verdict`), or a task with held work is in scope as a whole (field `whole`) |
| `INDEPENDENT_HELD` | A step left out can start (field `verdict`), or a step is incorrectly recorded as held (field `held`) |
| `HANDOFF_PROPOSALS_MISMATCH` | An in-scope step's proposals, defaults, or rework differ from the contract |
| `PROPOSAL_AS_DECISION` | A proposal is listed as a decision or as a rule of a step, or a proposal or unchecked hypothesis is recorded with another status |
| `HIDDEN_DECISION` | A step (any step of the contract) has a part (field: its kind) that the contract leaves blank with no question, or a step in scope has a part that the hand-off leaves empty or "not decided" |
| `HANDOFF_HAS_ID` | The text of `handoff.md` names an internal id outside its id table |
| `HANDOFF_COUNT_MISMATCH` | The steps in scope, left out and outside the service are not every step of the contract once (item `steps`), the verdict counts do not add up to the steps listed (item `verdicts`), `steps_total` is not the number of steps (item `total`), or `handoff.md` lists another number of steps (item `markdown`) |

## Comparing the build (`scripts/record_observations.py`, `scripts/compare_build.py`)

The comparison reads the contract and its build layer. The build layer is `walk.observations`, `walk.build` and the mismatches that list observations. It is left out of the canonical hash, so recording an observation does not change the hash of the contract it observed.

`proposal_review` in the comparison lists the proposal display number, default, affected in-scope steps and rework. The list identifies defaults specified for the build. Confirm which defaults the build used during review.

An observation (`walk.observations[]`):

| Field | Content |
|---|---|
| `id` | `OBS-n` |
| `check` | What was observed: `kind` `done` or `failure` with `task` and `state`, `experience` with `task` and `line` (the checks of the verification contract of the hand-off), `prediction` with `prediction` (a prediction no experience line carries), or `extra` with `target` (a held step `STEP-n` or a proposal `DEC-n`) or `feature` (something the contract does not have) |
| `prediction` | The prediction the observation is compared with (filled in for experience lines) |
| `user_condition` | The `UC-n` of the walk the check was tried as |
| `input` | Input and data state |
| `note` | What was seen, one or two sentences |
| `evidence` | References to captures, logs or test output (file names). The content stays outside the repository |
| `source` | `implementation` (the agent or the implementer looked at the build) or `user_test` (a person using it). Feelings, satisfaction and worry only with `user_test` |
| `contract` | `version` and `hash` of the contract observed |
| `handoff` | Hash of the `handoff.json` the build was made from |
| `trials` | Times the check was tried in this condition (default 1). The text output prints it; one observation is not the experience of every user |
| `contract_result` | `complies` or `violates`: written by the agent that records the observation. The script does not read the note |
| `purpose_result` | `met`, `not_met` or `unknown` |
| `prediction_result` | `same` or `differs` |
| `correction` | With `differs`: the corrected basis of the prediction, `evidence_level` (`derived`, `hypothesis`, `implementation`, `user_test`), optional `hypotheses`, `note` |
| `mismatch` | The `MIS-n` that records a violation, a design gap or something built outside the scope |

`walk.build`: `handoff` (hash), `virtual` (made-up material), `assumed_released` (only with `virtual`: steps the made-up build treats as in scope), `note`, `tasks_done` (tasks recorded as checked to the end), `implementer_decisions` (`IMPL-n`, `text`, `area`, optional `step` and `mismatch`). The areas `library`, `storage_structure`, `communication` and `file_layout` are what the hand-off leaves to the implementer; `wording`, `waiting`, `failure`, `retention`, `visibility` and `other` are not, and are recorded like something built outside the scope.

`record_observations.py form` prints a plain text form with one block per check (and per prediction no line carries), a block for something built outside the scope and one for what the implementer decided. `record_observations.py record` refuses a form made for another contract version or hash, leaves out blocks whose "seen" field is empty, copies every field as written and maps only the fixed words of the closed fields.

Verdicts of `compare_build.py`, per check of the verification contract:

| Verdict | Values | From |
|---|---|---|
| Contract | `complies`, `violates`, `unobserved` | `contract_result` of the observations that count (with evidence, of this contract version): `violates` when one violates |
| Purpose | `met`, `not_met`, `unknown` | `purpose_result`, linked to the intent lines of picture 4 (the line itself, or the lines whose prediction ends in the done or failure state). A line that is `unverified` or whose prediction is at hypothesis level needs a user observation: implementation observations alone give `unknown` |

A corrected prediction counts with its corrected level, and the checks that rest on it are judged again (`rejudged`). Per task: checks, observed, complying, met; a task with an unobserved check is not "checked to the end".

Classes of findings and where they go back to:

| Class | When | Goes back to |
|---|---|---|
| Contract violation | `contract_result: violates` | The implementer. A mismatch with `cause: implementation` that lists the observation. It is not a question and holds no scope |
| Design gap | `complies` and `purpose_result: not_met` | The contract. A mismatch with `cause: design` or `requirement` that lists the observation; it is asked on its own (with `question`, `anchor`, `importance`) and `next_questions.py` puts it in the next round |
| Prediction corrected | `prediction_result: differs` without a violation | The prediction's basis (`correction`); the verdicts that rested on it are given again |
| Built outside the scope | `check.kind: extra`, or an implementer decision outside the hand-off's discretion | Removed from the build or asked whether it joins the contract. A mismatch with `cause: implementation`, recorded like something missing |

Record rules (`compare_build.py`, also reported by `check_contract.py` when the contract has observations):

| Code | Meaning |
|---|---|
| `OBS_WITHOUT_EVIDENCE` | An observation names no capture, log or test output. It does not count |
| `OBS_FEELING_IN_IMPLEMENTATION` | An implementation observation contains a word of the feeling list (Korean and English, in `compare_build.py`) |
| `OBS_OTHER_VERSION` | An observation names another contract version or hash than the current contract. It does not count |
| `OBS_MISMATCH_UNRECORDED` | An observation that violates the contract has no mismatch with cause implementation that lists it |
| `OBS_DESIGN_GAP_MISRECORDED` | An observation complies and its purpose is not met, and no mismatch with cause design or requirement lists it (also when it is recorded as an implementation fault) |
| `OBS_PREDICTION_NOT_CORRECTED` | An observation differs from its prediction, and its correction is missing or keeps the same evidence level and hypotheses |
| `OBS_TASK_DONE_UNOBSERVED` | A task in `build.tasks_done` has a check without an observation |
| `OBS_EXTRA_UNRECORDED` | Something built outside the scope, or an implementer decision outside the discretion, has no mismatch with cause implementation |
| `OBS_EXTRA_INVALID` | An `extra` observation names a step in the scope, a decision that is not a proposal, or nothing |
| `OBS_PURPOSE_NEEDS_USER` | An implementation observation records `met` on a check whose intent line needs a user observation, and no user test records it met |
| `OBS_SCOPE_ASSUMED` | `assumed_released` without `virtual: true` |

The script cannot tell whether a note is true, whether the evidence shows what the note says, or whether the recorded results are a fair reading of the note.

## What the checker cannot see

- Whether an interpretation or decision is a fair reading of its excerpts. A cited excerpt can still be misread.
- Conflicts that are not written as `asserts` with a shared key.
- Domain states beyond the generic list above (for example "not selected in the lottery").
- User types the PRD implies but the contract never lists.
- Whether a prediction is a fair reading of its components, and whether the task list covers every way a user can use the service.
- Whether a decision is a fair reading of the answer it cites, and whether the importance values are right.
- Whether the picture section draws the service fairly. The rules check sources and shape, not that the flow is the one the user means.
- Korean (or any) sentences that end without punctuation in the middle of a line: the checker cannot tell where they end and reports a quote that stops there as truncated.

## Format changes and compatibility

| Change | Compatibility |
|---|---|
| A flow may have one normal path per role that starts on its own (several `main` chains, each from a `start` step in its own lane to an `end` step) | A flow with one `main` chain is read as before; every existing contract passes unchanged. The page draws every path in its lane with the same thick line. `start_scope.py` keeps the paths apart, so a step of one path waits on another path only through a store or screen it takes from it, whatever the order of the step list. The page numbers the paths one after another (the numbers `start_scope.py` gives) and shows every path in the briefing strip, the storyboard, the narrow flowchart, the normal path list and the backend map; only a step no start leads to is shown as not reached |
| `start_scope.py` judgment gets `input_cycles` | A new list in `start_scope.py` judgment and `--json`, empty for every existing contract; `handoff.json` does not carry it. The check results and the per-step verdicts of the 30 existing contracts in `evals/cases/` are unchanged. The inputs and reasons are not: a step that reads a store now takes it from every other writer that does not come after it, on any role's path, not only from the last one, so 17 of the 30 contracts get extra inputs and reasons at 33 steps in all. For those contracts the `scope()` result, the `--json` output and the generated `handoff.json` differ too, and the `unlock` result of the good contract in `evals/cases/multi-step-application/` changes |
| `data_flows[].kind: delete` | Optional. A movement without `kind` is a write, as before, so the verdicts of contracts that do not use it do not change. With it, the deleting step stops being a writer of the store for the steps that read it, and `STORE_WITHOUT_INPUT` no longer counts the deletion as an input |
| `start_scope.py` follows a role's movement through processing items (component items that are not stores) | Only contracts with a movement from a role's lane to a processing item, or from a processing item to a role's lane, are read differently; none of the 30 contracts in `evals/cases/` and the contract in `examples/pet-vaccination-ko/` has one, and their `start_scope.py` text and `--json` output are byte for byte the same as before |
| `implementer_probe.set_aside` | Optional. A record without it is checked as before, and its findings still need a decision, core question or detail question each |
| `DANGLING_REF` messages tell "not made yet" from "does not exist" and from "wrong kind" | Code, item and field are unchanged; only the message text differs |

## Canonical hash

`scripts/canonicalize.py` removes `meta`, `implementer_probe` and the build layer (`walk.observations`, `walk.build`, mismatches with `observations`), sorts lists of objects by id and lists of id references, sorts keys, and hashes the compact UTF-8 JSON with SHA-256. The order of `options`, `changes`, prediction `path`, task `via` and round `asked` is kept because it carries meaning.

### Optional option outcomes

`open_items[].option_outcomes` and `walk.mismatches[].option_outcomes` have one entry per option, in option order. Each entry requires `storage` and `screens` (nonblank strings, up to 1000 characters), `raises` and `adds_steps` (arrays, up to 30 nonblank strings of up to 500 characters). `raises` entries are question sentences or existing OPEN/MIS ids; ids must exist and must not belong to the declaring question's own question unit (`OPTION_OUTCOMES_INVALID`). `adds_steps` names work unique to the option; these are not existing step ids or a substitute for a candidate design.

`start_scope.option_judgments` settles the selected question and reopens declared question ids. A new sentence conservatively opens a core blank at the selected question's anchor. It reports additional existing startable steps, excluding outside steps. Additional work remains unassessed. Missing outcomes keep the original question-level assumption, visibly marked as unavailable per option. These fields do not change the current contract's step verdicts.

### Optional application history

Form rounds may carry `pending_agent` (ANS ids of recorded answers that remain unsettled) and `agent_review` (strings naming places the agent must rewrite). A pending "none fit" answer keeps its existing question until the agent handles it; the legacy manual workflow still requires conversion to a blank. `previous_questions` records question ids available before application. `previous_scope` records in-service step `{id, label, verdict, reasons}` entries from the previous judgment for the next page's change summary. No delta is inferred when this snapshot is absent.

Intent links, predictions and entity relations may carry `review_pending: true` after mechanical reference replacement. The item's id must appear before a colon in a round's `agent_review` entry. Such an intent link stays unverified; a prediction can retain hypothesis status after its last question is replaced by decision evidence; an entity relation can retain an unstated cardinality. These markers record unfinished interpretation, not confirmation. Clear the marker and update the content after agent review. Other reference, evidence and schema checks remain active.

Exported multiline fields indent every continuation line with two spaces. The recorder preserves these lines in its excerpt, including blank lines and text resembling field or item markers. Existing unindented forms retain their format. A selected outcome is applied; newly raised question sentences are preserved in the round's optional `pending_followups` string array, and additional work in `pending_work`. They are explicitly unassessed on the opening page and scope section. The agent authors their importance and design metadata, then clears the corresponding pending entries. Existing question ids are reopened automatically. Their previous `resolved_by` decisions are listed in `agent_review`, including decisions made earlier in the same round; decision status is left unchanged for agent review. Counts in the applied contract cover existing steps; the option preview remains a conservative conditional calculation.
