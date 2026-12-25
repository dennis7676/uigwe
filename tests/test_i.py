import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from helpers import ROOT, SCRIPTS, case_dir, load_contract, load_json, probe_fixture, run

import build_handoff as B
import canonicalize
import check_handoff as H
import compare_build as C
import probe_record
import render_build
import render_contract as R
import start_scope as S


TOOL = "tool-lending-ko"
PHOTO = "async-processing"
REVISION = "contract.start-scope.json"


def step(judgment, number):
    return next(s for s in judgment["steps"] if s["id"] == "STEP-" + str(number))


class ImplementerProbe(unittest.TestCase):
    def test_gate_creates_no_files_without_a_current_record(self):
        input_path = Path(case_dir(TOOL), REVISION)
        unprobed = Path(case_dir(TOOL), "contract.round2.json")
        cli = [sys.executable, str(Path(SCRIPTS, "build_handoff.py"))]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp, "handoff")
            stale = probe_fixture(TOOL, Path(tmp, "stale"), REVISION, stale=True)
            for path, code, diagnostic in ((unprobed, 2, b"PROBE_MISSING"), (stale, 3, b"PROBE_STALE")):
                attempt = subprocess.run(cli + [str(path), "-o", str(out)], capture_output=True)
                self.assertEqual(attempt.returncode, code, attempt.stderr)
                self.assertIn(diagnostic, attempt.stderr)
                self.assertFalse(out.exists())
            draft = subprocess.run(cli + [str(input_path), "--probe-input"], capture_output=True, check=True)
            self.assertIn(B.PROPOSAL_WORDS["ko"]["draft"], draft.stdout.decode())
            self.assertIn(canonicalize.contract_hash(load_json(input_path)).encode(), draft.stdout)
            subprocess.run(cli + [str(input_path), "-o", str(out)], capture_output=True, check=True)
            self.assertNotIn(B.PROPOSAL_WORDS["ko"]["draft"], (out / "handoff.md").read_text(encoding="utf-8"))
            self.assertFalse(H.check(load_json(out / "handoff.json"), load_json(input_path))["violations"])

    def test_finding_registration_requires_one_traceable_target(self):
        c = load_contract(TOOL, REVISION)
        digest = canonicalize.contract_hash(c)
        receipt = {"run": "unit-test", "input_hash": digest, "contract_hash": digest,
                   "findings": ["The tool collection record lacks an acceptance rule."]}
        c["implementer_probe"] = receipt
        self.assertIn("PROBE_FINDING_UNREGISTERED", {v["code"] for v in run(c, TOOL)["violations"]})
        self.assertEqual(probe_record.gate(c)[0], 1)
        core = next(o for o in c["open_items"] if o["id"] == "OPEN-13")
        core["probe_sources"].append({"run": receipt["run"], "finding": 1})
        receipt["contract_hash"] = canonicalize.contract_hash(c)
        self.assertEqual(run(c, TOOL)["exit_code"], 0)
        self.assertEqual(probe_record.gate(c)[0], 0)
        c["walk"]["build"] = {"note": "Post-build review."}
        self.assertEqual(probe_record.gate(c)[0], 0)
        core["probe_sources"].append({"run": receipt["run"], "finding": 1})
        self.assertEqual(probe_record.registration_issues(c), [1])


