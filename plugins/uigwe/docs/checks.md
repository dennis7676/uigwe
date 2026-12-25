# What the scripts report

Read when a script prints a violation or a warning and you need to know what it means, or before you tell the user what a pass does and does not show. The rules of `check_contract.py` are also listed with their codes in `contract-format.md`.

## Exit codes of the checker

```sh
python3 "$UIGWE/scripts/check_contract.py" path/to/contract.json
python3 "$UIGWE/scripts/canonicalize.py" path/to/contract.json
```

- Exit `0`: no violations. Exit `1`: fix every reported violation and run again. Exit `2`: no active must requirement; report "insufficient input" to the user instead of continuing.
- A pass means the record is consistent and quotes are exact. It does not mean the interpretation is right; show the requirements and their excerpts to the user.
- Record the hash from `canonicalize.py` in `version.previous_hash` of the next version.

## Proposal cap (`check_contract.py`)

A warning, not a violation: the exit code does not change. `PROPOSALS_OVER_CAP` is printed when more than 12 decisions have status `proposed`, so the user would be asked to confirm more than 12 proposals at once. The cap is the constant `PROPOSAL_CAP` in `check_contract.py`. Keep the proposals the start scope depends on most and move the rest to the implementer or to a later round, as [Step 1.9 of the procedure](procedure.md#step-1-uncover) says. The warning counts proposals only. It cannot judge whether the kept ones are the right ones.

## Exit codes of every script

Read from the scripts and fixed by a test (`tests/test_g.py`): each row is run and must end with its code.

| Script | Exit | When |
|---|---|---|
| `check_contract.py` | `0` | No violation |
| `check_contract.py` | `1` | Violations (schema errors included), or the contract cannot be read |
| `check_contract.py` | `2` | No active must requirement: insufficient input |
| `canonicalize.py` | `0` | The hash (or with `--print` the canonical JSON) is printed |
| `canonicalize.py` | `1` | The contract cannot be read (Python prints the error) |
| `render_contract.py` | `0` | The page is written to the `-o` file (nothing is printed) or, without `-o`, printed |
| `render_contract.py` | `1` | The contract cannot be read |
| `next_questions.py` | `0` | The round, the form (`--form`) or the JSON (`--json`) is printed |
| `next_questions.py` | `1` | The contract cannot be read |
| `record_answers.py` | `0` | The two files are saved (or were already saved with the same text); their paths and hashes are printed |
| `record_answers.py` | `1` | The form is for another contract version or round, has an item the round does not ask, a saved file has other text, or a file cannot be read |
| `start_scope.py` | `0` | The judgment is printed, also when no step can be built now |
| `start_scope.py` | `1` | The contract cannot be read |
| `build_handoff.py` | `0` | The hand-off files are written, or `--probe-input` prints a draft |
| `build_handoff.py` | `1` | The contract cannot be read, fails validation, or has unregistered probe findings |
| `build_handoff.py` | `2` | `PROBE_MISSING`: no implementer probe record |
| `build_handoff.py` | `3` | `PROBE_STALE`: the probe record names another hash |
| `check_handoff.py` | `0` | No violation |
| `check_handoff.py` | `1` | Violations (a hand-off of another contract version or hash included), or a file cannot be read |
| `record_observations.py` | `0` | `form`: the form is printed. `record`: the observations are written to the `-o` file |
| `record_observations.py` | `1` | `record`: the form is for another contract version or hash, an item line was changed, a closed field has a word not in its list, or a file cannot be read; also when no subcommand is given |
| `compare_build.py` | `0` | No record rule violation |
| `compare_build.py` | `1` | Record rule violations (the comparison is still printed), or the contract cannot be read |
| `compare_build.py` | `2` | The contract has no observations |

Every script also exits `2` when its arguments are wrong, such as an unknown option or a missing argument. It prints usage on the error output. The diagnostic distinguishes wrong arguments from insufficient input, a missing probe record or a contract without observations.

Python itself exits `2` when it cannot find the script, and prints `can't open file`. That is a wrong `UIGWE` or working folder, not insufficient input: set `UIGWE` to the plugin folder ("Before the first run" in `SKILL.md`) and run the command again.

## Walk (`check_contract.py`)

Missing transition parts, done states that cannot be reached, tasks a user condition cannot finish (including when a permission blocks them, or when every component exists but no path passes the `via` states to a done state), dead ends and failures without recovery, waits without a notice, predictions without an evidence level or claiming `derived` on hypothesis-level components, predictions marked `met` that end where the task cannot be finished, tasks not linked to a must requirement, and critical mismatches left without handling. It cannot judge whether a prediction is a fair reading of the components.

## Question rounds (`check_contract.py`)

What the checker reports: a closed question still drawn (`CLOSED_QUESTION_PICTURED`), an item that pointed at an answered question and does not cite the decision (`ANSWER_NOT_PICTURED`), a question settled with an empty answer or by a decision that does not cite its answer (`UNANSWERED_DECIDED`), "none fits" or a comment recorded as an option (`OPTION_NOT_CHOSEN`), a "none fits" question left as a choice (`NONE_FIT_NOT_PLANNING`), an answer quote that differs from the saved file (`ALTERED_QUOTE`), a decision from an answer that the round does not record, or a version that did not go up (`ROUND_CHANGE_UNRECORDED`), missing importance (`IMPORTANCE_MISSING`), questions that wait on each other (`DEPENDENCY_CYCLE`) and, as a warning, a question settled before the one it waits on (`CHILD_BEFORE_PARENT`). It reads the answer file itself, so an answer record that says something the file does not say is found. It cannot judge whether a decision is a fair reading of the answer.

## Hand-off (`check_handoff.py`)

What `check_handoff.py` reports: a hand-off made from another contract version or hash (`HANDOFF_STALE`), held work in scope (`HELD_IN_SCOPE`), a step incorrectly left out (`INDEPENDENT_HELD`), a proposal or assumption recorded as decided (`PROPOSAL_AS_DECISION`), a missing or altered in-scope default (`HANDOFF_PROPOSALS_MISMATCH`), a blank decision (`HIDDEN_DECISION`), an internal id in the text of `handoff.md` (`HANDOFF_HAS_ID`), or inconsistent step totals (`HANDOFF_COUNT_MISMATCH`). The [implementer probe](procedure.md#implementer-probe) checks usability of the draft in a fresh session.

## Comparing the build (`compare_build.py`)

What `compare_build.py` reports: an observation without evidence (`OBS_WITHOUT_EVIDENCE`), a feeling in an implementation observation (`OBS_FEELING_IN_IMPLEMENTATION`), an observation of another contract version used for this one (`OBS_OTHER_VERSION`), a violation without a mismatch (`OBS_MISMATCH_UNRECORDED`), a design gap not recorded as one (`OBS_DESIGN_GAP_MISRECORDED`), a differing prediction whose level was not corrected (`OBS_PREDICTION_NOT_CORRECTED`), a task recorded as done with unobserved checks (`OBS_TASK_DONE_UNOBSERVED`), something built outside the scope without a record (`OBS_EXTRA_UNRECORDED`, `OBS_EXTRA_INVALID`), a line that needs a user observation recorded as met from the build alone (`OBS_PURPOSE_NEEDS_USER`) and an assumed scope outside made-up material (`OBS_SCOPE_ASSUMED`). It cannot tell whether a note is true or whether the evidence shows it.
