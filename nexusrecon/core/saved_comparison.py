"""Compare saved hostname observations using recorded producer outcomes."""
from __future__ import annotations

from typing import Any


def producer_outcomes(entries: list[dict]) -> dict[str, str]:
    outcomes: dict[str, str] = {}
    for entry in entries:
        kind = entry.get("event_type")
        name = entry.get("tool_name")
        if not name or kind not in {"tool_result", "tool_error", "policy_skipped"}:
            continue
        complete = kind == "tool_result" and not entry.get("degraded") and not entry.get("cached")
        outcome = "complete" if complete else "incomplete"
        if outcomes.get(name) != "incomplete":
            outcomes[name] = outcome
    return outcomes


def hostname_sources(state: dict) -> dict[str, set[str]]:
    """Collect producer labels by canonical hostname from saved state."""
    hosts: dict[str, set[str]] = {}
    graph = state.get("entity_graph") or state.get("entity_graph_snapshot") or {}
    for node in graph.get("nodes", []):
        if node.get("entity_type") in {"domain", "subdomain"} and node.get("value"):
            host = node["value"].lower().rstrip(".")
            hosts.setdefault(host, set()).update(node.get("sources") or [])
    for name, data in (state.get("subdomain_intel") or {}).items():
        if isinstance(data, dict):
            hosts.setdefault(name.lower().rstrip("."), set()).update(data.get("sources") or [])
    return hosts


def compare_hostnames(old: dict, new: dict, before: dict, after: dict) -> dict[str, Any]:
    context = ("engagement_id", "scope_hash")
    if any(not old.get(key) or old[key] != new.get(key) for key in context):
        return {"status": "incomparable", "reason": "matching saved engagement and scope required"}
    def seeds(state: dict) -> set[str]:
        return {seed.strip().lower().rstrip(".") for seed in state.get("seeds") or []}

    if seeds(old) != seeds(new):
        return {"status": "incomparable", "reason": "saved seed sets differ"}
    old_cohort = set(old.get("source_cohort") or before)
    new_cohort = set(new.get("source_cohort") or after)
    if old_cohort and new_cohort and old_cohort != new_cohort:
        return {"status": "incomparable", "reason": "saved source cohorts differ"}

    a, b = hostname_sources(old), hostname_sources(new)
    rows = []
    for host in sorted(a.keys() | b.keys()):
        reason = {}
        if host in a and host in b:
            status = "still_reported"
        else:
            sources, outcomes = (a[host], after) if host in a else (b[host], before)
            reason = {source: outcomes.get(source, "unknown") for source in sorted(sources)
                      if outcomes.get(source) != "complete"}
            if not sources:
                reason["(unattributed)"] = "unknown"
            if not old_cohort or not new_cohort:
                reason["(source cohort)"] = "unknown"
            status = "uncertain" if reason else (
                "no_longer_reported" if host in a else "newly_reported"
            )
        rows.append({"hostname": host, "status": status, "old_sources": sorted(a.get(host, ())),
                     "new_sources": sorted(b.get(host, ())), "incomplete_producers": reason})
    return {"status": "compared", "hostnames": rows}
