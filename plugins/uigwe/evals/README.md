# Eval cases


All PRDs, answers and observations are fictional.

| Case | Service kind | Planted input problems |
|---|---|---|
| `explainer-page` | Explanatory web page | None (normal case) |
| `multi-step-application` | Multi-screen application | Conflicting rules, a guessed number, missing states, an under-described user type |
| `async-processing` | Background processing | No way back to the result, no failure case, untested numbers |
| `tool-lending-ko` | Multi-screen application, in Korean | Negations, conditions, sentences without a period and rules in a table; an unchecked approval time |
| `side-dish-preorder-ko` | Multi-screen application, in Korean, kept unseen | Eight open decisions with their expected severity and start impact, two guess-word sentences |

Each case has a good contract, a `contract.defective.json` with planted record defects (requirement conflict, unsupported number, missing state, narrowed user type, altered quote, decision without evidence) and a `contract.walk-defective.json` with planted Walk defects. `tool-lending-ko` and `async-processing` also have a second question round (`answers-round-1.md`, `contract.round2.json`, `contract.round2-defective.json`), a `handoff.defective.json`, and made-up observation material (`observations.virtual.md`, `contract.observed.json` and their defective versions). `expected.json` in each case lists what the scripts must report.

`side-dish-preorder-ko` is kept for first-time runs: it has no answers file, no `contract.defective.json` and no example page, and its sentences must not appear in `docs/`, `SKILL.md`, `examples/` or `scripts/` (`tests/test_unseen_case.py` at the repository root). Its `expected.json` lists the planted decisions under `planted_decisions`; `contract.good.json` and `contract.start-scope.json` are the reference contracts.

The tool lending case includes a version with no screen definitions for the storyboard. The page is `examples/tool-lending-ko.no-screens.html`.
