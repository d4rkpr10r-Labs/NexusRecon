# Export precisely the selected findings and fields

## Problem

The CSV exporter has fixed columns, and the JSON exporter writes a findings list. Analysts need a reproducible way to deliver only approved rows and fields.

## Proposed implementation

Add optional selection to the CSV and JSON paths of `nexusrecon/cli/main.py`. Accept stable finding IDs, supported filters and an ordered list of explicitly supported client fields. Filter before projecting, and construct nested output from the field allowlist. Keep prior unfiltered command behavior compatible. Honor review disposition from G03 for the client view. Surface row counts and define how an empty result is represented.

## Acceptance criteria

- [ ] With three synthetic findings and two selected columns, independently parse both outputs and assert the exact records, fields and column order. Include a field containing quotes, delimiters and newlines.
- [ ] Unknown IDs or fields produce a useful error without writing a misleading file. Zero matching records cannot fall back to exporting everything.
- [ ] Test hidden nested fields, private review notes, raw-evidence canaries and spreadsheet formula-like values. Confirm existing unfiltered export tests still pass. Document examples using synthetic IDs.

## Sequencing

Core selection can proceed independently; integrate G03 before claiming disposition-aware export.

## Command

Use `nexusrecon export CAMPAIGN --format json --finding-id ID --field title
--field source`. Repeat IDs or fields as needed. CSV writes the selected
header even for zero matches. JSON writes an empty array.
