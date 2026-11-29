"""Summarize hostname attribution for a completed campaign."""
from __future__ import annotations

from collections import Counter

from nexusrecon.core.saved_comparison import hostname_sources


def _producer_labels(labels: set[str]) -> set[str]:
    # Imported evidence carries both the transport and, when known, the
    # actual producer. Suppress the transport label only for that same family.
    producers = {label for label in labels if label and label != "scope"}
    transports = {f"imported_from:{label.split(':', 1)[0]}" for label in producers if ":" in label}
    return producers - transports


def source_contributions(state: dict, outcomes: dict[str, str]) -> dict:
    exclusive: Counter[str] = Counter()
    shared: Counter[str] = Counter()
    attributed = unattributed = 0
    for labels in hostname_sources(state).values():
        producers = _producer_labels(labels)
        if not producers:
            unattributed += 1
            continue
        attributed += 1
        counts = exclusive if len(producers) == 1 else shared
        counts.update(producers)

    return {
        "campaign_id": state.get("campaign_id"),
        "attributed_hostname_count": attributed,
        "unattributed_hostname_count": unattributed,
        "sources": [
            {
                "source": source,
                "hostname_count": exclusive[source] + shared[source],
                "exclusive_hostname_count": exclusive[source],
                "shared_hostname_count": shared[source],
                "outcome": outcomes.get(source, "unknown"),
            }
            for source in sorted(exclusive.keys() | shared.keys() | outcomes.keys())
        ],
    }
