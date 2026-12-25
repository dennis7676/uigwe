"""Shared helpers for the Uigwe tests."""
import json
import os
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.join(REPO, "plugins", "uigwe")   # the plugin folder: scripts, docs, schema, evals, examples
SCRIPTS = os.path.join(ROOT, "scripts")
CASES_DIR = os.path.join(ROOT, "evals", "cases")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import canonicalize  # noqa: E402,F401
import check_contract  # noqa: E402,F401


def doc_path(name):
    """Where a document lives: the guide and the ignore list at the repository root, the skill in its own folder,
    everything else in the plugin folder."""
    places = {"README.md": os.path.join(REPO, "README.en.md"), ".gitignore": os.path.join(REPO, ".gitignore"),
              "SKILL.md": os.path.join(ROOT, "skills", "uigwe", "SKILL.md")}
    return places.get(name, os.path.join(ROOT, name))


def case_names():
    return sorted(d for d in os.listdir(CASES_DIR) if os.path.isdir(os.path.join(CASES_DIR, d)))


def unseen(name):
    """A case kept unseen for first-time runs (expected.json "unseen"): no example page shows its sentences."""
    return bool(load_case(name).get("unseen"))


def case_dir(name):
    return os.path.join(CASES_DIR, name)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_case(name):
    return load_json(os.path.join(case_dir(name), "expected.json"))


def load_contract(name, file_name):
    return load_json(os.path.join(case_dir(name), file_name))


def probe_fixture(name, folder, file_name="contract.round2.json", stale=False):
    shutil.copytree(case_dir(name), folder)
    c = load_contract(name, file_name)
    digest = canonicalize.contract_hash(c)
    c["implementer_probe"] = {"run": "unit-test", "input_hash": digest, "contract_hash": digest, "findings": []}
    if stale:
        c["version"]["number"] += 1
    path = os.path.join(folder, "contract.probed.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False)
    return path


def run(contract, name):
    return check_contract.check(contract, case_dir(name))


def keys(violations):
    return sorted((v["code"], v["item"], v.get("field")) for v in violations)
