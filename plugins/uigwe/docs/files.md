# Files and hand edits

Paths start at the plugin folder unless the row says otherwise.

| Path | Content |
|---|---|
| `skills/uigwe/SKILL.md` | The procedure the agent follows: step order, commands, where to stop and ask |
| `docs/procedure.md` | The rules for writing each part of the contract, one section per step |
| `docs/contract-format.md` | Every field of the contract, the hand-off and the build layer, and the checker rules |
| `docs/checks.md` | What each script reports, and the exit codes of every script |
| `docs/page.md` | What the page shows |
| `docs/walkthrough.md` | One case from PRD to build comparison |
| `docs/files.md` | This file |
| `schema/contract.schema.json` | Contract format (JSON Schema) |
| `scripts/main.py` | The demo on a made-up plan, and the settings of one computer |
| `scripts/settings.py` | Reads and writes the settings file. `defaults.json` holds the default values and `example.json` names the two demo cases |
| `scripts/check_contract.py` | Deterministic checker (exit `0` pass, `1` violations, `2` insufficient input) |
| `scripts/canonicalize.py` | Canonical serialization and hash |
| `scripts/render_contract.py` | Self-contained HTML page (Illustrate); with `-o` it prints nothing |
| `scripts/render_briefing.py`, `scripts/render_briefing_style.py` | The opening decision sheet and its hairline styling |
| `scripts/render_question_opening.py`, `scripts/question_opening_style.py` | Current-round question layout and responsive styles |
| `scripts/question_map.py`, `scripts/question_map_words.py` | Per-question step states, counts and bilingual map wording |
| `scripts/question_map_layout.py`, `scripts/korean_particles.py` | Task-row sizing and folding estimates, Korean spoken-number particles |
| `scripts/render_question_map.py`, `scripts/render_question_choices.py` | Task bars, actual connections, answer cards and supporting evidence |
| `scripts/render_executive.py`, `scripts/render_architecture.py` | Screen models and storyboard scenes, and the backend architecture in picture 2 |
| `scripts/render_information_models.py` | Optional screen tree and data relationship diagram |
| `scripts/architecture_graph.py` | The boxes and evidence-backed connections used by the backend architecture |
| `scripts/next_questions.py` | The questions of this round and the answer form |
| `scripts/apply_answers.py`, `scripts/answer_application.py` | Apply uncommented option answers after validation, preserving the previous contract and manual follow-ups |
| `scripts/round_interaction.py` | Offline answer controls, local storage and text export |
| `scripts/option_outcomes.py` | Validate declared per-option consequences and prepare scope simulations |
| `scripts/round_history.py` | Round decisions and recorded scope changes on the opening page |
| `scripts/record_answers.py` | Save a filled answer form word for word and cut it into excerpts; it prints only the paths and hashes of the two files it writes |
| `scripts/interview_round.py` | Detail question selection and append-only interview replies |
| `scripts/question_round.py` | Round order, answer form, form reading and display numbers shared by the scripts |
| `scripts/start_scope.py` | Where building may start: verdicts per task and step, the scope, what is left out, the verification contract |
| `scripts/render_scope.py` | The page section "Where building may start" (drawing only; the verdicts come from `start_scope.py`) |
| `scripts/flow_sections.py` | Matches service-flow steps and screens to Walk tasks for the HTML page |
| `scripts/build_handoff.py` | The implementer's hand-off, `handoff.md` and `handoff.json` |
| `scripts/probe_record.py` | Probe registration and hand-off freshness checks |
| `scripts/check_handoff.py` | Check a hand-off against the current contract |
| `scripts/record_observations.py` | The observation form for a build, and moving a filled form into the contract |
| `scripts/compare_build.py` | Compare the build with the contract: two verdicts per check, four classes of findings |
| `scripts/render_build.py` | The page section "Build result" (drawing only) |
| `examples/` | Rendered pages of the eval contracts and the hand-offs of the two round-2 contracts; `examples/pet-vaccination-ko/` holds one small finished contract outside the eval cases (PRD, contract, page) |
| `evals/README.md` | The eval cases and the problems planted in them |
| `evals/cases/` | Eval cases: PRD, answers, expected results, good and defective contracts |
| `evals/implementer-probe.md` | Historical probe instruction used for the recorded evaluations |
| `evals/probe-results/` | The items the implementer listed in that test, classified by cause and handling |
| `tests/` at the repository root | unittest suite |

## Editing the contract by hand

The agent writes and changes the contract. To change it, the recommended way is to tell the agent what to change, so that it raises the version, records the previous hash and runs the checks again. If you edit `contract.json` yourself, this is what the scripts do:

- Run `python3 scripts/check_contract.py contract.json` again. It reports a quote that no longer matches its source character for character (`ALTERED_QUOTE`) and every other rule the edit breaks. It does not compare the contract with an earlier version.
- `apply_answers.py` raises the version and records the previous contract hash after validating an automatic answer revision. For manual edits, raise the number and preserve the hash yourself (`python3 scripts/canonicalize.py contract.json`, before editing). The checker matches versions against answer forms and question rounds.
- A change to the canonical planning body invalidates the probe record, hand-off and observation form. See [Canonical hash](contract-format.md#canonical-hash) for the fields and ordering covered by the hash.
- An answer form is refused by `record_answers.py` only when its contract version or round differs from the contract's. It does not compare hashes, so a form made before an edit that kept the version number is still accepted.
- Render the page again; it shows what the contract says now.
