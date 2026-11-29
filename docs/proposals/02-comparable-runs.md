# Explain uncertain differences between saved runs

## Problem

`CampaignManager.diff_campaigns` compares finding IDs. When a source failed in the later run, the offline fixture produced zero new findings and gave no explanation for the missing hostname.

## Proposed implementation

Extend the existing offline `diff` command and `nexusrecon/core/campaign.py`. Preserve existing finding-summary fields. Compare normalized host observations within the same engagement, canonical scope and configured source cohort. Read source completion evidence; retain an explicit unknown state for older records. Distinguish newly reported, still reported, no longer reported, and uncertain. Include both run IDs, relevant producers and a reason for each one-sided result.

## Acceptance criteria

- [ ] A successful empty response and a failure produce different classifications. An unrelated producer failure does not invalidate independent evidence.
- [ ] A source that only partially completed makes its one-sided observations uncertain. Different scopes or cohorts produce an explicit incomparable result. Missing producer history cannot yield a confident disappearance.
- [ ] Replay both fixture orders and legacy findings-only states. Confirm deterministic output, existing caller compatibility and zero collection/provider requests. Document that absence from saved evidence does not establish real-world removal.

## Sequencing

Align with G01 observation identity. Record producer completion separately wherever existing saved state lacks it.
