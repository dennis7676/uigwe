"""Deterministic checker for Uigwe contracts.

Standard library only, Python 3.9 compatible.

The record rules check sources, excerpts, requirements and decisions. Walk rules
check the optional "walk" section: user conditions, provisional components,
tasks with state transitions, experience predictions and intent mismatches.

Exit codes:
  0  pass: no violations
  1  violations found (including schema errors)
  2  insufficient input: the contract has no active "must" requirement

Usage:
  python3 scripts/check_contract.py CONTRACT.json [--base-dir DIR] [--json]

Source paths in the contract are resolved relative to the contract file,
or relative to --base-dir when given.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import canonicalize  # noqa: E402
import option_outcomes
import interview_round as I
import probe_record
import question_round as Q  # noqa: E402

SCHEMA_PATH = os.path.join(HERE, os.pardir, "schema", "contract.schema.json")

EXIT_PASS = 0
EXIT_VIOLATION = 1
EXIT_INSUFFICIENT = 2

# States every operation kind must account for. Each state needs either a
# reference to a decision / open item / hypothesis / requirement, or an
# explicit "not_applicable" reason.
REQUIRED_STATES = {
    "display": ["ready", "empty", "load_error"],
    "submit": ["success", "validation_error", "failure", "duplicate"],
    "async": ["pending", "success", "failure", "revisit"],
}

# A quote must start at a sentence boundary: at the start of a line (after an
# optional list marker, heading marker or blockquote marker), or after a
# sentence terminator and whitespace.
START_PREFIX = re.compile(r"^\s*(?:(?:[-*+]|\d+[.)])\s+|>\s*|#{1,6}\s+)?$")
# Markdown table cells are sentence boundaries too: a quote may start right
# after a cell separator and end right before one. Korean PRDs often put rules
# in tables and leave the period off.
TABLE_CELL_START = re.compile(r"^\s*\|(?:[^|]*\|)*\s*$")
TABLE_CELL_END = re.compile(r"^\s*\|")
AFTER_TERMINATOR = re.compile(r"[.!?\u3002][\"'\u201d\u2019)\]]*\s+$")
ENDS_WITH_TERMINATOR = re.compile(r"[.!?\u3002][\"'\u201d\u2019)\]]*$")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")
# Words that state an expectation, not a rule (docs/procedure.md, Step 1.7). A decided choice that uses one
# is reported as a warning: the sentence is usually a hypothesis.
GUESS_WORDS = re.compile("\ubcf4\ud1b5|\ub300\uac1c|\ub300\uccb4\ub85c|\uc544\ub9c8|\uc608\uc0c1|"
                         r"\b(?:usually|typically|probably|expected)\b", re.I)
# Most open proposals the user is asked to confirm at once (docs/procedure.md, Step 1.9). More is a warning.
PROPOSAL_CAP = 12
# Ids made by a later step (docs/procedure.md): a reference to one of them before its section exists is "not made
# yet", not an id that does not exist.
LATER_SECTIONS = {p: ("walk", "Step 2 (Walk)") for p in ("UC", "SCR", "DATA", "PERM", "TIME", "REC", "FRAME",
                                                           "TASK", "ST", "TR", "XP", "MIS", "OBS")}
LATER_SECTIONS.update({p: ("picture", "Step 3a (Illustrate)") for p in ("STEP", "FLOW", "LANE", "PART", "CH",
                                                                         "MOVE", "LINE", "ENT", "REL")})
LATER_SECTIONS["ANS"] = ("rounds", "the first question round")


def _has_section(contract, name):
    return bool(contract.get(name))

# Every transition names these five components (reference or not_applicable).
TRANSITION_PARTS = ("screen", "data", "permission", "time", "recovery")
PART_PREFIX = {"screen": "SCR", "data": "DATA", "permission": "PERM", "time": "TIME", "recovery": "REC"}
COMPONENT_LISTS = ("screens", "data", "permissions", "timings", "recoveries")
# Information an experience prediction must carry.
PREDICTION_DETAIL = ("situation", "action", "visible_response", "hidden_behavior", "wait", "next_actions",
                     "result", "verify")
HYPOTHESIS_PREFIXES = ("HYP", "OPEN")

# Picture section (format 0.3): what the Illustrate page draws.
STRUCTURE_PARTS = ("ui", "design", "structure", "backend")
STEP_LABEL_MAX = {"ko": 16, "en": 28}
HANGUL = re.compile("[\uac00-\ud7a3]")
PICTURE_REFS = {
    "facts": {"EX", "DEC"},
    "steps": {"TASK", "ST", "TR", "DEC", "EX"},
    "structure": {"EX", "REQ", "CON", "DEC", "OPEN", "HYP", "SCR", "DATA", "PERM", "TIME", "REC", "HAND", "TR"},
    "channels": {"EX", "REQ", "DEC", "OPEN", "HYP"},
    "data_flows": {"EX", "REQ", "CON", "DEC", "OPEN", "HYP", "TR", "DATA"},
    "intent": {"REQ", "EX"},
    "rule": {"DEC", "CON", "OPEN", "HYP"},
    "experience": {"XP"},
    "link": {"MIS", "OPEN", "HYP"},
    "edges": {"TR", "DEC", "EX", "OPEN", "HYP"},
    "summary": {"EX", "REQ", "CON", "DEC", "OPEN", "HYP", "MIS", "TR", "DATA"},
    # what settles or asks a part of a step: the branch criterion, how the user learns a result, an empty field
    "answers": {"DEC", "EX", "OPEN", "HYP", "MIS"},
}

# Section summaries of the Illustrate page: one per picture, one or two sentences, each at most
# SUMMARY_MAX characters, written for people (no internal ids).
SUMMARY_KEYS = ("service_flow", "structure", "data_flows", "intent_links")
SUMMARY_MAX = 60
SUMMARY_MAX_SENTENCES = 2
SUMMARY_ID = re.compile(r"\b[A-Z]+-\d+\b")
SUMMARY_STOP = re.compile(r"[.?!\u3002](?=\s|$)")
PROPOSAL_WORDS = ("\uc81c\uc548", "propos")


def is_build_finding(m):
    """A mismatch that records an observation of the build and whose cause is the implementation: it goes back to
    the implementer, so it is not a question for the user and holds no pre-build scope."""
    return bool(m.get("observations")) and m.get("cause") == "implementation"


def question_units(contract):
    """The questions a person has to answer, one per issue, in contract order.

    Every open open item is a question. An open mismatch joins the open item it
    is settled through (handling.planning), or the one open item that its
    predictions rest on (not for a mismatch that records observations of the
    build); otherwise it is a question of its own. Each unit is a
    dict: id (the open item or mismatch that carries anchor and option_effects),
    primary, mismatches, kind, severity, options."""
    opens = [o for o in contract.get("open_items") or [] if o.get("status") == "open"]
    open_ids = [o.get("id") for o in opens]
    walk = contract.get("walk") or {}
    preds = {x.get("id"): x for x in walk.get("predictions") or []}
    units = {}
    order = []
    for o in opens:
        units[o["id"]] = {"id": o["id"], "primary": o, "mismatches": []}
        order.append(o["id"])
    for m in walk.get("mismatches") or []:
        if m.get("status") != "open" or is_build_finding(m):
            continue
        target = ((m.get("handling") or {}).get("planning") or {}).get("open_item")
        # A build finding (a mismatch that records observations) is asked on its own unless it names its planning.
        if target not in open_ids and not m.get("observations"):
            cands = []
            for xid in m.get("predictions") or []:
                for h in (preds.get(xid) or {}).get("hypotheses") or []:
                    if h in open_ids and h not in cands:
                        cands.append(h)
            target = cands[0] if len(cands) == 1 else None
        if target in units:
            units[target]["mismatches"].append(m)
        else:
            units[m["id"]] = {"id": m["id"], "primary": m, "mismatches": [m]}
            order.append(m["id"])
    out = []
    for uid in order:
        u = units[uid]
        p = u["primary"]
        members = [p] + [m for m in u["mismatches"] if m is not p]
        u["kind"] = p.get("kind")
        u["severity"] = "critical" if any(x.get("severity") == "critical" for x in members) else "minor"
        u["core"] = ((p.get("start_impact") or {}).get("level", "core") == "core" if
                     contract.get("start_policy") == "core_questions" else
                     u["kind"] == "blank" or u["severity"] == "critical")
        if uid.startswith("MIS-"):
            u["options"] = list(((p.get("handling") or {}).get("small_test") or {}).get("options") or [])
        else:
            u["options"] = list(p.get("options") or [])
        out.append(u)
    return out


# ---------------------------------------------------------------------------
# Minimal JSON Schema validator (the subset used by contract.schema.json)
# ---------------------------------------------------------------------------

def _type_ok(value, name):
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if name == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    raise ValueError("unsupported schema type: %s" % name)


def _resolve(ref, root):
    if not ref.startswith("#/"):
        raise ValueError("only local $ref is supported: %s" % ref)
    node = root
    for part in ref[2:].split("/"):
        node = node[part]
    return node


def validate_schema(value, schema, root=None, path="$"):
    """Return a list of (path, message) for every schema error."""
    root = schema if root is None else root
    errors = []
    if "$ref" in schema:
        return validate_schema(value, _resolve(schema["$ref"], root), root, path)
    if "oneOf" in schema:
        passing = [s for s in schema["oneOf"] if not validate_schema(value, s, root, path)]
        if len(passing) != 1:
            errors.append((path, "must match exactly one allowed form (matched %d)" % len(passing)))
        return errors
    if "const" in schema and value != schema["const"]:
        errors.append((path, "must be %r" % (schema["const"],)))
        return errors
    if "enum" in schema and value not in schema["enum"]:
        errors.append((path, "must be one of %r" % (schema["enum"],)))
        return errors
    if "type" in schema:
        names = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
        if not any(_type_ok(value, n) for n in names):
            errors.append((path, "must be of type %s" % "/".join(names)))
            return errors
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            errors.append((path, "must not be empty" if schema["minLength"] == 1 else "too short"))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append((path, "does not match pattern %s" % schema["pattern"]))
    if isinstance(value, int) and not isinstance(value, bool) and "minimum" in schema:
        if value < schema["minimum"]:
            errors.append((path, "must be >= %s" % schema["minimum"]))
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            errors.append((path, "needs at least %d item(s)" % schema["minItems"]))
        if "items" in schema:
            for i, item in enumerate(value):
                errors.extend(validate_schema(item, schema["items"], root, "%s[%d]" % (path, i)))
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                errors.append((path, "missing required field '%s'" % key))
        props = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key in sorted(value):
            sub = "%s.%s" % (path, key)
            if key in props:
                errors.extend(validate_schema(value[key], props[key], root, sub))
            elif extra is False:
                errors.append((sub, "unknown field"))
            elif isinstance(extra, dict):
                errors.extend(validate_schema(value[key], extra, root, sub))
    return errors


def load_schema():
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# Contract checks
# ---------------------------------------------------------------------------

def _id_key(oid):
    m = re.match(r"^([A-Z]+)-(\d+)$", oid or "")
    return (m.group(1), int(m.group(2))) if m else (oid or "", 0)


def _norm(text):
    return " ".join((text or "").split()).rstrip(".").lower()


def _numbers(text):
    return {m.group(0).replace(",", "") for m in NUMBER.finditer(text)}


class _Checker(object):
    def __init__(self, contract, base_dir):
        self.c = contract
        self.base_dir = base_dir
        self.violations = []
        self.index = {}
        self.verified_quotes = {}
        self.held = []
        self.warnings = []
        self.texts = {}
        self.bulk_decisions = set()

    def add(self, code, item, message, field=None):
        v = {"code": code, "item": item, "message": message}
        if field is not None:
            v["field"] = field
        self.violations.append(v)

    # -- ids and references -------------------------------------------------

    def build_index(self):
        collections = ["sources", "excerpts", "user_types", "requirements", "constraints",
                       "decisions", "hypotheses", "open_items", "operations"]
        for name in collections:
            for obj in self.c[name]:
                self._register(obj)
        for obj in self.c["design"]["handoff_points"]:
            self._register(obj)
        walk = self.c.get("walk")
        if walk:
            for name in ("user_conditions", "tasks", "predictions", "mismatches", "observations"):
                for obj in walk[name]:
                    self._register(obj)
            for name in COMPONENT_LISTS:
                for obj in walk["components"][name]:
                    self._register(obj)
            for frame in walk["components"].get("frames", []):
                self._register(frame)
            for task in walk["tasks"]:
                for obj in task["states"] + task["transitions"]:
                    self._register(obj)
        pic = self.c.get("picture")
        if pic:
            flow = pic["service_flow"]
            for obj in flow["lanes"] + flow["steps"] + flow["edges"] + pic.get("channels", []) \
                    + pic["data_flows"] + pic["intent_links"] + pic.get("entities", []) + pic.get("relations", []):
                self._register(obj)
            for part in STRUCTURE_PARTS:
                for obj in pic["structure"].get(part, []):
                    self._register(obj)
        for rnd in self.c.get("rounds") or []:
            for obj in rnd.get("answers") or []:
                self._register(obj)

    def _register(self, obj):
        oid = obj["id"]
        if oid in self.index:
            self.add("DUPLICATE_ID", oid, "id is used more than once")
        else:
            self.index[oid] = obj

    def refs(self, owner, field, ids, prefixes=None):
        """Return the ids that exist; report the ones that do not."""
        ok = []
        for rid in ids:
            prefix = rid.split("-", 1)[0]
            if rid in self.index and prefixes and prefix not in prefixes:
                self.add("DANGLING_REF", owner, "reference %s is a %s; this field takes %s"
                         % (rid, prefix, ", ".join(sorted(prefixes))), field)
            elif rid not in self.index:
                self.add("DANGLING_REF", owner, self._missing_message(rid, prefix), field)
            else:
                ok.append(rid)
        return ok

    def _missing_message(self, rid, prefix):
        """Tell a step or item that is not made yet (its section is still missing) from an id that does not exist."""
        section = LATER_SECTIONS.get(prefix)
        if section and not _has_section(self.c, section[0]):
            return ("reference %s is not made yet: %s does not exist until %s. Leave the field out until then, or "
                    "point at an existing id" % (rid, section[0], section[1]))
        if section:
            return "reference %s does not exist: %s has no such id" % (rid, section[0])
        return "reference %s does not exist" % rid

    # -- excerpts -----------------------------------------------------------

    def check_excerpts(self):
        texts = self.texts
        for src in self.c["sources"]:
            path = os.path.join(self.base_dir, src["path"])
            try:
                with open(path, encoding="utf-8") as f:
                    texts[src["id"]] = f.read().replace("\r\n", "\n")
            except (IOError, OSError, UnicodeDecodeError) as exc:
                self.add("SOURCE_MISSING", src["id"], "cannot read %s (%s)" % (src["path"], exc.__class__.__name__))
        for ex in self.c["excerpts"]:
            if not self.refs(ex["id"], "source", [ex["source"]], {"SRC"}):
                continue
            text = texts.get(ex["source"])
            if text is None:
                continue
            self._check_quote(ex, text)

    def _check_quote(self, ex, text):
        lines = text.split("\n")
        line, col, quote = ex["location"]["line"], ex["location"]["column"], ex["quote"]
        if line > len(lines) or col - 1 > len(lines[line - 1]):
            self.add("QUOTE_LOCATION_INVALID", ex["id"], "line %d column %d is outside the source" % (line, col))
            return
        start = sum(len(l) + 1 for l in lines[:line - 1]) + col - 1
        actual = text[start:start + len(quote)]
        if actual != quote:
            self.add("ALTERED_QUOTE", ex["id"],
                     "quote differs from the source at line %d column %d; source has %r" % (line, col, actual))
            return
        self.verified_quotes[ex["id"]] = quote
        prefix = lines[line - 1][:col - 1]
        end = start + len(quote)
        line_end = text.find("\n", end)
        suffix = text[end:] if line_end == -1 else text[end:line_end]
        in_table = lines[line - 1].lstrip().startswith("|")
        start_ok = bool(START_PREFIX.match(prefix) or AFTER_TERMINATOR.search(prefix)
                        or (in_table and TABLE_CELL_START.match(prefix)))
        end_ok = (suffix.strip() == ""
                  or (bool(ENDS_WITH_TERMINATOR.search(quote)) and suffix[:1].isspace())
                  or (in_table and "\n" not in quote and bool(TABLE_CELL_END.match(suffix))))
        if not (start_ok and end_ok):
            where = "start" if not start_ok else "end"
            self.add("TRUNCATED_QUOTE", ex["id"],
                     "quote does not %s at a sentence boundary; whole sentences keep negations and conditions" % where)

    # -- user types, requirements, constraints, decisions --------------------

    def check_user_types(self):
        for ut in self.c["user_types"]:
            if not ut["excerpts"]:
                self.add("USER_TYPE_UNSOURCED", ut["id"], "user type has no source excerpt")
            self.refs(ut["id"], "excerpts", ut["excerpts"], {"EX"})
        covered = set()
        for r in self.active_requirements():
            covered.update(r["user_types"])
        for ut in self.c["user_types"]:
            if ut["id"] not in covered:
                self.add("USER_TYPE_UNCOVERED", ut["id"], "no active requirement covers this user type")

    def active_requirements(self):
        return [r for r in self.c["requirements"] if r["status"] == "active"]

    def check_requirements(self):
        for r in self.c["requirements"]:
            self.refs(r["id"], "excerpts", r["excerpts"], {"EX"})
            self.refs(r["id"], "user_types", r["user_types"], {"UT"})
            for a in r.get("assumed_numbers", []):
                self.refs(r["id"], "assumed_numbers", [a["hypothesis"]], {"HYP"})
            if r["status"] == "active" and not r["excerpts"]:
                self.add("UNSOURCED_REQUIREMENT", r["id"], "requirement has no source excerpt")

    def check_constraints(self):
        for k in self.c["constraints"]:
            self.refs(k["id"], "derived_from", k["derived_from"], {"REQ"})
            self.refs(k["id"], "excerpts", k.get("excerpts", []), {"EX"})

    def check_decisions(self):
        for d in self.c["decisions"]:
            valid = self.refs(d["id"], "evidence", d["evidence"], {"EX"})
            if d["status"] == "proposed":
                # A proposal is what the agent filled in; the user confirms it. It needs the reason, not a quote.
                if not d.get("rationale"):
                    self.add("PROPOSAL_WITHOUT_REASON", d["id"],
                             "a proposed decision needs a rationale: why the agent proposes it and what no source says",
                             "rationale")
                if self.c.get("start_policy") == "core_questions" or d.get("probe_sources"):
                    for field in ("choice", "rationale", "rework"):
                        if not d.get(field, "").strip():
                            self.add("PROPOSAL_DETAIL_MISSING", d["id"], "a proposal needs a nonempty %s" % field,
                                     field)
            elif not d["evidence"]:
                self.add("UNSUPPORTED_DECISION", d["id"], "decision has no evidence excerpt")
            elif not valid:
                self.add("UNSUPPORTED_DECISION", d["id"], "none of the evidence excerpts exist")
            if d["status"] == "decided":
                guess = GUESS_WORDS.search(d.get("choice", ""))
                if guess:
                    self.warn("DECIDED_GUESS_WORD", d["id"], "the choice says '%s', a guess word; record the guessed "
                              "part as an unverified hypothesis, not as a decided decision" % guess.group(0), "choice")
            self.refs(d["id"], "steps", d.get("steps", []), {"STEP"})
            self.refs(d["id"], "addresses", d["addresses"], {"REQ", "CON"})
            self.refs(d["id"], "resolves", d.get("resolves", []), {"REQ"})
            self.refs(d["id"], "applies_to", d.get("applies_to", []), {"UT"})
            for ex in d.get("excluded_user_types", []):
                self.refs(d["id"], "excluded_user_types", [ex["user_type"]], {"UT"})
                self.refs(d["id"], "excluded_user_types", ex["evidence"], {"EX"})
                if not ex["evidence"]:
                    self.add("UNSUPPORTED_EXCLUSION", d["id"],
                             "exclusion of %s has no evidence excerpt" % ex["user_type"], "excluded_user_types")
            for a in d.get("assumed_numbers", []):
                self.refs(d["id"], "assumed_numbers", [a["hypothesis"]], {"HYP"})
            if d["status"] == "discretion" and not d.get("bounds"):
                self.add("DISCRETION_WITHOUT_BOUNDS", d["id"], "discretion decision has no bounds")

    def _requirements_of_decision(self, d):
        """Requirement ids a decision covers, directly or through constraints."""
        out = []
        for rid in d["addresses"]:
            obj = self.index.get(rid)
            if obj is None:
                continue
            if rid.startswith("REQ-"):
                out.append(rid)
            elif rid.startswith("CON-"):
                out.extend(x for x in obj["derived_from"] if x in self.index)
        return out

    def check_links(self):
        linked = set()
        for d in self.c["decisions"]:
            linked.update(self._requirements_of_decision(d))
        for item in self.c["open_items"] + self.c["hypotheses"]:
            linked.update(item["affects"])
            linked.update(item.get("conflict", []))
        for r in self.active_requirements():
            if r["priority"] == "must" and r["id"] not in linked:
                self.add("UNLINKED_REQUIREMENT", r["id"],
                         "must requirement is not addressed by a decision, constraint, open item or hypothesis")

    def _support(self, excerpt_ids):
        nums = set()
        for eid in excerpt_ids:
            if eid in self.verified_quotes:
                nums |= _numbers(self.verified_quotes[eid])
        return nums

    def _check_numbers(self, obj, text, support):
        allowed = set(support)
        for a in obj.get("assumed_numbers", []):
            if a["hypothesis"] in self.index:
                allowed.add(a["value"].replace(",", ""))
        missing = sorted(_numbers(text) - allowed)
        if missing:
            self.add("UNSUPPORTED_NUMBER", obj["id"],
                     "number(s) %s do not appear in the linked source excerpts and are not declared as assumptions"
                     % ", ".join(missing), ",".join(missing))

    def check_proposal_cap(self):
        """Open proposals are what the user confirms. Asking more than PROPOSAL_CAP at once is a warning."""
        proposals = [d["id"] for d in self.c["decisions"] if d["status"] == "proposed"]
        if len(proposals) > PROPOSAL_CAP:
            self.warn("PROPOSALS_OVER_CAP", "decisions",
                      "%d proposals wait for the user's confirmation, more than %d; keep the ones that hold the "
                      "start scope most, and leave the rest to the implementer or to a later round"
                      % (len(proposals), PROPOSAL_CAP))

    def check_numbers(self):
        req_ex = {r["id"]: r["excerpts"] for r in self.c["requirements"]}
        con = {k["id"]: k for k in self.c["constraints"]}
        for r in self.active_requirements():
            self._check_numbers(r, r["statement"], self._support(r["excerpts"]))
        for k in self.c["constraints"]:
            ids = list(k.get("excerpts", []))
            for rid in k["derived_from"]:
                ids.extend(req_ex.get(rid, []))
            self._check_numbers(k, k["statement"], self._support(ids))
        for d in self.c["decisions"]:
            ids = list(d["evidence"])
            for rid in d["addresses"]:
                if rid in req_ex:
                    ids.extend(req_ex[rid])
                elif rid in con:
                    ids.extend(con[rid].get("excerpts", []))
                    for sub in con[rid]["derived_from"]:
                        ids.extend(req_ex.get(sub, []))
            support = self._support(ids)
            if d["id"] in self.bulk_decisions:
                support.update(_numbers(d["choice"]))
            self._check_numbers(d, d["choice"], support)

    def check_conflicts(self):
        by_key = {}
        for r in self.active_requirements():
            for a in r.get("asserts", []):
                by_key.setdefault(a["key"], []).append((r["id"], a["value"]))
        resolutions = [set(d.get("resolves", [])) for d in self.c["decisions"]]
        resolutions += [set(o.get("conflict", [])) for o in self.c["open_items"]]
        for key in sorted(by_key):
            entries = by_key[key]
            pairs = set()
            for i in range(len(entries)):
                for j in range(i + 1, len(entries)):
                    (a, va), (b, vb) = entries[i], entries[j]
                    if va != vb and a != b:
                        pairs.add(tuple(sorted((a, b))))
            for a, b in sorted(pairs):
                if any({a, b} <= s for s in resolutions):
                    continue
                self.add("REQUIREMENT_CONFLICT", "%s|%s" % (a, b),
                         "requirements set '%s' to different values and no decision resolves it "
                         "and no open item registers it" % key, key)

    def check_operations(self):
        for op in self.c["operations"]:
            self.refs(op["id"], "for", op["for"], {"REQ"})
            states = op["states"]
            for name in REQUIRED_STATES[op["kind"]]:
                if name not in states:
                    self.add("MISSING_STATE", op["id"],
                             "%s operation has no '%s' state (reference or not_applicable reason)" % (op["kind"], name),
                             name)
            for name in sorted(states):
                entry = states[name]
                if "ref" in entry:
                    self.refs(op["id"], "states.%s" % name, [entry["ref"]], {"DEC", "OPEN", "HYP", "REQ"})

    def check_user_type_scope(self):
        for d in self.c["decisions"]:
            if "applies_to" not in d:
                continue
            needed = set()
            for rid in self._requirements_of_decision(d):
                needed.update(self.index[rid]["user_types"])
            excluded = {x["user_type"] for x in d.get("excluded_user_types", []) if x["evidence"]}
            missing = sorted(needed - set(d["applies_to"]) - excluded)
            if missing:
                self.add("NARROWED_USER_TYPE", d["id"],
                         "decision leaves out user type(s) %s that its requirements cover, without an exclusion "
                         "backed by evidence" % ", ".join(missing), ",".join(missing))

    def check_hypotheses(self):
        for h in self.c["hypotheses"]:
            self.refs(h["id"], "affects", h["affects"])
            if "open_item" in h:
                self.refs(h["id"], "open_item", [h["open_item"]], {"OPEN"})
            if h["severity"] == "critical" and h["status"] == "unverified" \
                    and "check" not in h and "open_item" not in h:
                self.add("HYPOTHESIS_UNHANDLED", h["id"],
                         "critical hypothesis needs a small test (check) or an open item for planning")

    def check_open_items(self):
        for o in self.c["open_items"]:
            self.refs(o["id"], "affects", o["affects"])
            self.refs(o["id"], "conflict", o.get("conflict", []), {"REQ"})
            if "resolved_by" in o:
                self.refs(o["id"], "resolved_by", [o["resolved_by"]], {"DEC"})
            options = o.get("options", [])
            if "interview_batch" in o and (o["kind"] != "options" or not o.get("recommendation", "").strip()
                                             or not o.get("anchor")
                                             or len(o.get("option_effects", [])) != len(options)
                                             or not all(e.strip() for e in o.get("option_effects", []))
                                             or (o.get("start_impact") or {}).get("level") != "other"):
                self.add("INTERVIEW_QUESTION_INVALID", o["id"], "record a non-core choice, an anchor, a "
                         "recommendation reason and an effect per option", "interview_batch")
            if "closure_reason" in o and ("interview_batch" not in o or o["status"] != "resolved"
                                           or not o["closure_reason"].strip()):
                self.add("INTERVIEW_QUESTION_INVALID", o["id"], "a closure reason belongs to a resolved "
                         "interview question", "closure_reason")
            if o["kind"] == "options" and len(options) < 2:
                self.add("OPEN_ITEM_INVALID", o["id"], "an 'options' item needs at least two options", "options")
            if o["kind"] == "blank":
                if options:
                    self.add("OPEN_ITEM_INVALID", o["id"], "a 'blank' item must not list options", "options")
                if not o.get("situation_report"):
                    self.add("OPEN_ITEM_INVALID", o["id"],
                             "a 'blank' item needs a situation report for the user", "situation_report")
            if o["status"] == "resolved" and "resolved_by" not in o:
                self.add("OPEN_ITEM_INVALID", o["id"], "a resolved item needs resolved_by", "resolved_by")

    def check_design(self):
        src = self.c["design"]["asset_source"]
        if src["bundle"] is not None and src["version"] is None:
            self.add("DESIGN_ASSET_INCOMPLETE", "design.asset_source", "asset bundle is named without a version",
                     "version")
        if src["bundle"] is None and (src["version"] is not None or src["fallback"] != "minimal-default-tokens"):
            self.add("DESIGN_ASSET_INCOMPLETE", "design.asset_source",
                     "without a bundle, version must be null and fallback must be minimal-default-tokens", "fallback")
        for h in self.c["design"]["handoff_points"]:
            self.refs(h["id"], "decisions", h["decisions"], {"DEC"})
            if self.c.get("walk"):  # screens live in the walk section
                self.refs(h["id"], "screens", h.get("screens", []), {"SCR"})

    # -- walk: tasks, transitions, experience, mismatches ---------------------

    def _hypothesis_level(self, cid):
        """True if a component rests on a hypothesis or an open item."""
        obj = self.index.get(cid)
        if obj is None:
            return False
        return any(b.split("-", 1)[0] in HYPOTHESIS_PREFIXES for b in obj.get("basis", []))

    def check_walk_components(self, walk):
        for uc in walk["user_conditions"]:
            self.refs(uc["id"], "user_type", [uc["user_type"]], {"UT"})
            self.refs(uc["id"], "basis", uc["basis"])
        comps = walk["components"]
        self._check_screen_placement(comps)
        for name in COMPONENT_LISTS:
            for obj in comps[name]:
                self.refs(obj["id"], "basis", obj["basis"], {"EX", "REQ", "CON", "DEC", "HYP", "OPEN"})
        for scr in comps["screens"]:
            if "step" in scr:
                self.refs(scr["id"], "step", [scr["step"]], {"STEP"})
            for b in scr.get("blocks", []):
                if "open" in b:
                    ok = self.refs(scr["id"], "blocks.open", [b["open"]], {"OPEN", "HYP", "MIS", "DEC"})
                    if ok and ok[0].startswith("DEC-") and not self._proposal(ok[0]):
                        self.add("PROPOSAL_SHOWN_AS_DECIDED", scr["id"],
                                 "block names %s as not decided, but it is not a proposal" % ok[0], "blocks.open")
            if "step" in scr and not scr.get("blocks") \
                    and not any(b.split("-", 1)[0] in ("OPEN", "HYP") for b in scr["basis"]):
                self.add("UNDECIDED_WITHOUT_QUESTION", scr["id"],
                         "a screen without blocks is shown as not decided and needs the question it waits on (basis)",
                         "blocks")
        for perm in comps["permissions"]:
            self.refs(perm["id"], "granted_to", perm["granted_to"], {"UT"})
        for t in comps["timings"]:
            if t["wait"] and "notice" not in t:
                self.add("WAIT_WITHOUT_NOTICE", t["id"],
                         "waiting time has no notice (what the user is told, progress, cancelling, leaving)")
            screen = t.get("notice", {}).get("screen")
            if screen:
                self.refs(t["id"], "notice.screen", [screen], {"SCR"})

    def _check_screen_placement(self, comps: dict) -> None:
        for frame in comps.get("frames", []):
            self._check_model_refs(frame["id"], "refs", frame["refs"])
        parents = {}
        for screen in comps["screens"]:
            sid = screen["id"]
            for field, prefix in (("frame", "FRAME"), ("parent", "SCR")):
                if field not in screen:
                    continue
                valid = self.refs(sid, field, [screen[field]], {prefix})
                if field == "parent" and valid:
                    parents[sid] = screen[field]
            if any(field in screen for field in ("frame", "parent", "route", "placement_refs")):
                self._check_model_refs(sid, "placement_refs", screen.get("placement_refs", []))
        visited = set()
        for sid in parents:
            path = set()
            current = sid
            while current in parents and current not in visited and current not in path:
                path.add(current)
                current = parents[current]
            if current in path:
                self.add("SCREEN_PARENT_CYCLE", current, "screen parent references form a cycle", "parent")
            visited.update(path)

    def _edges(self, task, uc=None):
        """Adjacency of a task's states. With a user condition, keep only the
        transitions that its user type (or the named actor) is allowed to do."""
        adj = {}
        user_type = self.index[uc]["user_type"] if uc in self.index else None
        for tr in task["transitions"]:
            if uc is not None and not self._allowed(tr, user_type):
                continue
            adj.setdefault(tr["from"], set()).add(tr["to"])
        return adj

    def _allowed(self, tr, user_type):
        if tr["actor"] == "system":
            return True
        perm = tr.get("permission", {})
        if "ref" not in perm or perm["ref"] not in self.index:
            return True
        actor_type = user_type if tr["actor"] == "user" else tr["actor"]
        return actor_type in self.index[perm["ref"]].get("granted_to", [])

    @staticmethod
    def _reach(adj, starts):
        seen, todo = set(starts), list(starts)
        while todo:
            for nxt in adj.get(todo.pop(), ()):
                if nxt not in seen:
                    seen.add(nxt)
                    todo.append(nxt)
        return seen

    def _completes(self, adj, task, done):
        """Can the task reach a done state, passing through 'via' in order?"""
        front = {task["start"]}
        for stop in task.get("via", []):
            if stop not in self._reach(adj, front):
                return False
            front = {stop}
        return bool(self._reach(adj, front) & done)

    def _holding_mismatch(self, task_id):
        for m in self.c["walk"]["mismatches"]:
            if (m["status"] == "open" and m["severity"] == "critical" and m.get("blocks_completion")
                    and task_id in m["scope"]):
                return m["id"]
        return None

    def check_walk_tasks(self, walk):
        musts = {r["id"] for r in self.active_requirements() if r["priority"] == "must"}
        for task in walk["tasks"]:
            tid = task["id"]
            own = {st["id"]: st for st in task["states"]}
            self.refs(tid, "user_conditions", task["user_conditions"], {"UC"})
            self.refs(tid, "requirements", task["requirements"], {"REQ"})
            if not set(task["requirements"]) & musts:
                self.add("TASK_UNLINKED", tid, "task is not linked to any active must requirement")
            for field, ids in (("start", [task["start"]]), ("done", task["done"]), ("via", task.get("via", []))):
                for sid in ids:
                    if sid not in own:
                        self.add("DANGLING_REF", tid, "state %s is not a state of this task" % sid, field)
            for st in task["states"]:
                if st.get("notify"):
                    self.refs(st["id"], "notify", st["notify"], PICTURE_REFS["answers"])
            for tr in task["transitions"]:
                for field in ("from", "to"):
                    if tr[field] not in own:
                        self.add("DANGLING_REF", tr["id"], "state %s is not a state of %s" % (tr[field], tid), field)
                if tr["actor"].startswith("UT-"):
                    self.refs(tr["id"], "actor", [tr["actor"]], {"UT"})
                for part in TRANSITION_PARTS:
                    entry = tr.get(part)
                    if entry is None:
                        self.add("TRANSITION_REF_MISSING", tr["id"],
                                 "transition does not say which %s it uses (reference or not_applicable reason)" % part,
                                 part)
                    elif "ref" in entry:
                        self.refs(tr["id"], part, [entry["ref"]], {PART_PREFIX[part]})
                time = tr.get("time", {})
                target = own.get(tr["to"])
                if target is not None and target["kind"] == "waiting" and "not_applicable" in time:
                    self.add("WAIT_WITHOUT_NOTICE", tr["id"], "transition into a waiting state has no timing")
            for st in task["states"]:
                end = st.get("end")
                if end and "mismatch" in end:
                    self.refs(st["id"], "end.mismatch", [end["mismatch"]], {"MIS"})
                if end and "basis" in end:
                    self.refs(st["id"], "end.basis", end["basis"])
            self._check_task_graph(task, own)

    def _check_task_graph(self, task, own):
        tid = task["id"]
        done = set(task["done"]) & set(own)
        adj = self._edges(task)
        reachable = self._reach(adj, {task["start"]})
        for sid in task["done"]:
            if sid in own and sid not in reachable:
                self.add("DONE_STATE_UNREACHABLE", tid, "done state %s cannot be reached from the start" % sid, sid)
        holder = self._holding_mismatch(tid)
        for uc in task["user_conditions"]:
            if uc not in self.index:
                continue
            if not self._completes(self._edges(task, uc), task, done):
                msg = "no path lets %s finish the task (start, via states, then a done state)" % uc
                if holder:
                    self.held.append({"code": "TASK_CANNOT_COMPLETE", "item": tid, "field": uc, "by": holder})
                else:
                    self.add("TASK_CANNOT_COMPLETE", tid, msg, uc)
        if not reachable & done:
            # Every state is a dead end when no done state is reachable at all;
            # DONE_STATE_UNREACHABLE already reports that, so skip the per-state report.
            return
        for sid in sorted(reachable - done):
            st = own.get(sid)
            if st is None or self._reach(adj, {sid}) & done:
                continue
            code = "FAILURE_WITHOUT_RECOVERY" if st["kind"] == "failure" else "DEAD_END_STATE"
            end = st.get("end")
            if end and "mismatch" in end:
                self.held.append({"code": code, "item": sid, "by": end["mismatch"]})
            elif end:
                continue
            elif code == "FAILURE_WITHOUT_RECOVERY":
                self.add(code, sid, "failure state has no way to a done state and no recorded end")
            else:
                self.add(code, sid, "state has no way to a done state and no recorded end")

    def _stuck(self, task, sid):
        """A state the task cannot finish from, without an accepted end."""
        own = {st["id"]: st for st in task["states"]}
        st = own.get(sid)
        if st is None or sid in task["done"]:
            return False
        if self._reach(self._edges(task), {sid}) & set(task["done"]):
            return False
        return not (st.get("end") and "reason" in st["end"])

    def check_walk_predictions(self, walk):
        tasks = {t["id"]: t for t in walk["tasks"]}
        for xp in walk["predictions"]:
            xid = xp["id"]
            self.refs(xid, "task", [xp["task"]], {"TASK"})
            self.refs(xid, "user_condition", [xp["user_condition"]], {"UC"})
            self.refs(xid, "evidence", xp.get("evidence", []))
            self.refs(xid, "hypotheses", xp.get("hypotheses", []), set(HYPOTHESIS_PREFIXES))
            self.refs(xid, "intent.refs", xp["intent"]["refs"], {"REQ", "EX"})
            task = tasks.get(xp["task"])
            if task is not None and xp["user_condition"] not in task["user_conditions"]:
                self.add("DANGLING_REF", xid, "%s is not a user condition of %s" % (xp["user_condition"], task["id"]),
                         "user_condition")
            missing = [k for k in PREDICTION_DETAIL if not xp["detail"].get(k, "").strip()]
            if not xp.get("evidence"):
                missing.append("evidence")
            if missing:
                self.add("EXPERIENCE_INCOMPLETE", xid, "prediction lacks %s" % ", ".join(missing), ",".join(missing))
            self._check_evidence_level(xp, task)
            if task is None:
                continue
            trs = {tr["id"]: tr for tr in task["transitions"]}
            path = xp["path"]
            if any(t not in trs for t in path) or any(trs[a]["to"] != trs[b]["from"] for a, b in zip(path, path[1:])):
                self.add("PATH_BROKEN", xid, "path is not a chain of transitions of %s" % task["id"])
                continue
            verdict = xp["intent"]["verdict"]
            last = trs[path[-1]]["to"]
            if verdict == "met" and self._stuck(task, last):
                self.add("INTENT_CONTRADICTED", xid,
                         "prediction ends in %s, from which the task cannot be finished, but is marked as meeting "
                         "the intent" % last)
            if verdict == "mismatch":
                if "mismatch" not in xp["intent"]:
                    self.add("MISMATCH_UNRECORDED", xid, "verdict is mismatch but no mismatch record is named")
                else:
                    self.refs(xid, "intent.mismatch", [xp["intent"]["mismatch"]], {"MIS"})

    def _check_evidence_level(self, xp, task):
        level = xp.get("evidence_level")
        xid = xp["id"]
        if level is None:
            self.add("EXPERIENCE_WITHOUT_EVIDENCE_LEVEL", xid,
                     "prediction has no evidence level (derived or hypothesis)")
            return
        hyps = xp.get("hypotheses", [])
        used = set(xp.get("evidence", []))
        if task is not None:
            trs = {tr["id"]: tr for tr in task["transitions"]}
            for t in xp["path"]:
                for part in TRANSITION_PARTS:
                    ref = trs.get(t, {}).get(part, {}).get("ref")
                    if ref:
                        used.add(ref)
        shaky = sorted(c for c in used if self._hypothesis_level(c))
        if level == "derived" and (hyps or shaky):
            self.add("EVIDENCE_LEVEL_MISMATCH", xid,
                     "prediction is marked derived but rests on %s" % ", ".join(sorted(hyps) + shaky))
        if level == "hypothesis" and not hyps and not xp.get("review_pending"):
            self.add("EVIDENCE_LEVEL_MISMATCH", xid, "prediction is marked hypothesis but names no hypothesis or open item")

    def check_walk_mismatches(self, walk):
        for m in walk["mismatches"]:
            mid = m["id"]
            self.refs(mid, "intent_refs", m["intent_refs"], {"REQ", "EX"})
            self.refs(mid, "predictions", m["predictions"], {"XP"})
            self.refs(mid, "scope", m["scope"], {"TASK"})
            handling = m.get("handling")
            if m["severity"] == "critical" and m["status"] == "open" and handling is None:
                self.add("CRITICAL_MISMATCH_UNHANDLED", mid,
                         "critical mismatch is open without a small test or planning; scope %s stays on hold"
                         % ", ".join(m["scope"]), ",".join(m["scope"]))
            if handling and "small_test" in handling:
                if m["kind"] == "blank":
                    self.add("MISMATCH_HANDLING_INVALID", mid,
                             "a blank mismatch has no options to test; it needs planning through a blank open item")
                elif len(handling["small_test"]["options"]) < 2:
                    self.add("MISMATCH_HANDLING_INVALID", mid, "a small test needs at least two options")
            if handling and "planning" in handling:
                oid = handling["planning"]["open_item"]
                ok = self.refs(mid, "handling.planning.open_item", [oid], {"OPEN"})
                if m["kind"] == "options":
                    self.add("MISMATCH_HANDLING_INVALID", mid, "an options mismatch is handled by a small test")
                elif ok and self.index[oid]["kind"] != "blank":
                    self.add("MISMATCH_HANDLING_INVALID", mid, "planning must point to a blank open item")
            if m["status"] in ("resolved", "accepted"):
                if "resolved_by" not in m:
                    self.add("MISMATCH_HANDLING_INVALID", mid, "a %s mismatch needs resolved_by" % m["status"],
                             "resolved_by")
                else:
                    self.refs(mid, "resolved_by", [m["resolved_by"]], {"DEC"})
        for obs in walk["observations"]:
            if "prediction" in obs:
                self.refs(obs["id"], "prediction", [obs["prediction"]], {"XP"})
            if "user_condition" in obs:
                self.refs(obs["id"], "user_condition", [obs["user_condition"]], {"UC"})
        for m in walk["mismatches"]:
            if m.get("observations"):
                self.refs(m["id"], "observations", m["observations"], {"OBS"})
        if walk["observations"] or walk.get("build"):
            import compare_build  # late import: compare_build reads start_scope, which imports this module
            self.violations.extend(compare_build.violations(self.c))

    # -- picture: what the Illustrate page draws --------------------------------

    def _proposal(self, rid):
        obj = self.index.get(rid)
        return bool(obj) and rid.startswith("DEC-") and obj.get("status") == "proposed"

    def _unsettled(self, rid):
        """An open question, an unchecked hypothesis or a proposal: something a person still has to settle."""
        obj = self.index.get(rid)
        if not obj:
            return False
        if rid.startswith("OPEN-"):
            return obj.get("status") == "open"
        if rid.startswith("HYP-"):
            return obj.get("status") == "unverified"
        return self._proposal(rid)

    def _waits_on_question(self, refs):
        return any(r.split("-", 1)[0] in ("OPEN", "HYP") and r in self.index for r in refs)

    def _unsourced(self, item, field, refs, message):
        if not refs:
            self.add("PICTURE_UNSOURCED", item, message, field)

    def check_picture(self):
        pic = self.c.get("picture")
        if not pic:
            return
        for i, fact in enumerate(pic["facts"]):
            item = "picture.facts[%d]" % i
            self.refs(item, "refs", fact["refs"], PICTURE_REFS["facts"])
            self._unsourced(item, "refs", fact["refs"], "service mark has no excerpt or decision")
            for r in fact["refs"]:
                if self._proposal(r):
                    self.add("PROPOSAL_SHOWN_AS_DECIDED", item,
                             "a service mark is shown as settled but rests on the proposal %s" % r, "refs")
        self._check_flow(pic["service_flow"])
        self._check_structure(pic["structure"])
        self._check_architecture(pic)
        for relation in pic.get("relations", []):
            rid = relation["id"]
            for field in ("from", "to"):
                self.refs(rid, field, [relation[field]], {"ENT"})
            pending = self._check_model_refs(rid, "refs", relation["refs"])
            if not pending and "cardinality" not in relation and not relation.get("review_pending"):
                self.add("RELATION_CARDINALITY_MISSING", rid, "a confirmed relation needs cardinality", "cardinality")
        for ch in pic.get("channels", []):
            self.refs(ch["id"], "refs", ch["refs"], PICTURE_REFS["channels"])
            self._unsourced(ch["id"], "refs", ch["refs"], "channel has no source")
        for mv in pic["data_flows"]:
            if "data" in mv:
                self.refs(mv["id"], "data", [mv["data"]], {"DATA"})
            self.refs(mv["id"], "from", [mv["from"]], {"LANE", "PART", "CH"})
            self.refs(mv["id"], "to", [mv["to"]], {"LANE", "PART", "CH"})
            self.refs(mv["id"], "refs", mv["refs"], PICTURE_REFS["data_flows"])
            self._unsourced(mv["id"], "refs", mv["refs"], "data movement has no source")
        for ln in pic["intent_links"]:
            for end in ("intent", "rule", "experience"):
                self.refs(ln["id"], end + ".refs", ln[end]["refs"], PICTURE_REFS[end])
            self.refs(ln["id"], "refs", ln["refs"], PICTURE_REFS["link"])
            if ln["alignment"] in ("conflict", "blank") \
                    and not any(r.split("-", 1)[0] in ("MIS", "OPEN") for r in ln["refs"]):
                self.add("INTENT_LINK_UNEXPLAINED", ln["id"],
                         "a %s line needs the mismatch or open question that records it" % ln["alignment"], "refs")
            if ln["alignment"] == "unverified" and not ln.get("review_pending") \
                    and not any(r.startswith("HYP-") or self._proposal(r) for r in self._line_refs(ln)):
                self.add("INTENT_LINK_UNEXPLAINED", ln["id"],
                         "an unverified line needs the hypothesis or proposal that is to be checked", "refs")
            if ln["alignment"] == "aligned":
                bad = sorted({r for r in self._line_refs(ln, True) if self._unsettled(r)})
                if bad:
                    self.add("ALIGNED_ON_UNSETTLED", ln["id"],
                             "a line marked as matching rests on %s, which is not settled; use conflict, blank or "
                             "unverified" % ", ".join(bad), "alignment")
        self._check_summaries(pic)
        self._check_questions()
        self._check_pictured()
        self._check_settling_pictured(pic)
        self._check_data_links(pic)

    def _check_architecture(self, pic):
        backend = {part["id"] for part in pic["structure"].get("backend") or []}
        seen = set()
        for i, entry in enumerate(pic.get("architecture") or []):
            item = "picture.architecture[%d]" % i
            oid = entry["id"]
            self.refs(item, "id", [oid], {"SCR", "PART", "CH", "STEP", "DATA"})
            if oid in seen or (oid.startswith("PART-") and oid in self.index and oid not in backend):
                self.add("ARCHITECTURE_TARGET", item, "use a distinct screen, backend part, channel, step or data item",
                         "id")
            seen.add(oid)
            for rid in self.refs(item, "refs", entry["refs"], {"EX", "DEC"}):
                if not self._verified_model_source(rid):
                    self.add("ARCHITECTURE_UNSOURCED", item, "the mode needs a verified excerpt or a decided "
                             "decision with verified evidence", "refs")

    def _verified_model_source(self, rid: str) -> bool:
        item = self.index[rid]
        return rid in self.verified_quotes or (
            item.get("status") == "decided"
            and any(ex in self.verified_quotes for ex in item.get("evidence", [])))

    def _check_model_refs(self, owner: str, field: str, refs: list[str]) -> bool:
        valid = self.refs(owner, field, refs, {"EX", "DEC", "OPEN"})
        pending = {rid for rid in valid if self._unsettled(rid)}
        unsupported = [rid for rid in valid if rid not in pending and not self._verified_model_source(rid)]
        if not refs or unsupported:
            self.add("MODEL_UNSOURCED", owner, "cite a verified excerpt, a decision with verified evidence, "
                     "a proposal or an open question", field)
        return bool(pending)

    def _check_summaries(self, pic):
        """Every picture has a summary of one or two short sentences that a person can read on its own."""
        summ = pic.get("summaries") or {}
        for key in SUMMARY_KEYS:
            item = "picture.summaries.%s" % key
            sents = summ.get(key) or []
            if not sents:
                self.add("SUMMARY_MISSING", item, "picture '%s' has no summary; write one or two sentences that "
                         "repeat what the picture shows" % key)
                continue
            if len(sents) > SUMMARY_MAX_SENTENCES:
                self.add("SUMMARY_TOO_LONG", item, "a summary has %d sentences; at most %d"
                         % (len(sents), SUMMARY_MAX_SENTENCES))
            for i, sent in enumerate(sents):
                sitem = "%s[%d]" % (item, i)
                text = sent.get("text", "")
                if len(text) > SUMMARY_MAX:
                    self.add("SUMMARY_TOO_LONG", sitem, "a summary sentence has %d characters; at most %d"
                             % (len(text), SUMMARY_MAX), "text")
                if len(SUMMARY_STOP.findall(text.strip())) > 1:
                    self.add("SUMMARY_TOO_LONG", sitem, "one entry holds more than one sentence", "text")
                if SUMMARY_ID.search(text):
                    self.add("SUMMARY_HAS_ID", sitem, "a summary is for people and names no internal id ('%s')"
                             % SUMMARY_ID.search(text).group(0), "text")
                self.refs(sitem, "refs", sent.get("refs", []), PICTURE_REFS["summary"])
                self._unsourced(sitem, "refs", sent.get("refs", []), "summary sentence has no source")
                props = [r for r in sent.get("refs", []) if self._proposal(r)]
                if props and not any(w in text.lower() for w in PROPOSAL_WORDS):
                    self.add("PROPOSAL_SHOWN_AS_DECIDED", sitem, "a summary sentence rests on the proposal %s but "
                             "does not say it is a proposal" % ", ".join(props), "text")

    def _line_refs(self, ln, with_paths=False):
        """Every id an intent line rests on. with_paths adds the open questions its predictions rest on."""
        ids = list(ln["refs"])
        for end in ("intent", "rule", "experience"):
            ids += ln[end]["refs"]
        if with_paths:
            for x in ln["experience"]["refs"]:
                for h in (self.index.get(x) or {}).get("hypotheses", []):
                    if h.startswith("OPEN-"):
                        ids.append(h)
        return ids

    def _picture_ids(self, pic):
        ids = []
        for st in pic["service_flow"]["steps"]:
            ids += st["refs"]
        for e in pic["service_flow"]["edges"]:
            ids += e.get("refs", [])
        for part in STRUCTURE_PARTS:
            for it in pic["structure"].get(part, []):
                ids += it["refs"] + (it.get("retention") or {}).get("refs", [])
        for rel in pic["structure"].get("relations", []):
            ids += rel["refs"]
        for mv in pic["data_flows"]:
            ids += mv["refs"]
        for relation in pic.get("relations", []):
            ids += relation["refs"]
        for ln in pic["intent_links"]:
            ids += self._line_refs(ln)
        comps = (self.c.get("walk") or {}).get("components", {})
        for frame in comps.get("frames", []):
            ids += frame["refs"]
        for scr in comps.get("screens", []):
            ids += scr.get("placement_refs", [])
            ids += [b["open"] for b in scr.get("blocks", []) if b.get("open")]
        return set(ids)

    def _check_settling_pictured(self, pic):
        """What the head of the page counts must be shown where it applies."""
        lines = set()
        for ln in pic["intent_links"]:
            lines.update(self._line_refs(ln))
        for h in self.c["hypotheses"]:
            if h["status"] == "unverified" and h["id"] not in lines:
                self.add("HYPOTHESIS_NOT_PICTURED", h["id"],
                         "an unchecked hypothesis needs an intent line (picture 4) that shows what rests on it")
        shown = self._picture_ids(pic)
        for d in self.c["decisions"]:
            if d["status"] == "proposed" and d["id"] not in shown:
                self.add("PROPOSAL_NOT_PICTURED", d["id"],
                         "a proposal is cited by no picture item, so the reader cannot see where it applies")

    def _check_data_links(self, pic):
        """Warnings: a decided store nothing is written to, a role or channel no information reaches."""
        ends = set()
        incoming = set()
        for mv in pic["data_flows"]:
            ends.update((mv["from"], mv["to"]))
            if mv.get("kind") != "delete":  # a deletion writes nothing into the store
                incoming.add(mv["to"])
        for part in STRUCTURE_PARTS:
            for it in pic["structure"].get(part, []):
                if it.get("kind") == "store" and it["status"] in ("decided", "proposed") and it["id"] not in incoming:
                    self.warnings.append({"code": "STORE_WITHOUT_INPUT", "item": it["id"],
                                          "message": "stored information with no line that writes to it"})
        for lane in pic["service_flow"]["lanes"]:
            if not lane.get("system") and lane["id"] not in ends:
                self.warnings.append({"code": "PARTICIPANT_UNCONNECTED", "item": lane["id"],
                                      "message": "a role that sends or receives no information in picture 3"})
        for ch in pic.get("channels", []):
            if ch["id"] not in ends:
                self.warnings.append({"code": "PARTICIPANT_UNCONNECTED", "item": ch["id"],
                                      "message": "a channel no information passes through"})

    def _check_flow(self, flow):
        for lane in flow["lanes"]:
            self.refs(lane["id"], "user_types", lane.get("user_types", []), {"UT"})
        steps = {}
        for st in flow["steps"]:
            sid = st["id"]
            steps[sid] = st
            self.refs(sid, "lane", [st["lane"]], {"LANE"})
            self.refs(sid, "refs", st["refs"], PICTURE_REFS["steps"])
            if "dialogue" in st:
                self.refs(sid, "dialogue", [st["dialogue"]], {"EX"})
            for field in ("criterion", "notify"):
                self.refs(sid, field, st.get(field, []), PICTURE_REFS["answers"])
            for field, ids in sorted((st.get("empty") or {}).items()):
                self.refs(sid, "empty." + field, ids, PICTURE_REFS["answers"])
            self._unsourced(sid, "refs", st["refs"], "flow step has no source")
            if st["kind"] == "outside" and not any(r.startswith("EX-") for r in st["refs"]):
                self.add("PICTURE_UNSOURCED", sid, "a step outside the service needs an excerpt that says it happens",
                         "outside")
            limit = STEP_LABEL_MAX["ko" if HANGUL.search(st["label"]) else "en"]
            if len(st["label"]) > limit:
                self.add("PICTURE_LABEL_TOO_LONG", sid,
                         "label has %d characters; at most %d fit a flow step" % (len(st["label"]), limit), "label")
        main_out, main_in = {}, {}
        for e in flow["edges"]:
            for field in ("from", "to"):
                self.refs(e["id"], field, [e[field]], {"STEP"})
            self.refs(e["id"], "refs", e.get("refs", []), PICTURE_REFS["edges"])
            src = steps.get(e["from"])
            if src is not None and src["kind"] == "decision" and not e.get("label"):
                self.add("FLOW_BRANCH_UNLABELED", e["id"], "a line that leaves a decision needs its condition", "label")
            if e["kind"] == "main":
                main_out.setdefault(e["from"], []).append(e)
                main_in.setdefault(e["to"], []).append(e)
        self._check_main(steps, flow["edges"], main_out, main_in)

    def _check_main(self, steps, edges, main_out, main_in):
        def broken(message):
            self.add("FLOW_MAIN_BROKEN", "picture.service_flow", message)
        for sid in sorted(main_out):
            if len(main_out[sid]) > 1:
                broken("more than one main line leaves %s; the normal path is one line" % sid)
                return
        for sid in sorted(main_in):
            if len(main_in[sid]) > 1:
                broken("more than one main line enters %s; normal paths of different roles do not join" % sid)
                return
        heads = [s["id"] for s in steps.values() if s["id"] in main_out and s["id"] not in main_in]
        if not heads:
            broken("the main lines do not form one path from a start step" if main_out else "there is no main line")
            return
        on_path, lanes = set(), {}
        for head in heads:
            if steps.get(head, {}).get("kind") != "start":
                broken("the main path begins at %s, which is not a start step" % head)
                return
            lane = steps[head].get("lane")
            if lane in lanes:
                broken("two normal paths (from %s and %s) start in the same lane %s; one role has one normal path"
                       % (lanes[lane], head, lane))
                return
            lanes[lane] = head
            seen, cur = [head], head
            while cur in main_out:
                cur = main_out[cur][0]["to"]
                if cur in seen:
                    broken("the main path runs in a circle at %s" % cur)
                    return
                seen.append(cur)
            if steps.get(cur, {}).get("kind") != "end":
                broken("the main path stops at %s, which is not an end step" % cur)
                return
            on_path |= {e["id"] for s in seen for e in main_out.get(s, [])}
        off = sorted(e["id"] for e in edges if e["kind"] == "main" and e["id"] not in on_path)
        if off:
            broken("main line(s) %s are not on the path from start to end" % ", ".join(off))

    def _check_structure(self, structure):
        for part in STRUCTURE_PARTS:
            items = structure.get(part)
            if not items:
                self.add("STRUCTURE_INCOMPLETE", "picture.structure", "component '%s' has no item; write one "
                         "not_specified item with the question that asks it when no source says anything about it" % part,
                         part)
                continue
            for it in items:
                self.refs(it["id"], "refs", it["refs"], PICTURE_REFS["structure"])
                proposals = [r for r in it["refs"] if self._proposal(r)]
                if it["status"] == "decided":
                    self._unsourced(it["id"], "refs", it["refs"], "a decided item needs its source")
                    if proposals:
                        self.add("PROPOSAL_SHOWN_AS_DECIDED", it["id"],
                                 "item is shown as decided but rests on the proposal %s" % ", ".join(proposals),
                                 "status")
                elif it["status"] == "proposed" and not proposals:
                    self.add("PICTURE_UNSOURCED", it["id"], "a proposed item needs the proposal (DEC) it shows",
                             "status")
                elif it["status"] == "open" and not any(r.split("-", 1)[0] in ("OPEN", "HYP") for r in it["refs"]):
                    self.add("PICTURE_UNSOURCED", it["id"], "an open item needs the question or hypothesis it waits on",
                             "status")
                elif it["status"] == "not_specified" and not self._waits_on_question(it["refs"]):
                    self.add("UNDECIDED_WITHOUT_QUESTION", it["id"],
                             "an item shown as not decided needs the question (OPEN) that asks it", "status")
                if it.get("kind") == "store":
                    ret = it.get("retention")
                    if ret is None:
                        self.add("RETENTION_UNSTATED", it["id"],
                                 "stored information needs retention: how long it is kept, or undecided with its "
                                 "question", "retention")
                        continue
                    self.refs(it["id"], "retention.refs", ret["refs"], PICTURE_REFS["structure"])
                    if ret["text"] == "undecided":
                        if not any(r.startswith("OPEN-") and r in self.index for r in ret["refs"]):
                            self.add("UNDECIDED_WITHOUT_QUESTION", it["id"],
                                     "an undecided retention needs the question (OPEN) that asks it", "retention")
                    else:
                        self._unsourced(it["id"], "retention", ret["refs"], "a stated retention needs its source")
        for i, rel in enumerate(structure.get("relations", [])):
            item = "picture.structure.relations[%d]" % i
            self.refs(item, "refs", rel["refs"], PICTURE_REFS["structure"])
            self._unsourced(item, "refs", rel["refs"], "relation has no source")

    def _check_questions(self):
        for u in question_units(self.c):
            p = u["primary"]
            if "anchor" not in p:
                self.add("QUESTION_UNPLACED", u["id"], "open question has no place (anchor) in the service flow",
                         "anchor")
            else:
                self.refs(u["id"], "anchor", [p["anchor"]], {"STEP", "FLOW"})
            if u["kind"] == "options" and len(p.get("option_effects", [])) != len(u["options"]):
                self.add("OPTION_EFFECTS_MISMATCH", u["id"],
                         "%d option(s) but %d sentence(s) on what the user goes through with each"
                         % (len(u["options"]), len(p.get("option_effects", []))), "option_effects")
        for o in self.c["open_items"]:
            if o["kind"] == "blank" and o.get("option_effects"):
                self.add("OPTION_EFFECTS_MISMATCH", o["id"], "a blank question has no options to compare",
                         "option_effects")

    def _requirements_reached(self, ids):
        out = set()
        cites = {}
        for r in self.c["requirements"]:
            for ex in r["excerpts"]:
                cites.setdefault(ex, set()).add(r["id"])
        for rid in ids:
            if rid.startswith("REQ-"):
                out.add(rid)
            elif rid.startswith("DEC-") and rid in self.index:
                out.update(self._requirements_of_decision(self.index[rid]))
            elif rid.startswith("CON-") and rid in self.index:
                out.update(self.index[rid]["derived_from"])
            elif rid.startswith("EX-"):
                out.update(cites.get(rid, ()))
        return out

    def _check_pictured(self):
        pic = self.c["picture"]
        ids = []
        for fact in pic["facts"]:
            ids += fact["refs"]
        for st in pic["service_flow"]["steps"]:
            ids += st["refs"]
        for part in STRUCTURE_PARTS:
            for it in pic["structure"].get(part, []):
                ids += it["refs"]
        for rel in pic["structure"].get("relations", []):
            ids += rel["refs"]
        for mv in pic["data_flows"]:
            ids += mv["refs"]
        for ln in pic["intent_links"]:
            for end in ("intent", "rule", "experience"):
                ids += ln[end]["refs"]
        reached = self._requirements_reached(ids)
        for r in self.active_requirements():
            if r["priority"] == "must" and r["id"] not in reached:
                self.warnings.append({"code": "REQ_NOT_PICTURED", "item": r["id"],
                                      "message": "must requirement appears in no picture (facts, service flow, "
                                                 "structure, data movement, intent lines)"})

    # -- question rounds: order, answers and what they changed -------------------

    def warn(self, code, item, message, field=None):
        w = {"code": code, "item": item, "message": message}
        if field is not None:
            w["field"] = field
        self.warnings.append(w)

    def check_display_numbers(self):
        """Two questions (or proposals, or hypotheses) do not show the same number. A closed item keeps its number,
        so a number the ledger already gave cannot be given again."""
        for space, n, ids in Q.numbering_duplicates(self.c):
            self.add("DISPLAY_NUMBER_DUPLICATE", ids[1], "shows %s number %d, as %s does; numbers stay with their "
                     "item from round to round and are never used twice" % (space, n, ids[0]), "display_number")

    def check_dependencies(self):
        """depends_on points at questions, proposals or hypotheses; no circle; a lower question is not settled
        while an upper one is open (warning)."""
        idx = Q.index(self.c)
        graph = {}
        for oid, obj in sorted(idx.items(), key=lambda kv: _id_key(kv[0])):
            deps = obj.get("depends_on") or []
            if not deps:
                continue
            graph[oid] = self.refs(oid, "depends_on", deps, {"OPEN", "DEC", "HYP", "MIS"})
            if Q.is_settled(idx, oid):
                for d in graph[oid]:
                    if not Q.is_settled(idx, d):
                        self.warn("CHILD_BEFORE_PARENT", oid, "settled while %s, which it waits on, is still open; "
                                  "settle the upper question first or remove the dependency" % d, d)
        state = {}

        def visit(n, path):
            if state.get(n) == 1:
                cyc = path[path.index(n):]
                self.add("DEPENDENCY_CYCLE", min(cyc, key=_id_key), "questions wait on each other in a circle: %s"
                         % " -> ".join(cyc + [n]))
                return True
            if state.get(n) == 2:
                return False
            state[n] = 1
            for d in graph.get(n, []):
                if visit(d, path + [n]):
                    state[n] = 2
                    return True
            state[n] = 2
            return False
        for n in sorted(graph, key=_id_key):
            visit(n, [])

    def _closed(self, rid):
        obj = self.index.get(rid)
        if not obj:
            return False
        if rid.startswith("OPEN-"):
            return obj.get("status") == "resolved"
        if rid.startswith("MIS-"):
            return obj.get("status") in ("resolved", "accepted")
        return False

    def check_closed_pictured(self):
        """A question that is closed is no longer drawn as open: no picture item, screen or summary names it."""
        for oid, obj in Q.picture_items(self.c):
            for r in sorted(set(Q.item_refs(obj)), key=_id_key):
                if self._closed(r):
                    self.add("CLOSED_QUESTION_PICTURED", oid, "still points at %s, which is closed by %s; cite the "
                             "decision instead" % (r, self.index[r].get("resolved_by", "a decision")), r)
        for key in SUMMARY_KEYS:
            for i, sent in enumerate(((self.c.get("picture") or {}).get("summaries") or {}).get(key) or []):
                for r in sent.get("refs", []):
                    if self._closed(r):
                        self.add("CLOSED_QUESTION_PICTURED", "picture.summaries.%s[%d]" % (key, i),
                                 "the summary still rests on %s, which is closed; write it again from the contract "
                                 "after the answer" % r, r)

    def _closing_decision(self, qid):
        obj = self.index.get(qid) or {}
        if qid.startswith("DEC-"):
            return qid if obj.get("status") != "proposed" else None
        return obj.get("resolved_by")

    def check_rounds(self):
        rounds = self.c.get("rounds")
        interview_replies = {a["question"] for r in rounds or [] if r.get("mode") == "interview"
                             for a in r.get("answers", [])}
        for q in self.c["open_items"]:
            if "interview_batch" not in q or q["status"] != "resolved" or q["id"] in interview_replies:
                continue
            dec = self.index.get(q.get("resolved_by"), {})
            if not q.get("closure_reason") or dec.get("status") != "decided" or not dec.get("evidence"):
                self.add("UNANSWERED_DECIDED", q["id"], "a resolved interview question needs a saved reply "
                         "or a reason tied to the decision that made the question irrelevant", "resolved_by")
        if rounds is None:
            return
        idx = Q.index(self.c)
        for cand in Q.candidates(self.c):
            if not cand["importance_recorded"]:
                self.add("IMPORTANCE_MISSING", cand["id"], "question rounds are in use; record importance "
                         "(failure_impact, reach, change_cost) so the order of the questions is known", "importance")
        for h in self.c["hypotheses"]:
            if h["status"] == "unverified" and "importance" not in h:
                self.add("IMPORTANCE_MISSING", h["id"], "question rounds are in use; record the importance of every "
                         "unchecked hypothesis", "importance")
        last = {}
        for rnd in sorted(rounds, key=lambda r: r["number"]):
            for a in rnd["asked"]:
                last[a["question"]] = rnd["number"]
        version = self.c["version"]["number"]
        numbers = [rnd["number"] for rnd in rounds]
        for rnd in sorted(rounds, key=lambda r: r["number"]):
            number = rnd["number"]
            if rnd.get("mode") == "interview":
                if numbers.count(number) > 1:
                    self.add("INTERVIEW_ROUND_INVALID", f"rounds[{number}]", "an interview round number must be unique")
                if "version" not in rnd and (number != max(numbers) or rnd["asked_version"] != version):
                    self.add("INTERVIEW_ROUND_INVALID", f"rounds[{number}]", "an active interview must be the "
                             "latest round and use the current contract version")
                if "version" in rnd and not rnd.get("answers") and not rnd["asked_version"] < rnd["version"] <= version:
                    self.add("INTERVIEW_ROUND_INVALID", f"rounds[{number}]", "the applied interview version must "
                             "follow the asked version and exist in the contract")
            self._check_round(rnd, idx, last, version)

    def _check_round(self, rnd, idx, last, version):
        item = "rounds[%d]" % rnd["number"]
        answers = rnd.get("answers") or []
        asked_ids = [a["question"] for a in rnd["asked"]]
        for a in rnd["asked"]:
            self.refs(item, "asked", [a["question"]], {"OPEN", "DEC", "MIS"})
            self.refs(item, "asked.pictured", a["pictured"])
        if "source" in rnd:
            self.refs(item, "source", [rnd["source"]], {"SRC"})
        by_q = {}
        for ans in answers:
            self.refs(ans["id"], "excerpts", ans["excerpts"], {"EX"})
            if ans["question"] not in asked_ids:
                self.add("DANGLING_REF", ans["id"], "answers %s, which this round did not ask" % ans["question"],
                         "question")
            by_q.setdefault(ans["question"], ans)
        interview = rnd.get("mode") == "interview"
        for ans in answers:
            if ans["kind"] == "bulk_accept" and not interview:
                self.add("INTERVIEW_ROUND_INVALID", ans["id"], "bulk acceptance requires an interview", "kind")
        if answers:
            if "source" not in rnd or ("version" not in rnd and not interview):
                self.add("ROUND_CHANGE_UNRECORDED", item, "a round with answers needs the saved answer file (source) "
                         "and the contract version that applies them (version)", "version")
            elif "version" in rnd and not rnd["asked_version"] < rnd["version"] <= version:
                self.add("ROUND_CHANGE_UNRECORDED", item, "answers asked from version %d are applied in version %d "
                         "and the contract is version %d; the version goes up with every round"
                         % (rnd["asked_version"], rnd["version"], version), "version")
        for aid in rnd.get('pending_agent', []):
            pending = next((a for a in answers if a['id'] == aid), None)
            if pending is None or (last.get(pending['question']) == rnd['number'] and Q.is_settled(idx, pending['question'])):
                self.add('PENDING_ANSWER_INVALID', item, 'Pending answers must exist and remain unsettled.', aid)
        changes = {}
        for ch in rnd.get("changes") or []:
            if ch["answer"] not in [a["id"] for a in answers]:
                self.add("DANGLING_REF", item, "a change names %s, which is not an answer of this round" % ch["answer"],
                         "changes")
            self.refs(item, "changes.decisions", ch["decisions"], {"DEC"})
            self.refs(item, "changes.items", ch["items"])
            changes.setdefault(ch["answer"], set()).update(ch["decisions"])
        # decisions that cite an answer are recorded under that answer
        for ans in answers:
            exs = set(ans["excerpts"])
            for d in self.c["decisions"]:
                if exs & set(d["evidence"]) and d["id"] not in changes.get(ans["id"], set()):
                    self.add("ROUND_CHANGE_UNRECORDED", d["id"], "rests on answer %s but the round does not record "
                             "that the answer made it" % ans["id"], ans["id"])
        if interview:
            self.bulk_decisions.update(I.check_round(self, rnd))
            return
        text = self.texts.get(rnd.get("source"))
        form = Q.parse_form(text) if text is not None else {"items": {}}
        for n, a in enumerate(rnd["asked"], 1):
            qid = a["question"]
            if qid not in self.index:
                continue
            ans = by_q.get(qid)
            fields = (form["items"].get(n) or {}).get("fields") or {}
            values = {k: f["value"] for k, f in fields.items()}
            answered = text is not None and any(values.values())
            choice = Q.choice_value(values.get("choice")) if "choice" in values else None
            options = self._options_of(qid)
            if ans and ans["kind"] == "option" and (text is None or choice != ans.get("option")):
                self.add("OPTION_NOT_CHOSEN", qid, "the answer record says option %s, but the answer file says %r; "
                         "'none fit' and comments are not options" % (ans.get("option"), values.get("choice", "")),
                         ans["id"])
                continue
            if last.get(qid) != rnd["number"] or text is None:
                continue
            dec = self._closing_decision(qid)
            if Q.is_settled(idx, qid):
                if not answered:
                    self.add("UNANSWERED_DECIDED", qid, "is settled, but its answer in round %d is empty; no answer "
                             "is not approval, so the question stays open" % rnd["number"])
                    continue
                if choice == "none_fit" and not values.get("comment"):
                    self.add("UNANSWERED_DECIDED", qid, "is settled on a 'none fit' answer; that answer is not a "
                             "decision, it makes the question one that needs planning")
                    continue
                dobj = self.index.get(dec) if dec else None
                if dobj is not None and not (set(dobj["evidence"]) & set((ans or {}).get("excerpts") or [])):
                    self.add("UNANSWERED_DECIDED", qid, "is settled by %s, which does not cite the answer of round %d "
                             "as its evidence" % (dec, rnd["number"]), "evidence")
                    continue
                if dobj is not None and not isinstance(choice, int) and options \
                        and _norm(dobj.get("choice")) in {_norm(o) for o in options}:
                    self.add("OPTION_NOT_CHOSEN", qid, "the answer names no option, but %s records option text as the "
                             "choice" % dec, dec)
                    continue
                if dobj is not None:
                    for pid in a["pictured"]:
                        obj = self._picture_obj(pid)
                        if obj is None:
                            self.add("ANSWER_NOT_PICTURED", pid, "pointed at %s when it was asked and is gone; keep "
                                     "the item and cite %s" % (qid, dec), dec)
                        elif dec not in Q.item_refs(obj):
                            self.add("ANSWER_NOT_PICTURED", pid, "pointed at %s when it was asked; after the answer it "
                                     "must cite %s" % (qid, dec), dec)
            elif choice == "none_fit" and self.index[qid].get("kind") == "options" and (
                    not ans or ans["id"] not in rnd.get("pending_agent", [])):
                self.add("NONE_FIT_NOT_PLANNING", qid, "the answer says no option fits; the question becomes one that "
                         "needs planning (kind blank with a situation report), not a choice again", "kind")

    def _options_of(self, qid):
        obj = self.index.get(qid) or {}
        if qid.startswith("MIS-"):
            return ((obj.get("handling") or {}).get("small_test") or {}).get("options") or []
        return obj.get("options") or []

    def _picture_obj(self, pid):
        for oid, obj in Q.picture_items(self.c):
            if oid == pid:
                return obj
        return None

    def check_walk(self):
        walk = self.c.get("walk")
        if not walk:
            return
        self.check_walk_components(walk)
        self.check_walk_tasks(walk)
        self.check_walk_predictions(walk)
        self.check_walk_mismatches(walk)

    def walk_summary(self):
        walk = self.c.get("walk")
        if not walk:
            return None
        preds = walk["predictions"]
        opens = [m for m in walk["mismatches"] if m["status"] == "open"]
        import start_scope  # late import: start_scope imports this module; the held tasks are computed there only
        held = start_scope.held_tasks(self.c)
        return {
            "tasks": len(walk["tasks"]),
            "predictions_derived": sum(1 for x in preds if x.get("evidence_level") == "derived"),
            "predictions_hypothesis": sum(1 for x in preds if x.get("evidence_level") == "hypothesis"),
            "mismatches_open": len(opens),
            "mismatches_open_critical": sum(1 for m in opens if m["severity"] == "critical"),
            "held_tasks": held,
            "observations": len(walk["observations"]),
        }

    def summary(self):
        active = self.active_requirements()
        opens = [o for o in self.c["open_items"] if o["status"] == "open"]
        return {
            "requirements_must": sum(1 for r in active if r["priority"] == "must"),
            "requirements_total": len(active),
            "decisions": len(self.c["decisions"]),
            "open_items": len(opens),
            "open_critical": sum(1 for o in opens if o["severity"] == "critical"),
            "open_blank": sum(1 for o in opens if o["kind"] == "blank"),
            "open_options": sum(1 for o in opens if o["kind"] == "options"),
            "hypotheses_unverified": sum(1 for h in self.c["hypotheses"] if h["status"] == "unverified"),
            "hash": canonicalize.contract_hash(self.c),
            "walk": self.walk_summary(),
        }

    def run(self):
        self.build_index()
        self.check_excerpts()
        self.check_user_types()
        self.check_requirements()
        self.check_constraints()
        self.check_decisions()
        self.check_proposal_cap()
        self.check_links()
        self.check_conflicts()
        self.check_operations()
        self.check_user_type_scope()
        self.check_hypotheses()
        self.check_open_items()
        self.check_design()
        self.check_walk()
        self.check_picture()
        self.check_dependencies()
        self.check_display_numbers()
        self.check_closed_pictured()
        self.check_rounds()
        self.check_numbers()
        if self.c.get("start_policy") == "core_questions":
            for u in question_units(self.c):
                primary = u["primary"]
                impact = primary.get("start_impact") or {}
                if not impact.get("reason", "").strip():
                    self.add("QUESTION_START_IMPACT_MISSING", u["id"], "classify this question and explain its impact",
                             "start_impact")
                if primary.get("default_proposal"):
                    proposal = self.index.get(primary["default_proposal"], {})
                    if u["core"] or proposal.get("status") != "proposed":
                        self.add("QUESTION_DEFAULT_INVALID", u["id"], "a default must be an open proposal for a non-core question",
                                 "default_proposal")
        probe = self.c.get("implementer_probe")
        if probe:
            runs = probe_record.runs(probe)
            if len({run["run"] for run in runs}) != len(runs):
                self.add("PROBE_RUN_DUPLICATE", "implementer_probe", "probe run references must be unique", "run")
            for run in runs:
                self.refs("implementer_probe", "ready_steps", run.get("ready_steps", []), {"STEP"})
                for entry in run.get("set_aside", []):
                    self.refs("implementer_probe", "set_aside.steps", entry.get("steps", []), {"STEP"})
            for run_ref, message in probe_record.set_aside_issues(self.c):
                self.add("PROBE_SET_ASIDE_INVALID", "implementer_probe", "%s: %s" % (run_ref, message), "set_aside")
            for oid, step in probe_record.off_scope_questions(self.c):
                self.warn("PROBE_QUESTION_OFF_SCOPE", oid, "a detail question from the probe is placed on %s, which "
                          "the probe did not test; set the finding aside (kind held_step) until a probe tests that "
                          "step, unless the answer changes a screen or stored data (then it is a core question)"
                          % step, "interview_batch")
        for number in probe_record.registration_issues(self.c):
            self.add("PROBE_FINDING_UNREGISTERED", "implementer_probe",
                     "finding %d must be registered once as a decision, core question, detail interview question "
                     "or set-aside entry" % number, "findings")


def check(contract, base_dir, schema=None):
    """Check a parsed contract. Returns a dict with status, exit_code, violations, summary."""
    schema = load_schema() if schema is None else schema
    errors = validate_schema(contract, schema)
    if errors:
        violations = [{"code": "SCHEMA_ERROR", "item": p, "message": m} for p, m in errors]
        return {"status": "fail", "exit_code": EXIT_VIOLATION, "violations": violations, "held": [], "warnings": [],
                "summary": {}}
    ck = _Checker(contract, base_dir)
    ck.run()
    ck.violations.extend(option_outcomes.errors(contract))
    review_ids = {text.split(':', 1)[0] for r in contract.get('rounds', []) for text in r.get('agent_review', [])}
    for oid, obj in ck.index.items():
        if obj.get('review_pending') and oid not in review_ids:
            ck.add('PENDING_REVIEW_UNRECORDED', oid, 'Pending review must be listed in a question round.')
    violations = sorted(ck.violations, key=lambda v: (v["code"], v["item"], v.get("field", ""), v["message"]))
    summary = ck.summary()
    if summary["requirements_must"] == 0:
        status, code = "insufficient_input", EXIT_INSUFFICIENT
    elif violations:
        status, code = "fail", EXIT_VIOLATION
    else:
        status, code = "pass", EXIT_PASS
    held = sorted(ck.held, key=lambda h: (h["code"], h["item"], h.get("field", ""), h["by"]))
    warnings = sorted(ck.warnings, key=lambda w: (w["code"], w["item"], w.get("field", "")))
    return {"status": status, "exit_code": code, "violations": violations, "held": held, "warnings": warnings,
            "summary": summary}


def check_file(path, base_dir=None):
    with open(path, encoding="utf-8") as f:
        contract = json.load(f)
    return check(contract, base_dir or os.path.dirname(os.path.abspath(path)))


def format_text(result, path):
    lines = []
    s = result["summary"]
    if result["status"] == "insufficient_input":
        lines.append("uigwe check: INSUFFICIENT INPUT (no active must requirement) %s" % path)
    elif result["status"] == "fail":
        lines.append("uigwe check: FAIL (%d violation(s)) %s" % (len(result["violations"]), path))
    else:
        lines.append("uigwe check: PASS %s" % path)
    for v in result["violations"]:
        field = " [%s]" % v["field"] if "field" in v else ""
        lines.append("  %s %s%s: %s" % (v["code"], v["item"], field, v["message"]))
    if s:
        lines.append("  summary: must=%d requirements=%d decisions=%d open=%d (critical %d, blank %d, options %d) "
                     "unverified_hypotheses=%d" % (s["requirements_must"], s["requirements_total"], s["decisions"],
                                                   s["open_items"], s["open_critical"], s["open_blank"],
                                                   s["open_options"], s["hypotheses_unverified"]))
        w = s.get("walk")
        if w:
            lines.append("  walk: tasks=%d predictions=%d (derived %d, hypothesis %d) open_mismatches=%d (critical %d) "
                         "held_tasks=%s observations=%d" % (
                             w["tasks"], w["predictions_derived"] + w["predictions_hypothesis"],
                             w["predictions_derived"], w["predictions_hypothesis"], w["mismatches_open"],
                             w["mismatches_open_critical"], ",".join(w["held_tasks"]) or "-", w["observations"]))
        for w in result.get("warnings", []):
            field = " [%s]" % w["field"] if "field" in w else ""
            lines.append("  warning %s %s%s: %s" % (w["code"], w["item"], field, w["message"]))
        for h in result.get("held", []):
            field = " [%s]" % h["field"] if "field" in h else ""
            lines.append("  held %s %s%s: recorded by %s" % (h["code"], h["item"], field, h["by"]))
        lines.append("  hash: %s" % s["hash"])
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Check a Uigwe contract.")
    ap.add_argument("contract")
    ap.add_argument("--base-dir", help="directory that source paths are relative to (default: contract directory)")
    ap.add_argument("--json", action="store_true", help="print the result as JSON")
    args = ap.parse_args(argv)
    try:
        result = check_file(args.contract, args.base_dir)
    except (IOError, OSError, ValueError) as exc:
        print("uigwe check: cannot read contract: %s" % exc, file=sys.stderr)
        return EXIT_VIOLATION
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        print(format_text(result, args.contract))
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
