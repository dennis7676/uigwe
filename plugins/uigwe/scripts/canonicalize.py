"""Canonical serialization and hash of a Uigwe contract body.

Standard library only, Python 3.9 compatible.

The hash covers everything except the top-level "meta" object (generation
time, run id), the implementer probe record and the build layer of the Enforce step: walk.observations,
walk.build and the mismatches that record observations (build findings). An
observation names the hash of the contract it observed, so recording it does
not change that hash. Lists of objects with an "id" are sorted by id, and lists of
id references are sorted, because their order carries no meaning. Other
lists (options, change notes) keep their order. Keys are sorted and the JSON
is written without insignificant whitespace, as UTF-8.

Usage:
  python3 scripts/canonicalize.py CONTRACT.json          # prints sha256:<hex>
  python3 scripts/canonicalize.py CONTRACT.json --print  # prints the canonical JSON
"""
import argparse
import hashlib
import json
import re
import sys

EXCLUDED_TOP_LEVEL = ("meta", "implementer_probe")

# Keys whose values are lists of id references with no meaningful order.
REF_LIST_KEYS = frozenset([
    "excerpts", "user_types", "derived_from", "evidence", "addresses", "resolves",
    "applies_to", "affects", "for", "decisions", "conflict",
    # walk section ("path" and "via" keep their order)
    "basis", "granted_to", "requirements", "user_conditions", "done", "hypotheses", "predictions", "scope",
    "refs", "intent_refs", "placement_refs",
    # question rounds ("asked" keeps its order: it numbers the questions of the form)
    "depends_on", "pictured",
])

_ID = re.compile(r"^([A-Z]+)-(\d+)$")


def _id_key(value):
    m = _ID.match(value)
    if m:
        return (m.group(1), int(m.group(2)), value)
    return (value, -1, value)


def _normalize(value, key=None):
    if isinstance(value, dict):
        return {k: _normalize(v, k) for k, v in value.items()}
    if isinstance(value, list):
        items = [_normalize(v) for v in value]
        if items and all(isinstance(v, dict) and isinstance(v.get("id"), str) for v in items):
            return sorted(items, key=lambda v: _id_key(v["id"]))
        if key in REF_LIST_KEYS and all(isinstance(v, str) for v in items):
            return sorted(items, key=_id_key)
        return items
    return value


def without_build(contract):
    """The contract without its build layer (see the module text). A contract without one is returned as it is."""
    walk = contract.get("walk")
    if not isinstance(walk, dict):
        return contract
    if not (walk.get("observations") or "build" in walk
            or any(isinstance(m, dict) and m.get("observations") for m in walk.get("mismatches") or [])):
        return contract
    walk = dict(walk)
    walk["observations"] = []
    walk.pop("build", None)
    walk["mismatches"] = [m for m in walk.get("mismatches") or [] if not (isinstance(m, dict) and m.get("observations"))]
    out = dict(contract)
    out["walk"] = walk
    return out


def canonical_body(contract):
    """Return the canonical JSON bytes of the contract body."""
    body = {k: v for k, v in without_build(contract).items() if k not in EXCLUDED_TOP_LEVEL}
    text = json.dumps(_normalize(body), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return text.encode("utf-8")


def contract_hash(contract):
    return "sha256:" + hashlib.sha256(canonical_body(contract)).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Print the canonical hash of a Uigwe contract.")
    ap.add_argument("contract")
    ap.add_argument("--print", dest="show", action="store_true", help="print the canonical JSON instead of the hash")
    args = ap.parse_args(argv)
    with open(args.contract, encoding="utf-8") as f:
        contract = json.load(f)
    if args.show:
        sys.stdout.write(canonical_body(contract).decode("utf-8") + "\n")
    else:
        print(contract_hash(contract))
    return 0


if __name__ == "__main__":
    sys.exit(main())
