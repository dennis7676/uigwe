"""The public distribution path.

Installation (standard library only, Python 3.9, any folder), the walkthrough run as written, the skill
frontmatter, the files the documents point at, the names the documents share, and the public repository rules.
"""
import ast
import glob
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import unittest

from helpers import REPO, ROOT, SCRIPTS, case_dir, doc_path, load_contract, load_json, probe_fixture

import build_handoff as B  # noqa: E402
import compare_build as C  # noqa: E402
import question_round as Q  # noqa: E402
import record_observations as RO  # noqa: E402
import render_contract as R  # noqa: E402
import render_scope as RS  # noqa: E402
import start_scope as S  # noqa: E402

DOCS = ("README.md", "SKILL.md", os.path.join("docs", "contract-format.md"), os.path.join("docs", "walkthrough.md"),
        os.path.join("docs", "procedure.md"), os.path.join("docs", "checks.md"), os.path.join("docs", "page.md"), os.path.join("docs", "files.md"))

# The rule codes SKILL.md named before its reference content moved to docs/. Each must still be
# named in SKILL.md or in a file under docs/.
RULE_CODES_BEFORE_G = (
    "ALTERED_QUOTE", "ANSWER_NOT_PICTURED", "CHILD_BEFORE_PARENT", "CLOSED_QUESTION_PICTURED", "DEPENDENCY_CYCLE",
    "DISPLAY_NUMBER_DUPLICATE", "HANDOFF_COUNT_MISMATCH", "HANDOFF_HAS_ID", "HANDOFF_STALE", "HELD_IN_SCOPE",
    "HIDDEN_DECISION", "IMPORTANCE_MISSING", "INDEPENDENT_HELD", "NONE_FIT_NOT_PLANNING",
    "OBS_DESIGN_GAP_MISRECORDED", "OBS_EXTRA_INVALID", "OBS_EXTRA_UNRECORDED", "OBS_FEELING_IN_IMPLEMENTATION",
    "OBS_MISMATCH_UNRECORDED", "OBS_OTHER_VERSION", "OBS_PREDICTION_NOT_CORRECTED", "OBS_PURPOSE_NEEDS_USER",
    "OBS_SCOPE_ASSUMED", "OBS_TASK_DONE_UNOBSERVED", "OBS_WITHOUT_EVIDENCE", "OPTION_NOT_CHOSEN",
    "PARTICIPANT_UNCONNECTED", "PROPOSAL_AS_DECISION", "REQ_NOT_PICTURED", "ROUND_CHANGE_UNRECORDED",
    "STORE_WITHOUT_INPUT", "UNANSWERED_DECIDED",
)


def read(path):
    with open(doc_path(path), encoding="utf-8") as f:
        return f.read()


def text_of(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def script_names():
    return sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(SCRIPTS, "*.py")))


def copy_repo(dest):
    """A copy of the plugin folder, as an installed plugin has it."""
    shutil.copytree(ROOT, dest, ignore=shutil.ignore_patterns(".git", "__pycache__", "*.pyc", ".DS_Store"))
    return dest


def repo_files():
    """Every file of the repository that git tracks or would track (untracked files not ignored included)."""
    try:
        out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=REPO,
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True).stdout
        files = [f for f in out.decode("utf-8").split("\0") if f]
    except (OSError, subprocess.CalledProcessError):
        files = []
        for base, dirs, names in os.walk(REPO):
            dirs[:] = [d for d in dirs if d not in (".git", "__pycache__")]
            files += [os.path.relpath(os.path.join(base, n), REPO) for n in names]
    return sorted(f for f in files if os.path.isfile(os.path.join(REPO, f)))


def fenced_blocks(text):
    """(language, body) of every fenced code block, in order."""
    return [(m.group(1), m.group(2)) for m in re.finditer(r"^```(\w*)\n(.*?)^```\s*$", text, re.M | re.S)]


