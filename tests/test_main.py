"""The setup, config and example commands, and the sample output both guides show."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest

from helpers import REPO, ROOT, SCRIPTS

MAIN = os.path.join(SCRIPTS, "main.py")


def run_main(*args, **env):
    keep = {k: v for k, v in os.environ.items() if k not in ("XDG_CONFIG_HOME", "UIGWE_DIRECTORY")}
    if "HOME" not in env:   # the example must not depend on the settings of the person who runs the suite
        keep["XDG_CONFIG_HOME"] = os.path.join(tempfile.gettempdir(), "uigwe-no-config")
    keep.update(env, PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, MAIN] + list(args), env=keep, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout.decode("utf-8"), p.stderr.decode("utf-8")


class Example(unittest.TestCase):
    def test_example_shows_open_questions_and_what_can_start(self):
        code, out, err = run_main("example")
        self.assertEqual(code, 0, err)
        self.assertIn("Record check: PASS", out)
        self.assertIn("Steps that can start now: 0 of 10", out)
        self.assertIn("How does the user find the result after leaving the page?", out)

    def test_both_guides_show_the_real_output(self):
        for guide, lang in (("README.en.md", "en"), ("README.md", "ko")):
            with open(os.path.join(REPO, guide), encoding="utf-8") as f:
                shown = re.search(r"^```text\n(.*?)^```$", f.read(), re.M | re.S).group(1)
            with self.subTest(guide=guide):
                self.assertEqual(run_main("example", "--lang", lang)[1], shown)

    def test_example_leaves_the_shipped_cases_alone(self):
        with open(os.path.join(SCRIPTS, "example.json"), encoding="utf-8") as f:
            cases = json.load(f)
        folders = [os.path.join(ROOT, cases[lang]["folder"]) for lang in ("en", "ko")]
        before = [sorted(os.listdir(f)) for f in folders]
        run_main("example")
        run_main("example", "--lang", "ko")
        self.assertEqual([sorted(os.listdir(f)) for f in folders], before)


class Settings(unittest.TestCase):
    def test_second_setup_keeps_the_first_choice(self):
        with tempfile.TemporaryDirectory() as home:
            first, second = os.path.join(home, "plans"), os.path.join(home, "other")
            os.mkdir(first)
            os.mkdir(second)
            self.assertIn("Settings created.", run_main("setup", "--directory", first, HOME=home)[1])
            self.assertIn("Existing settings preserved.", run_main("setup", "--directory", second, HOME=home)[1])
            cfg = json.loads(run_main("config", HOME=home)[1])
            self.assertEqual(os.path.realpath(cfg["directory"]), os.path.realpath(first))

    def test_the_language_setting_changes_the_example(self):
        with tempfile.TemporaryDirectory() as home:
            os.makedirs(os.path.join(home, ".config", "uigwe"))
            with open(os.path.join(home, ".config", "uigwe", "config.json"), "w", encoding="utf-8") as f:
                json.dump({"version": 1, "language": "ko"}, f)
            self.assertIn("기록 검사: PASS", run_main("example", HOME=home)[1])
            self.assertIn("Record check: PASS", run_main("example", "--lang", "en", HOME=home)[1])

    def test_config_before_setup_says_what_to_do(self):
        with tempfile.TemporaryDirectory() as home:
            code, _, err = run_main("config", HOME=home)
            self.assertEqual(code, 1)
            self.assertIn("Run setup --directory", err)

    def test_a_missing_folder_is_reported(self):
        with tempfile.TemporaryDirectory() as home:
            code, _, err = run_main("setup", "--directory", os.path.join(home, "absent"), HOME=home)
            self.assertEqual(code, 1)
            self.assertIn("Check the folder", err)
            self.assertFalse(os.path.exists(os.path.join(home, ".config")))


if __name__ == "__main__":
    unittest.main()
