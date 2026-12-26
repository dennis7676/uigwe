# Uigwe

[한국어](README.md)

**Before a coding agent builds your plan, Uigwe finds what the plan forgot to decide and asks you.**

![Asking about a missing decision before the build](docs/overview.svg)

## When to use it

- You have a plan but are not sure it covers everything.
- An agent once filled a gap on its own without asking you.
- You want to know which parts can be built today.

## Get started

1. In a terminal on a computer with Claude Code, run two lines.

<pre>claude plugin marketplace add dennis7676/uigwe
claude plugin install uigwe@uigwe-catalog</pre>

2. Open a new session, type `/uigwe:uigwe` and say: **"Check this plan before we build it"**
3. You get one HTML page with pictures and questions. Answer them, and Uigwe tells you which parts can be built now and writes a hand-off for the implementer. After the build, it compares the result with what was agreed.

The planner's sentences are copied word for word. The name is the Korean word uigwe (의궤, pronounced "wee-gweh"): the records in which the Joseon royal court set down, in writing and in pictures, how its ceremonies were prepared and carried out. It also stands for User Intent Governs What's Engineered.

## Try it in 30 seconds

You can look before you install. Download the repository and, from its root, run the example. It checks, judges and draws one made-up plan in a temporary folder and reads nothing else on your computer.

```sh
tool=plugins/uigwe/scripts/main.py
python3 "$tool" example
```

```text
Made-up plan "Handwritten recipe converter"
Planner's sentences copied word for word: 20. Record check: PASS.
Open questions: 4. Defaults waiting for a yes: 5. Steps that can start now: 0 of 10.
To ask in round 1:
  1. How does the user find the result after leaving the page?
  2. What happens when recognition fails or the photo cannot be read?
  3. How does an owner invite a relative to edit?
No single answer lets a step be built now. Question 1 touches the most steps (8).
Page drawn: 250 KB, one file. The temporary folder is removed.
```

The plan lets people leave the page while a photo is being read. It never says how they get back to the result. Every screen in the plan can be built, and the person still ends up without the text. That is why no step may start yet.

Open a finished page in a browser to see the pictures, for example [the recipe converter](plugins/uigwe/examples/async-processing.good.html) in English or [the tool library](plugins/uigwe/examples/tool-lending-ko.round2.html) in Korean. The pages are single files and request nothing from outside.

## What it does differently

- **The planner's words stay as written.** Every decision points at a sentence copied character for character. A decision without a sentence behind it is rejected.
- **A guess is not a rule.** "Usually takes 90 seconds" is recorded as something to test, not as a decision. What the agent filled in is marked as a proposal.
- **An empty answer is not a yes.** A question you skip stays open.
- **The experience is predicted from the parts, not from the wish.** Uigwe walks each kind of user through the plan as written, including waiting and failure, and compares the result with the intent.
- **"Follows the plan" and "reaches the purpose" are two verdicts.** A build can match every line and still miss what the user needed.

A clean check is not the end of it. When two example hand-offs went to an implementer who had seen nothing else, the implementer listed 29 and 16 decisions the documents still left open. The procedure now runs that test, in a fresh session, before every hand-off. Marking everything as urgent fails too: in one first run, 16 of 20 questions were marked critical and no step could start. The rules now say when a question may stop the build.

## How it works

| Step | What happens |
|---|---|
| Uncover | Copy the planner's sentences, turn them into requirements, and list what is open. |
| Walk | Predict what each kind of user goes through, including waiting, dead ends and failures, and compare it with the intent. |
| Illustrate | Draw the service flow, the parts behind it, the movement of information, and intent next to experience. |
| Ground | Tie each decision to the sentences it rests on. |
| Question rounds | Ask at most three open questions at a time and turn the answers into decisions. |
| Enforce | Judge step by step where building may start, test the hand-off on a fresh implementer, and compare the build with the plan. |

The agent writes one JSON file, the contract. The scripts only check that file and draw from it. They do not read your plan for you, and they call no model or network service.

## Install

The quickest way is the two lines in [Get started](#get-started). Below is how to use a downloaded copy.

Clone or unzip the project on macOS or Linux. You need Python 3.9 or newer. No additional packages are required.

For Claude Code, run these commands from the project root.

```sh
claude plugin marketplace add .
claude plugin install uigwe@uigwe-catalog
```

In a new session, enter `/uigwe:uigwe` and say "plan this PRD before building". The first run may ask to read the documents in the plugin folder. Allow it, because the rules for each step are there. With `claude -p`, which shows no prompt, pass the plugin folder to `--add-dir`.

Disable it from the plugins menu at any time.

Another coding agent can follow the same procedure. Ask it to read `plugins/uigwe/skills/uigwe/SKILL.md` and tell it where the `plugins/uigwe` folder is.

## Set up a folder (optional)

By default the contract and the page go to a `uigwe` folder inside your project. To keep plans in one place instead, choose a folder once. The folder must exist.

```sh
mkdir -p "$HOME/uigwe-plans"
python3 "$tool" setup --directory "$HOME/uigwe-plans"
python3 "$tool" config
```

The first setup creates `~/.config/uigwe/config.json`. If set, XDG_CONFIG_HOME replaces the configuration base. See the [sample](config.example.json). A second setup keeps your choices. To undo it, delete that file.

## Settings

The folder is chosen from the `--directory` argument, the `UIGWE_DIRECTORY` environment variable, your configuration, then the default.

| Key | Default | Use |
|---|---|---|
| version | 1 | Identifies the configuration format. |
| directory | uigwe-plans under your home folder | Where plans are kept when you do not keep them inside the project. |
| language | en | Language of the example, en or ko. `--lang` overrides it. |

## Update

With Git, run `git pull --ff-only`. With a ZIP, unpack the new release into a new folder. For the plugin, refresh the marketplace and update. Your configuration and plans stay outside this project. New keys are filled from defaults at run time.

## Questions

**Does it read my PRD on its own?** No. The agent reads it and writes the contract. The scripts check the record and draw the page.

**Can I start building while questions are open?** Yes, on the steps judged as ready. The section "Where building may start" on the page shows one verdict per step and the question that would free the most steps.

**Does a pass mean the plan is right?** No. It means the record is consistent and every quote matches its source. Whether the agent read a sentence fairly is for you to judge.

**What are the limits?** The comparison with a finished build has been tried only on made-up material. The pages have not been tested with readers. The checker reports only the feeling words on its fixed list.

## Troubleshooting

- "can't open file" means the UIGWE folder is wrong. Set it to the `plugins/uigwe` folder.
- `ALTERED_QUOTE` means a quote no longer matches the source file. Copy the sentence again.
- INSUFFICIENT INPUT means the plan states nothing the service must do. Add it to the plan first.
- "No folder is set yet" means setup has not run. Follow "Set up a folder" first.
- "Folder not found" means the folder does not exist. Create it or choose another one. In a new terminal, set the tool variable from the example again.

## Learn more

- [One case from plan to finished build](plugins/uigwe/docs/walkthrough.md), with every command and its output
- [File map and hand edits](plugins/uigwe/docs/files.md)
- [The made-up evaluation cases](plugins/uigwe/evals/README.md)
- [What each check reports](plugins/uigwe/docs/checks.md)

All plans, answers and observations in this project are fictional. See [contributing](CONTRIBUTING.md) and [security](SECURITY.md). Released under the [MIT](LICENSE) license.