class G1Install(unittest.TestCase):
    def test_scripts_import_only_the_standard_library(self):
        stdlib = os.path.realpath(sysconfig.get_paths()["stdlib"])
        local = set(script_names())
        for path in sorted(glob.glob(os.path.join(SCRIPTS, "*.py"))):
            tree = ast.parse(text_of(path), path)
            names = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names.add(node.module.split(".")[0])
            for name in sorted(names - local):
                with self.subTest(script=os.path.basename(path), module=name):
                    spec = importlib.util.find_spec(name)
                    self.assertIsNotNone(spec)
                    origin = spec.origin or ""
                    in_stdlib = origin in ("built-in", "frozen") or (
                        os.path.realpath(origin).startswith(stdlib + os.sep) and "site-packages" not in origin)
                    self.assertTrue(in_stdlib, origin)

    def test_scripts_parse_as_python_3_9(self):
        for path in sorted(glob.glob(os.path.join(SCRIPTS, "*.py"))):
            with self.subTest(script=os.path.basename(path)):
                ast.parse(text_of(path), path, feature_version=(3, 9))

    def test_scripts_run_from_a_copy_in_another_folder(self):
        """The scripts find their schema and modules from their own place and read sources relative to the
        contract file, not to the working folder."""
        name = "tool-lending-ko"
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_repo(os.path.join(tmp, "skill"))
            work = os.path.join(tmp, "elsewhere")
            os.mkdir(work)
            env = dict(os.environ, HOME=tmp)
            contract = os.path.join(repo, "evals", "cases", name, "contract.round2.json")
            rel = os.path.relpath(contract, work)
            for script, args in (("check_contract.py", []), ("start_scope.py", ["--json"]),
                                 ("render_contract.py", []), ("next_questions.py", ["--json"])):
                with self.subTest(script=script):
                    got = subprocess.run([sys.executable, os.path.join(repo, "scripts", script), rel] + args,
                                         cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    self.assertEqual(got.returncode, 0, got.stderr.decode("utf-8"))
                    here = subprocess.run([sys.executable, os.path.join(SCRIPTS, script),
                                           os.path.join(case_dir(name), "contract.round2.json")] + args,
                                          cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                    a = got.stdout.decode("utf-8").replace(rel, "<contract>")
                    b = here.stdout.decode("utf-8").replace(os.path.join(case_dir(name), "contract.round2.json"),
                                                            "<contract>")
                    self.assertEqual(a, b)

    def test_skill_frontmatter(self):
        text = read("SKILL.md")
        m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
        self.assertIsNotNone(m)
        fields = dict(line.split(": ", 1) for line in m.group(1).split("\n"))
        self.assertEqual(sorted(fields), ["description", "name"])
        self.assertRegex(fields["name"], r"^[a-z0-9-]{1,64}$")
        self.assertEqual(fields["name"], "uigwe")
        desc = fields["description"]
        self.assertLessEqual(len(desc), 1024)
        self.assertNotRegex(desc, r"[<>]")
        self.assertIn("Use before", desc)

    def test_readme_names_the_requirements_and_the_license(self):
        text = read("README.md")
        self.assertIn("Python 3.9 or newer", text)
        self.assertIn("No additional packages", text)
        self.assertIn("claude plugin install uigwe@uigwe-catalog", text)
        self.assertIn("[MIT](LICENSE)", text)
        self.assertTrue(os.path.isfile(os.path.join(REPO, "LICENSE")))

    def test_readme_first_command_prints_the_sample_shown_under_it(self):
        blocks = fenced_blocks(read("README.md"))
        self.assertEqual([lang for lang, _ in blocks[:2]], ["sh", "text"])
        env = dict(os.environ, PYTHONUTF8="1", XDG_CONFIG_HOME=os.path.join(tempfile.gettempdir(), "uigwe-no-config"))
        p = subprocess.run(["bash", "-c", blocks[0][1]], cwd=REPO, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(p.returncode, 0, p.stderr.decode("utf-8")[-2000:])
        self.assertEqual(p.stdout.decode("utf-8"), blocks[1][1])


class G2Walkthrough(unittest.TestCase):
    """docs/walkthrough.md is the source: its sh blocks run in order in an empty folder, every line of the
    text block after a command block appears in that block's output, and every file under "Creates" exists."""

    def test_the_walkthrough_runs_as_written(self):
        text = read(os.path.join("docs", "walkthrough.md"))
        blocks = fenced_blocks(text)
        sh = [b for lang, b in blocks if lang == "sh"]
        self.assertGreaterEqual(len(sh), 10)
        expected = {}
        n = -1
        for lang, body in blocks:
            if lang == "sh":
                n += 1
            elif lang == "text":
                expected.setdefault(n, []).extend(l for l in body.split("\n") if l.strip())
        script = ["set -e"]
        for i, body in enumerate(sh):
            script += ["echo '@@BLOCK %d@@'" % i, body]
        creates = []
        for line in text.split("\n"):
            if line.startswith("Creates: "):
                creates += re.findall(r"`([^`]+)`", line)
        self.assertIn("contract.observed.html", creates)
        with tempfile.TemporaryDirectory() as tmp:
            repo = copy_repo(os.path.join(tmp, "skill"))
            home = os.path.join(tmp, "home")
            os.mkdir(home)
            env = dict(os.environ, HOME=home, UIGWE=repo)
            p = subprocess.run(["bash", "-c", "\n".join(script)], cwd=tmp, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            out = p.stdout.decode("utf-8")
            self.assertEqual(p.returncode, 0, out[-3000:] + p.stderr.decode("utf-8")[-3000:])
            parts = re.split(r"^@@BLOCK (\d+)@@$", out, flags=re.M)
            by_block = {int(parts[i]): parts[i + 1] for i in range(1, len(parts) - 1, 2)}
            self.assertEqual(sorted(by_block), list(range(len(sh))))
            for i, lines in sorted(expected.items()):
                for line in lines:
                    with self.subTest(block=i, line=line):
                        self.assertIn(line, by_block[i].split("\n"))
            work = os.path.join(tmp, "uigwe-walkthrough")
            for f in creates:
                with self.subTest(file=f):
                    self.assertTrue(os.path.isfile(os.path.join(work, f)), f)

    def test_made_up_material_is_marked(self):
        text = read(os.path.join("docs", "walkthrough.md"))
        sec = text[text.index("## 7."):]
        self.assertIn("made-up observation material", sec)
        self.assertIn("not a record of a real build", sec)


class G4SkillAndDocs(unittest.TestCase):
    def test_rule_codes_are_still_documented(self):
        text = read("SKILL.md") + "".join(read(p) for p in glob.glob(os.path.join(ROOT, "docs", "*.md")))
        for code in RULE_CODES_BEFORE_G:
            with self.subTest(code=code):
                self.assertIn(code, text)

    def test_skill_body_is_the_procedure(self):
        text = read("SKILL.md")
        self.assertLess(len(text.split("\n")), 200)
        for step in ("Step 1. Uncover", "Step 2. Walk", "Step 3. Illustrate", "Step 4. Ground", "Question rounds",
                     "Step 5. Enforce"):
            self.assertIn("## " + step, text)
        self.assertGreaterEqual(text.count("**Stop and ask"), 5)

    def test_procedure_has_a_section_per_step(self):
        text = read(os.path.join("docs", "procedure.md"))
        for sec in ("Step 1. Uncover", "Step 2. Walk", "Step 3. Illustrate", "Step 4. Ground", "Question rounds",
                    "Display numbers", "Step 5. Enforce"):
            self.assertIn("## " + sec, text)
            self.assertIn('"%s"' % sec, read("SKILL.md"))

    def test_every_file_the_documents_point_at_exists(self):
        pat = re.compile(r"`((?:scripts|docs|schema|evals|examples|tests)/[A-Za-z0-9_./-]+)`"
                         r"|\]\(((?:plugins|scripts|docs|schema|evals|examples|tests)/[A-Za-z0-9_./-]*|[A-Z]+\.md)\)")
        for doc in DOCS:
            text = read(doc)
            base = os.path.dirname(doc_path(doc))
            for m in pat.finditer(text):
                ref = m.group(1) or m.group(2)
                with self.subTest(doc=doc, ref=ref):
                    found = any(os.path.exists(os.path.join(top, ref)) for top in (ROOT, REPO, base))
                    self.assertTrue(found, ref)
        for name in re.findall(r"`([a-z_]+\.py)`", "".join(read(d) for d in DOCS)):
            with self.subTest(script=name):
                self.assertTrue(os.path.isfile(os.path.join(SCRIPTS, name)), name)
        for name in re.findall(r"`([a-z-]+\.md)`", "".join(read(d) for d in DOCS)):
            if name.startswith(("answers", "handoff", "observations", "prd")):
                continue
            with self.subTest(doc=name):
                self.assertTrue(os.path.isfile(os.path.join(ROOT, "docs", name)) or
                                os.path.isfile(os.path.join(ROOT, name)) or
                                os.path.isfile(os.path.join(ROOT, "evals", name)), name)

    def test_every_script_is_in_the_file_map(self):
        text = read(os.path.join("docs", "files.md"))
        for name in script_names():
            self.assertIn("`scripts/%s.py`" % name, text)


class G5Repository(unittest.TestCase):
    def test_schema_id_is_written_once(self):
        """The schema's identifier is a URN, not an address; it is written in one place."""
        files = [f for f in repo_files() if not f.startswith("tests" + os.sep)]
        hits = [f for f in files if "urn:uigwe:schema:contract" in text_of(os.path.join(REPO, f))]
        self.assertEqual(hits, [os.path.join("plugins", "uigwe", "schema", "contract.schema.json")])

    def test_gitignore(self):
        text = read(".gitignore")
        for pat in ("__pycache__/", "*.py[cod]", ".DS_Store"):
            self.assertIn(pat, text)

    def test_no_home_path_long_dash_or_middle_dot_in_any_file(self):
        home = re.compile("/" + r"(?:Users|home)/[A-Za-z0-9._-]+|[A-Za-z]:\\Users\\")
        for f in repo_files():
            text = text_of(os.path.join(REPO, f))
            with self.subTest(file=f):
                self.assertIsNone(home.search(text), f)
                self.assertNotIn("\u2014", text)
                self.assertNotIn("\u00b7", text)

    def test_examples_request_nothing_outside(self):
        for path in sorted(glob.glob(os.path.join(ROOT, "examples", "*.html"))):
            page = text_of(path)
            with self.subTest(page=os.path.basename(path)):
                self.assertIn("connect-src 'none'", page)
                self.assertIn("script-src 'sha256-", page)
                self.assertNotRegex(page, r"(src|href|action|srcset)=\"(https?:)?//")
                self.assertNotRegex(page, r"url\(")
                self.assertNotIn("@import", page)
                self.assertNotRegex(page, r"<(link|iframe|img|object|embed)\b")


class G6Names(unittest.TestCase):
    def test_verdict_names_are_the_scripts_names(self):
        labels = [S.WORDS["en"][v] for v in S.VERDICTS]
        for doc in ("SKILL.md", os.path.join("docs", "procedure.md"), os.path.join("docs", "contract-format.md")):
            text = read(doc)
            for label in labels:
                with self.subTest(doc=doc, verdict=label):
                    self.assertIn(label, text)

    def test_step_names_agree(self):
        for doc in ("README.md", "SKILL.md"):
            text = read(doc)
            for step in ("Uncover", "Walk", "Illustrate", "Ground", "Question rounds", "Enforce"):
                with self.subTest(doc=doc, step=step):
                    self.assertIn(step, text)

    def test_section_names_in_the_documents_are_the_page_names(self):
        self.assertEqual(RS.TEXT["en"]["title"], "Where building may start")
        for doc in ("README.md", "SKILL.md", os.path.join("docs", "page.md")):
            self.assertIn("Where building may start", read(doc))


class G0Picture(unittest.TestCase):
    def test_tags_under_save_the_application_share_one_line(self):
        R._WIDE_CACHE.clear()
        R.render(load_contract("multi-step-application", "contract.good.json"), case_dir("multi-step-application"))
        lay = next(v for v in R._WIDE_CACHE.values()
                   if any(s.get("label") == "Save the application" for s in v.by.values()))
        sid = next(k for k, s in lay.by.items() if s.get("label") == "Save the application")
        g = lay.geo
        nx, ny, nw, nh = g["nodes"][sid]
        tags = [b for s, b in g["marks"] if s == sid and b[1] >= ny + nh - 0.5]
        self.assertEqual(len(tags), 2)
        self.assertEqual(len({round(b[1]) for b in tags}), 1)
        self.assertGreater(lay.mark_shift.get(sid, 0), 0)
        segs = [s for p in g["paths"].values() for s in R.seg_list(p)]
        for b in tags:
            self.assertFalse(any(R.rect_hit(s, (b[0] - 4, b[1], b[2] + 8, b[3]), 0.0) for s in segs))

    def test_korean_text_of_the_scripts_avoids_the_broad_verb(self):
        for path in sorted(glob.glob(os.path.join(SCRIPTS, "*.py"))):
            with self.subTest(script=os.path.basename(path)):
                self.assertNotIn("\uac78", text_of(path).replace('이 질문이 걸린 단계', ''))
        for doc in DOCS:
            with self.subTest(doc=doc):
                self.assertNotIn("\uac78", read(doc))

    def test_the_verdict_key_is_a_list_of_five(self):
        for lang in ("ko", "en"):
            self.assertEqual(len(RS.TEXT[lang]["key"]), 5)
        html, _, _ = RS.render(load_contract("tool-lending-ko", "contract.round2.json"), "ko")
        self.assertEqual(html.count('<ul class="sc-keys">'), 1)
        keys = html[html.index('<ul class="sc-keys">'):]
        self.assertEqual(keys[:keys.index("</ul>")].count("<li>"), 5)


ROUND_CASES = ("tool-lending-ko", "async-processing")
ID = re.compile(r"\b[A-Z]+-\d+\b")
HANGUL = re.compile("[\uac00-\ud7a3]")


def run_script(args, cwd):
    return subprocess.run([sys.executable] + args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


class G7ExitCodes(unittest.TestCase):
    """docs/checks.md, "Exit codes of every script": every row is run and ends with its code."""

    def scenarios(self, tmp):
        tl, ap, ex = case_dir("tool-lending-ko"), case_dir("async-processing"), case_dir("explainer-page")
        sc = lambda n: os.path.join(SCRIPTS, n)
        missing = os.path.join(tmp, "missing.json")
        good, round2 = os.path.join(tl, "contract.good.json"), os.path.join(tl, "contract.round2.json")
        handoff = os.path.join(ROOT, "examples", "tool-lending-ko.handoff.json")
        form = os.path.join(tmp, "obs-form.txt")
        with open(form, "w", encoding="utf-8") as f:
            f.write(RO.form(load_contract("tool-lending-ko", "contract.round2.json")))
        probed = probe_fixture("tool-lending-ko", os.path.join(tmp, "probed"))
        stale = probe_fixture("tool-lending-ko", os.path.join(tmp, "stale"), stale=True)
        return {
            ("check_contract.py", 0): [sc("check_contract.py"), good],
            ("check_contract.py", 1): [sc("check_contract.py"), os.path.join(tl, "contract.defective.json")],
            ("check_contract.py", 2): [sc("check_contract.py"), os.path.join(ex, "contract.insufficient.json")],
            ("canonicalize.py", 0): [sc("canonicalize.py"), good],
            ("canonicalize.py", 1): [sc("canonicalize.py"), missing],
            ("render_contract.py", 0): [sc("render_contract.py"), good, "-o", os.path.join(tmp, "page.html")],
            ("render_contract.py", 1): [sc("render_contract.py"), missing],
            ("next_questions.py", 0): [sc("next_questions.py"), good, "--form"],
            ("next_questions.py", 1): [sc("next_questions.py"), missing],
            ("record_answers.py", 0): [sc("record_answers.py"), good, os.path.join(tl, "answers-round-1.md"),
                                       "--out-dir", tmp],
            ("record_answers.py", 1): [sc("record_answers.py"), round2, os.path.join(tl, "answers-round-1.md"),
                                       "--out-dir", tmp],
            ("start_scope.py", 0): [sc("start_scope.py"), round2],
            ("start_scope.py", 1): [sc("start_scope.py"), missing],
            ("build_handoff.py", 0): [sc("build_handoff.py"), probed, "-o", os.path.join(tmp, "handoff")],
            ("build_handoff.py", 1): [sc("build_handoff.py"), missing],
            ("build_handoff.py", 2): [sc("build_handoff.py"), round2, "-o", os.path.join(tmp, "missing-handoff")],
            ("build_handoff.py", 3): [sc("build_handoff.py"), stale, "-o", os.path.join(tmp, "stale-handoff")],
            ("check_handoff.py", 0): [sc("check_handoff.py"), handoff, round2],
            ("check_handoff.py", 1): [sc("check_handoff.py"), handoff, good],
            ("record_observations.py", 0): [sc("record_observations.py"), "record", round2,
                                            os.path.join(tl, "observations.virtual.md"), "-o",
                                            os.path.join(tmp, "observed.json")],
            ("record_observations.py", 1): [sc("record_observations.py"), "record", good, form, "-o",
                                            os.path.join(tmp, "x.json")],
            ("compare_build.py", 0): [sc("compare_build.py"), os.path.join(tl, "contract.observed.json")],
            ("compare_build.py", 1): [sc("compare_build.py"), os.path.join(ap, "contract.observed-defective.json")],
            ("compare_build.py", 2): [sc("compare_build.py"), round2],
        }

    def test_the_table_is_the_scripts_exit_codes(self):
        text = read(os.path.join("docs", "checks.md"))
        sec = text[text.index("## Exit codes of every script"):]
        sec = sec[:sec.index("\n## ", 1)]
        rows = [(m.group(1), int(m.group(2))) for m in re.finditer(r"^\| `([a-z_]+\.py)` \| `(\d)` \|", sec, re.M)]
        for name in ("start_scope.py", "build_handoff.py", "check_handoff.py", "next_questions.py",
                     "record_answers.py", "record_observations.py", "compare_build.py", "render_contract.py"):
            self.assertIn(name, {r[0] for r in rows})
        with tempfile.TemporaryDirectory() as tmp:
            sc = self.scenarios(tmp)
            self.assertEqual(sorted(rows), sorted(sc))
            for key in rows:
                with self.subTest(row=key):
                    p = run_script(sc[key], ROOT)
                    self.assertEqual(p.returncode, key[1], p.stderr.decode("utf-8")[-500:])
        self.assertIn("exits `2` when its arguments are wrong", sec)
        for name in sorted({r[0] for r in rows}):
            with self.subTest(script=name, wrong_arguments=True):
                self.assertEqual(run_script([os.path.join(SCRIPTS, name), "--no-such-option"], ROOT).returncode, 2)

    def test_quiet_commands_are_described(self):
        for doc in (os.path.join("docs", "files.md"), os.path.join("docs", "walkthrough.md")):
            text = read(doc)
            with self.subTest(doc=doc):
                self.assertRegex(text, r"prints nothing")
                self.assertRegex(text, r"prints only the paths and hashes")
        with tempfile.TemporaryDirectory() as tmp:
            p = run_script([os.path.join(SCRIPTS, "render_contract.py"),
                            os.path.join(case_dir("tool-lending-ko"), "contract.good.json"), "-o",
                            os.path.join(tmp, "p.html")], ROOT)
            self.assertEqual(p.stdout, b"")
            p = run_script([os.path.join(SCRIPTS, "record_answers.py"),
                            os.path.join(case_dir("tool-lending-ko"), "contract.good.json"),
                            os.path.join(case_dir("tool-lending-ko"), "answers-round-1.md"), "--out-dir", tmp], ROOT)
            lines = p.stdout.decode("utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertTrue(all(re.match(r"^\S+ sha256:[0-9a-f]{64}$", l) for l in lines), lines)


class G8WalkthroughFacts(unittest.TestCase):
    """What the walkthrough says about the case files is what the files hold."""

    def setUp(self):
        self.text = read(os.path.join("docs", "walkthrough.md"))
        self.prose = re.sub(r"^```\w*\n.*?^```\s*$", "", self.text, flags=re.M | re.S)

    def test_quoted_korean_text_is_in_the_case_or_its_outputs(self):
        pool = []
        for d in (case_dir("tool-lending-ko"),):
            for n in sorted(os.listdir(d)):
                pool.append(text_of(os.path.join(d, n)))
        for n in sorted(os.listdir(os.path.join(ROOT, "examples"))):
            if n.startswith("tool-lending-ko."):
                pool.append(R.html.unescape(text_of(os.path.join(ROOT, "examples", n))))
        c = load_contract("tool-lending-ko", "contract.round2.json")
        pool.append(RO.form(c))
        pool.append(Q.form_text(load_contract("tool-lending-ko", "contract.good.json"),
                                Q.plan(load_contract("tool-lending-ko", "contract.good.json"))))
        pool = "\n".join(pool)
        quotes = re.findall(r"`([^`]+)`", self.prose) + re.findall(r'"([^"]+)"', self.prose)
        quotes = [q for q in quotes if HANGUL.search(q)]
        self.assertGreater(len(quotes), 15)
        for q in quotes:
            with self.subTest(quote=q):
                self.assertIn(q, pool)

    def test_sentences_without_a_final_period(self):
        sec = self.prose[self.prose.index("## 1."):self.prose.index("## 2.")]
        para = sec[sec.index("without a final period"):]
        named = re.findall(r"^- `([^`]+)`", para.split("\n\n", 2)[1], re.M)
        prd = []
        for line in text_of(os.path.join(case_dir("tool-lending-ko"), "prd.md")).split("\n"):
            if line.startswith("|"):
                prd += [c.strip() for c in line.strip("|").split("|")]
            else:
                prd.append(re.sub(r"^(\d+\.|-)\s+", "", line).strip())
        no_period = [x for x in prd if x.endswith("\ub2e4")]   # a sentence ending in 다 with no period after it
        self.assertEqual(sorted(named), sorted(no_period))
        self.assertIn("Two lines are sentences without a final period", sec)
        self.assertIn("\uc2b9\uc778\uc740 \ubcf4\ud1b5 \ud558\ub8e8 \uc548\uc5d0 \ub05d\ub09c\ub2e4.", prd)

    def test_walk_keys(self):
        line = next(l for l in self.prose.split("\n") if l.startswith("- `walk`:"))
        names = re.findall(r"`([a-z_]+)`", line.split("; `picture`")[0])[1:]
        c = load_contract("tool-lending-ko", "contract.good.json")
        walk = c["walk"]
        self.assertNotIn("transitions", walk)
        for n in names:
            with self.subTest(key=n):
                self.assertTrue(n in walk or all(n in t for t in walk["tasks"]), n)
        self.assertIn("transitions", names)
        self.assertIn("picture", c)

    def test_counts_and_numbers(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        heads = [l for l in RO.form(c).split("\n") if l.startswith("[")]
        checks = [l for l in heads if l.startswith("[\ud655\uc778 ")]
        preds = [l for l in heads if l.startswith("[\uc608\uce21 ")]
        self.assertIn("(%d here, `[\ud655\uc778 1]` to `[\ud655\uc778 %d]`)" % (len(checks), len(checks)), self.text)
        self.assertIn("(%d here, `[\uc608\uce21 %d]`)" % (len(preds), len(checks) + 1), self.text)
        rec = load_json(os.path.join(case_dir("tool-lending-ko"), "answers-round-1.json"))
        two = [a for a in rec["answers"] if a["number"] == 2][0]
        self.assertFalse(two["answered"])
        good = load_contract("tool-lending-ko", "contract.good.json")
        n = Q.display_numbers(good)["question"][two["question"]]
        self.assertIn("Item 2 of the form (`[\ub2f5\ud560 \uac83 2]`, question %d on the page)" % n, self.text)
        observed = load_contract("tool-lending-ko", "contract.observed.json")
        self.assertEqual(len(observed["walk"]["observations"]), 5)
        self.assertEqual(len(observed["walk"]["build"]["assumed_released"]), 4)
        self.assertIn("treats four steps as in scope", self.text)
        self.assertEqual(c["version"]["number"], 6)
        self.assertEqual([r["version"] for r in c["rounds"]], [5])
        self.assertEqual(good["version"]["number"], 4)


class G9DisplayNumbers(unittest.TestCase):
    """Outputs a person reads name questions and steps as the hand-off and the page do."""

    def test_observation_form_heads_have_no_ids_and_match_the_hand_off(self):
        for name in ROUND_CASES:
            c = load_contract(name, "contract.round2.json")
            text = RO.form(c)
            md = B.to_markdown(B.build(c))
            checks = {re.sub(r"^- \[[^\]]+\] ", "", l) for l in md.split("\n") if re.match(r"^- \[[^\]]+\] ", l)}
            for line in text.split("\n"):
                if not line.startswith("["):
                    continue
                with self.subTest(case=name, line=line):
                    self.assertIsNone(ID.search(line))
                    m = re.match(r"^\[(?:\ud655\uc778|Check) \d+\] (.*)$", line)
                    if m:
                        self.assertIn(m.group(1), checks)
            self.assertRegex(text, r"\n(?:\ud56d\ubaa9|Item): TASK-\d+ ")   # the key lines keep the ids

    def test_filled_observation_form_is_still_read(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        with open(os.path.join(case_dir("tool-lending-ko"), "observations.virtual.md"), encoding="utf-8") as f:
            out = RO.record(c, f.read())
        self.assertEqual(len(out["walk"]["observations"]), 5)

    def test_comparison_text_has_no_ids_outside_the_rule_lines(self):
        for name, f in (("tool-lending-ko", "contract.observed.json"), ("tool-lending-ko", "contract.observed-defective.json"),
                        ("async-processing", "contract.observed.json"),
                        ("async-processing", "contract.observed-defective.json")):
            c = load_contract(name, f)
            r = C.compare(c)
            text = C.as_text(r, c)
            for line in text.split("\n"):
                if re.match(r"^  [A-Z_]+ \S+", line):     # rule violation lines, as the checker writes them
                    continue
                with self.subTest(case=name, file=f, line=line):
                    self.assertIsNone(ID.search(line))
            if r["assumed_released"]:
                self.assertTrue(all(ID.match(s) for s in r["assumed_released"]))   # --json keeps the ids

    def test_answer_form_items_name_the_page_number(self):
        for name in ROUND_CASES:
            for f in ("contract.good.json", "contract.round2.json"):
                c = load_contract(name, f)
                pl = Q.plan(c)
                nums = Q.display_numbers(c)
                lines = [l for l in Q.form_text(c, pl).split("\n") if Q.HEADER.match(l)]
                self.assertEqual(len(lines), len(pl["ask"]))
                for cand, line in zip(pl["ask"], lines):
                    with self.subTest(case=name, file=f, item=cand["n"]):
                        if cand["kind"] == "proposal":
                            n = nums["proposal"][cand["id"]]
                            words = ("\ud398\uc774\uc9c0\uc758 \uc81c\uc548 %d" % n, "proposal %d on the page" % n)
                        else:
                            n = Q.unit_number(nums, {"id": cand["id"], "primary": Q.index(c)[cand["id"]]}, c)
                            words = ("\ud398\uc774\uc9c0\uc758 \uc9c8\ubb38 %d" % n, "question %d on the page" % n)
                        self.assertTrue(line.endswith(("(%s)" % words[0], "(%s)" % words[1])), line)
                        self.assertEqual(int(Q.HEADER.match(line).group(1)), cand["n"])

    def test_a_form_made_now_is_still_read(self):
        c = load_contract("tool-lending-ko", "contract.good.json")
        text = Q.form_text(c, Q.plan(c)).replace("\ub2f5:\n", "\ub2f5: \uc608\n", 1)
        import record_answers as RA
        rec = RA.record(c, text, "answers-round-1.md")
        self.assertEqual([a["answered"] for a in rec["answers"]], [True, False, False])

    def test_scope_text_names_the_question(self):
        c = load_contract("tool-lending-ko", "contract.round2.json")
        lines = S.as_text(S.judge(c, "en"), c).split("\n")
        i = lines.index("No single answer lets a step be built now. Question 8 touches the most steps (12).")
        q = [o for o in c["open_items"] if Q.display_numbers(c)["question"].get(o["id"]) == 8][0]["question"]
        self.assertEqual(lines[i + 1], "  Question 8: " + q)
        self.assertNotIn("  Question 8: ", S.as_text(S.judge(c, "en")))   # without the contract: as before


if __name__ == "__main__":
    unittest.main()
