import canonicalize


def runs(record: dict) -> list[dict]:
    """The current probe and the earlier probes it preserves."""
    return [record] + [run for previous in record.get("previous_runs", []) for run in runs(previous)]


def registration_issues(contract: dict) -> list[int]:
    record = contract.get("implementer_probe")
    if record is None:
        return []
    issues = set()
    for run in runs(record):
        registered = {}
        for collection in ("decisions", "open_items"):
            for item in contract[collection]:
                eligible = (collection == "decisions" or "interview_batch" in item or
                            (item.get("start_impact") or {}).get("level") == "core")
                if eligible:
                    for origin in item.get("probe_sources", []):
                        if origin["run"] == run["run"]:
                            registered.setdefault(origin["finding"], []).append(item["id"])
        for entry in run.get("set_aside", []):
            registered.setdefault(entry["finding"], []).append("set_aside")
        expected = set(range(1, len(run["findings"]) + 1))
        issues.update(number for number in expected | registered.keys()
                      if number not in expected or len(registered.get(number, [])) != 1)
    return sorted(issues)


def gate(contract):
    record = contract.get("implementer_probe")
    if not record:
        return 2, "PROBE_MISSING: run the implementer probe in a fresh session"
    if record.get("contract_hash") != canonicalize.contract_hash(contract):
        return 3, "PROBE_STALE: the planning contract changed after probe registration"
    if registration_issues(contract):
        return 1, "PROBE_FINDING_UNREGISTERED: register each probe finding once"
    return 0, ""


def set_aside_issues(contract: dict) -> list[tuple[str, str]]:
    """(run, message) for set-aside findings that do not hold: a held step finding needs the steps it is about, and
    none of them may be in the scope the probe tested (a finding on a tested step is asked or proposed)."""
    record = contract.get("implementer_probe")
    if record is None:
        return []
    out = []
    for run in runs(record):
        ready = set(run.get("ready_steps", []))
        for entry in run.get("set_aside", []):
            steps = entry.get("steps", [])
            if entry["kind"] == "held_step" and not steps:
                out.append((run["run"], "finding %d is set aside for held steps but names none" % entry["finding"]))
            elif entry["kind"] == "held_step" and ready & set(steps):
                out.append((run["run"], "finding %d is about %s, which the probe tested; register it as a question "
                            "or a proposal" % (entry["finding"], ", ".join(sorted(ready & set(steps))))))
    return out


def off_scope_questions(contract: dict) -> list[tuple[str, str]]:
    """(open item, step) for an open detail interview question taken from a probe whose tested scope does not hold
    the step it is placed on. Such a finding is set aside (held_step) until a probe tests that step."""
    record = contract.get("implementer_probe")
    if record is None:
        return []
    scopes = {run["run"]: set(run["ready_steps"]) for run in runs(record) if "ready_steps" in run}
    edges = {e["id"]: e.get("from") for e in
             ((contract.get("picture") or {}).get("service_flow") or {}).get("edges", [])}
    out = []
    for item in contract["open_items"]:
        if "interview_batch" not in item or item.get("status") != "open":
            continue
        step = edges.get(item.get("anchor"), item.get("anchor"))
        for origin in item.get("probe_sources", []):
            scope = scopes.get(origin["run"])
            if scope is not None and step not in scope:
                out.append((item["id"], step))
                break
    return out
