# Persist analyst false-positive decisions across review and export

## Problem

The TUI can mark a report file reviewed. A reviewer also needs to reject or reinstate an individual finding and carry that decision into the next deliverable.

## Proposed implementation

Add an engagement-scoped review record keyed by stable finding identity in the saved campaign. Include disposition, reviewer attribution, reason and UTC decision time. Expose set, clear and inspect operations through the results screen or CLI. Make the review history auditable; preserve original evidence. Integrate with `nexusrecon/models/findings.py`, `nexusrecon/tui/screens/results.py` and the client report/export paths. Treat a changed or ambiguously matched finding as needing fresh review.

## Acceptance criteria

- [ ] Reject one of two similar findings, reload the campaign, regenerate a client report and verify only the intended finding is suppressed. Provide an explicit internal view that includes rejected findings and explains why.
- [ ] Reinstate the finding and retain both decisions. Retry the same operation, simulate competing updates and interrupt a save; ensure history and current state agree.
- [ ] Test duplicate imports, identical display titles, legacy findings and two engagements with overlapping source IDs. Keep reviewer identity and private notes out of client exports by default. Document the review workflow.

## Sequencing

Can start independently. G04 and G05 consume the review disposition.

## Commands

Use `nexusrecon review set CAMPAIGN FINDING reject --reviewer NAME --reason REASON`
and `nexusrecon review history CAMPAIGN` for local review. Use `nexusrecon review
report CAMPAIGN OUTPUT_DIR` to render a new executive summary from the accepted
finding set. Earlier campaign artifacts and the original evidence remain available.
