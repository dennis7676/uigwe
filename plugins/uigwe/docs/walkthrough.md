# Walkthrough: one case from PRD to build comparison

This walkthrough follows one eval case, `tool-lending-ko`, through every step of Uigwe: the PRD, the contract, the check, the page, a question round with its answer record, where building may start and the hand-off, the observation form, and the comparison of the build with the contract.

The case is a made-up service in Korean: a village tool library where residents ask online to borrow a tool and a volunteer approves or refuses. Quotes from the case stay in Korean; each is followed by its meaning in English.

In real use the agent reads the PRD and writes the contract itself (`SKILL.md`, Steps 1 to 4). Here the contracts are already written and kept in the case folder, so you can see each step's result without an agent. Each step below says which prepared file stands in for the agent's work.

Every command block in this file is run by the test suite, in order, in an empty folder (`tests/test_g.py`). The output shown under a command is an excerpt of what it prints; the test checks that each line shown appears. The files under "Creates" are checked to exist.

## 0. Set up

The commands below need `UIGWE` to point at the plugin folder, the one that holds `scripts/` and `docs/` (`plugins/uigwe` in a downloaded copy). Set it first. The first command stops with a message when it is not set.

```sh
export UIGWE="${UIGWE:?set UIGWE to the plugins/uigwe folder first}"
CASE="$UIGWE/evals/cases/tool-lending-ko"
mkdir -p uigwe-walkthrough
cd uigwe-walkthrough
```

All later commands run inside `uigwe-walkthrough`.

## 1. The PRD

```sh
cp "$CASE/prd.md" "$CASE/answers.md" .
```

Creates: `prd.md`, `answers.md`.

Open `prd.md`. Look at the flow and the rules table. Two lines are sentences without a final period, which is common in Korean PRDs:

- `자원봉사자가 신청을 확인하고 승인하거나 거절한다` ("a volunteer checks the application and approves or refuses it"), step 3 of the flow
- `연장은 한 번만 할 수 있다` ("an extension can be made only once"), a row of the rules table

Another row of the table, `승인은 보통 하루 안에 끝난다.` ("approval usually finishes within a day"), is a number nobody has checked.

`answers.md` holds the planner's answers to the first questions. One answer is tentative: `신청 직후 화면에 "승인 대기"라고만 보여 주면 될 것 같아요.` ("I think it could just show 'waiting for approval' right after applying."). Uigwe records such words as a proposal, not as a decision.

## 2. The contract

The agent would now run Uncover, Walk, Illustrate and Ground and write `contract.json`. The prepared result is `contract.good.json` (contract version 4).

```sh
cp "$CASE/contract.good.json" contract.json
```

Creates: `contract.json`.

Open `contract.json` and look at:

- `excerpts`: every sentence of `prd.md` and `answers.md` the contract relies on, with its line, column and exact text.
- `requirements`: for example `REQ-5`, `연장은 한 번만 할 수 있고, 주민이 직접 신청하며, 다음 예약자가 있으면 연장할 수 없다.` ("an extension can be made only once, the resident applies for it, and it cannot be made when someone has booked next").
- `hypotheses`: `HYP-1`, the unchecked one-day approval time.
- `open_items`: the questions no source answers.
- `walk`: `tasks` (each task has its `states` and `transitions`), `predictions` (the predicted experience) and `mismatches` (where the experience differs from the intent); `picture`: the material of the four pictures.

## 3. The check

```sh
python3 "$UIGWE/scripts/check_contract.py" contract.json
python3 "$UIGWE/scripts/canonicalize.py" contract.json
```

Output (excerpt):

```text
uigwe check: PASS contract.json
  summary: must=8 requirements=9 decisions=14 open=8 (critical 3, blank 5, options 3) unverified_hypotheses=1
  held FAILURE_WITHOUT_RECOVERY ST-7: recorded by MIS-1
  hash: sha256:79294226fb243480882ee3325e83b3064c96a720c27e184bcbeae7da1d4d9b90
sha256:79294226fb243480882ee3325e83b3064c96a720c27e184bcbeae7da1d4d9b90
```

A pass means the record is consistent and every quote matches its source character for character. It does not mean the reading is right. The `held` lines are known gaps: a failure with no way to recover, recorded as a mismatch, which keeps its task on hold. `docs/checks.md` lists what the checker reports.