class StartWithProposals(unittest.TestCase):
    def test_scope_counts_and_held_inputs_in_both_examples(self):
        for name, ready, held in ((TOOL, [], 12), (PHOTO, ["STEP-1"], 9)):
            with self.subTest(case=name):
                legacy = S.judge(load_contract(name, "contract.round2.json"))
                self.assertEqual(legacy["ready_steps"], [])
                c = load_contract(name, REVISION)
                j = S.scope(c)
                self.assertEqual(j["ready_steps"], ready)
                self.assertEqual(j["verdicts"]["proposed"], len(ready))
                self.assertEqual(len(j["held_steps"]), held)
                self.assertEqual(j["verdicts"]["after"], 1)
                self.assertEqual([s["step"] for t in j["scope"] for s in t["steps"]], ready)
                self.assertTrue(all(s["held"] and s["verdict"] != "proposed" for s in j["excluded"]))

    def test_core_classification_and_default_errors_are_actionable(self):
        c = load_contract(TOOL, REVISION)
        core = next(o for o in c["open_items"] if o["id"] == "OPEN-2")
        del core["start_impact"]
        p = next(d for d in c["decisions"] if d["id"] == "DEC-17")
        del p["rework"]
        other = next(o for o in c["open_items"] if o["id"] == "OPEN-8")
        other["default_proposal"] = "DEC-999"
        codes = {v["code"] for v in run(c, TOOL)["violations"]}
        self.assertTrue({"QUESTION_START_IMPACT_MISSING", "QUESTION_DEFAULT_INVALID", "PROPOSAL_DETAIL_MISSING"} <= codes)
        self.assertTrue(step(S.judge(c), 3)["held"])

    def test_answer_releases_a_step_with_default_and_earlier_step_blocks_later_step(self):
        c = load_contract(TOOL, REVISION)
        ix = S.Index(c)
        before = S.judge(c)
        held = [s for s in before["steps"] if s["verdict"] == "after"]
        self.assertEqual(len(held), 1)
        self.assertTrue(any(r["kind"] == "step" for r in held[0]["reasons"]))
        selection_questions = {
            q["id"] for q in c["open_items"]
            if q["anchor"] == "STEP-2" and q.get("start_impact", {}).get("level") == "core"
        }
        with_selection = {s["id"]: s for s in S.judge_steps(ix, "ko", selection_questions)}
        self.assertEqual(with_selection["STEP-4"]["verdict"], "after")
        after = {s["id"]: s for s in S.judge_steps(ix, "ko", selection_questions | {"OPEN-2"})}
        self.assertEqual(after["STEP-3"]["verdict"], "proposed")
        self.assertEqual(after["STEP-4"]["verdict"], "proposed")

    def test_handoff_requires_matching_defaults_and_rework(self):
        c = load_contract(PHOTO, REVISION)
        h = B.build(c, draft=True)
        md = B.to_markdown(h)
        self.assertIn(B.PROPOSAL_WORDS["en"]["apply"], md)
        self.assertIn(B.PROPOSAL_WORDS["en"]["rework"], md)
        self.assertFalse(H.check(h, c, md)["violations"])
        details = next(s for t in h["scope"] for s in t["steps"] if s["proposals"])
        details["proposals"][0]["rework"] = "Invented scope"
        self.assertIn("HANDOFF_PROPOSALS_MISMATCH", {v["code"] for v in H.check(h, c)["violations"]})

    def test_build_comparison_displays_scoped_proposals_only(self):
        c = load_contract(PHOTO, REVISION)
        observations = load_contract(PHOTO, "contract.observed.json")["walk"]["observations"]
        c["walk"]["observations"] = observations[:1]
        r = C.compare(c)
        scoped = {p["decision"] for t in B.build(c)["scope"] for s in t["steps"] for p in s["proposals"]}
        self.assertEqual({p["decision"] for p in r["proposal_review"]}, scoped)
        self.assertIn(C.PROPOSAL_REVIEW["en"][0], C.as_text(r))
        html, _, _ = render_build.render(c, "en")
        self.assertIn('class="bd-proposals"', html)
        self.assertIn(r["proposal_review"][0]["rework"], html)


class ProposalAndReadinessPages(unittest.TestCase):
    def test_examples_render_deterministically_and_show_c_and_d(self):
        for name, lang in ((TOOL, "ko"), (PHOTO, "en")):
            with self.subTest(case=name):
                c = load_contract(name, REVISION)
                rendered = R.render(c, case_dir(name))
                root = Path(ROOT, "examples")
                self.assertEqual((root / f"{name}.start-scope.html").read_text(encoding="utf-8"), rendered)
                handoff = B.build(c)
                self.assertEqual((root / f"{name}.start-scope.handoff.json").read_text(encoding="utf-8"), B.dumps(handoff))
                self.assertEqual((root / f"{name}.start-scope.handoff.md").read_text(encoding="utf-8"),
                                 B.to_markdown(handoff))
                scope = rendered.split('id="scope"', 1)[1].split('</section>', 1)[0]
                round_ = rendered.split('<header id="top">', 1)[1].split('</header>', 1)[0]
                questions = rendered.split('id="questions"', 1)[1].split('</section>', 1)[0]
                flows = rendered.split('id="tasks"', 1)[1].split('id="fig-structure"', 1)[0]
                self.assertIn('class="sc"', flows)
                self.assertNotIn('class="sc"', scope.split('<details class="scope-details">')[0])
                self.assertIn('class="sc"', scope.split('<details class="scope-details">')[1])
                for step in S.judge(c)["steps"]:
                    if step["verdict"] == "proposed":
                        self.assertRegex(flows, r'<tr data-step="%s"[^<]*>(?:(?!</tr>).)*class="v proposed"' %
                                         step["id"])
                self.assertEqual(round_.count('class="stage-aside"'), len(S.Q.plan(c)["ask"]))
                self.assertRegex(round_, r'class="opts [^"]*option-effects"')
                for group in (scope, questions):
                    self.assertRegex(group, r'<details class="proposal-group"><summary><b>[^<]+</b><span>[^<]+</span>')
                    self.assertEqual(len(set(re.findall(r'href="#p(\d+)"', group))), len(B.build(c)["proposals"]))
                self.assertNotRegex(re.sub(r'<[^>]+>', '', scope + round_ + questions), r'\b[A-Z]+-\d+\b')
                self.assertIn("script-src 'sha256-", rendered)
                self.assertIn('prefers-color-scheme: dark', rendered)
                self.assertIn(B.PROPOSAL_WORDS[lang]["rework"], scope)