## 4. The page

```sh
python3 "$UIGWE/scripts/render_contract.py" contract.json -o contract.html
```

Creates: `contract.html`.

The command prints nothing; the page is the file named after `-o`. Open `contract.html` in a browser. The page is in Korean because the project name is (`--lang en` gives English labels; the user's words stay Korean). Look at:

- the lines in red at the top: where the predicted experience differs from the intent;
- picture 1, the whole service flow, with an orange tag at the place of each question;
- the section "이번에 답할 것 (1회차)" ("to answer now, round 1"): the questions of this round and the answer form.

`docs/page.md` describes every part of the page.

## 5. A question round

Pick the questions of round 1 and print the answer form.

```sh
python3 "$UIGWE/scripts/next_questions.py" contract.json
python3 "$UIGWE/scripts/next_questions.py" contract.json --form > answer-form.txt
```

Output (excerpt):

```text
uigwe next questions: round 1, contract version 4, budget 3
  blocking: OPEN-1,OPEN-3,OPEN-5
```

Creates: `answer-form.txt`.

The user fills in `answer-form.txt` and gives it back. The case has a filled form, `answers-round-1.md`, written for the eval: one answer has a condition, one is empty, one runs over two lines. Record it.

```sh
cp "$CASE/answers-round-1.md" filled.txt
python3 "$UIGWE/scripts/record_answers.py" contract.json filled.txt
```

Creates: `filled.txt`, `answers-round-1.md`, `answers-round-1.json`.

The command prints only the paths and hashes of the two files it saves. `answers-round-1.md` is the form saved unchanged. Open `answers-round-1.json` and look at `answers`: every field with its line, column and quote. Item 2 of the form (`[답할 것 2]`, question 5 on the page) has `"answered": false`, because the user left it empty. The form numbers its items in the order of the round, and each item line ends with the page's number; `docs/procedure.md`, "Display numbers", explains the two numbers. An empty answer is not approval: the question stays open. The first answer starts `공구 목록 맨 위에 휴대폰 번호를 먼저 넣는 칸을 두세요.` ("put a box for the phone number at the top of the tool list").

The agent would now turn the answers into decisions, redraw the pictures and raise the contract version. The prepared result is `contract.round2.json`: version 5 applies the answers, and version 6 registers as questions the blanks that an implementer would meet. It cites `answers-round-1.md` as a source, which is the file the last command saved.

```sh
cp "$CASE/contract.round2.json" contract.json
python3 "$UIGWE/scripts/check_contract.py" contract.json
python3 "$UIGWE/scripts/render_contract.py" contract.json -o contract.html
```

Output (excerpt):

```text
uigwe check: PASS contract.json
  hash: sha256:213cab418c2d2241b53ef8bdac05b2185cb48c7a222c76e60ad74a0175fecd35
```

On the new page, what round 1 decided is marked "새로 정함" ("newly decided").

## 6. Where building may start, and the hand-off

```sh
python3 "$UIGWE/scripts/start_scope.py" contract.json --lang en
```

Output (excerpt):

```text
Of 12 steps in the service: can be built now 0, build after an earlier step 0, build after confirming 0, build after a choice 0, needs an answer first 12.
No single answer lets a step be built now. Question 8 touches the most steps (12).
  Question 8: 봉사자가 가진 안전 교육 명단을 서비스에 어떻게 넣나요?
```

No step can be built yet: every step has a question that needs planning, or waits for a step that does. The line under the sentence is question 8 itself ("how do the volunteers' safety training lists get into the service?"). The line under each step names the questions behind its verdict. The page shows the same judgment in the section "착수 범위" ("where building may start").

When no step can be built now, the procedure tells the agent to report the summary sentence and the question that touches the most steps to the user, and to go on with the next question round (`SKILL.md`, Step 5 and "Question rounds"). How many rounds to run, and whether building may start while no step can be built now, are not decided. This walkthrough goes on to the hand-off and a made-up build only to show those steps.

Inspect and check the archived hand-off for this legacy fixture. In a new project, run the [implementer probe](procedure.md#implementer-probe) and build the hand-off as shown in `SKILL.md`.

```sh
mkdir -p handoff
cp "$UIGWE/examples/tool-lending-ko.handoff.json" handoff/handoff.json
cp "$UIGWE/examples/tool-lending-ko.handoff.md" handoff/handoff.md
python3 "$UIGWE/scripts/check_handoff.py" handoff/handoff.json contract.json
```

Output (excerpt):

```text
uigwe check handoff: PASS handoff/handoff.json
  contract: version 6 sha256:213cab418c2d2241b53ef8bdac05b2185cb48c7a222c76e60ad74a0175fecd35
```

Creates: `handoff/handoff.md`, `handoff/handoff.json`.

Open `handoff/handoff.md`. Look at "구현자 규칙" ("rules for the implementer"), "구현자가 정해도 되는 것" ("what the implementer may decide"), "착수 범위" ("the scope", empty here, with the reason), "범위에서 뺀 것" ("what is left out and why") and "검증 계약" ("the verification contract": the checks the build will be compared against).

## 7. The observation form

After a build, the form has one block per check of the verification contract (17 here, `[확인 1]` to `[확인 17]`), one per prediction that no check carries (1 here, `[예측 18]`), one for something built outside the scope and one for what the implementer decided.

```sh
python3 "$UIGWE/scripts/record_observations.py" form contract.json --handoff handoff/handoff.json > observation-form.txt
```

Creates: `observation-form.txt`.

This case has no real build. The filled form `observations.virtual.md` is made-up observation material written for the eval; it is not a record of a real build, and its second line says so. That line was written into the case file by hand: the form has no such line, the script does not read it, and who writes it in other made-up material is not decided. What the scripts read is `virtual: true` in `walk.build` (below). The evidence fields name files; where to keep those files is not decided beyond "outside the repository", and no script opens them.

Record it into a copy of the contract. `SKILL.md` writes the observations back into `contract.json` itself (`-o uigwe/contract.json`); here they go into another file, so that the result can be compared with the prepared `contract.observed.json` and `contract.json` stays as it was. In real use, follow `SKILL.md`.

```sh
cp "$CASE/observations.virtual.md" filled-observations.txt
python3 "$UIGWE/scripts/record_observations.py" record contract.json filled-observations.txt -o contract.observed.json
```

Output (excerpt):

```text
uigwe record observations: 5 observation(s) in contract.observed.json
```

Creates: `filled-observations.txt`, `contract.observed.json`.

The script refuses a form made for another contract version or hash. The observations go into `walk.observations` and `walk.build`, which are not part of the contract hash.

Because no step can be built now, the made-up build treats four steps as in scope. The agent writes that into `walk.build` (`virtual: true`, `assumed_released`, a note, and the tasks reported as done); the checker allows an assumed scope only with `virtual: true`. The prepared `contract.observed.json` is the recorded file with these fields added.

```sh
cp "$CASE/contract.observed.json" contract.observed.json
```

## 8. The comparison

```sh
python3 "$UIGWE/scripts/compare_build.py" contract.observed.json --lang en
python3 "$UIGWE/scripts/render_contract.py" contract.observed.json -o contract.observed.html
```

Output (excerpt):

```text
Made-up observation material. Not a record of a real build.
Build: 5 of 17 checks observed. Follows the contract: 5. Reaches the purpose: 1. Contract violations: 0. Design gaps: 0. Predictions corrected: 0. Built outside the scope: 0.
Task "대여 기간 연장": 3 checks, 3 observed, 3 comply with the contract, 1 reach the purpose. Checked to the end.
No record rule violation.
```

Creates: `contract.observed.html`.

Each check gets two verdicts apart: does the build follow the contract, and is the user's intent reached. Here the extension task ("대여 기간 연장") follows the contract in all three checks, and the purpose is reached in one. The other two are intent lines that need a user observation, so the build alone leaves their purpose "unknown". On the page, the section "구현 결과" ("build result") shows the two verdicts side by side.

`evals/cases/tool-lending-ko/contract.observed-defective.json` is the same case with planted defects (an observation without evidence, a feeling in an implementation observation, an observation of an older contract version and others). Run `compare_build.py` on it to see how each is reported. On that file it exits `1`, because the observation record breaks its rules; `docs/checks.md` lists the exit codes of every script.
