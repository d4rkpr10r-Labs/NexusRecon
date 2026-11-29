# Preserve imported observation provenance through client export

## Problem

An offline BBOT DNS fixture retained its hostname and producer through graph serialization and STIX export. Its event ID, upstream run ID, timestamp and tag disappeared. A recipient needs enough information to locate the original observation.

## Proposed implementation

Extend `ProvenanceRecord` in `nexusrecon/models/entities.py`. Distinguish upstream observation time from local ingestion time. Preserve a namespaced source record ID, source run ID, producer and export-safe tags when supplied. Review identity and merging in `nexusrecon/core/entity_graph.py`. Carry allowed fields through saved state and the client projection in `nexusrecon/export/stix.py`. Preserve the signature format. Add a mapping table for BBOT, Amass, Nessus, Nuclei, CSV and STIX that identifies supplied, unavailable and intentionally withheld fields.

## Acceptance criteria

- [ ] Drive a synthetic BBOT file through the normal ingest → save → reopen → export → sign → verify path. The recipient can match the exported observation to the original source ID and time.
- [ ] Use one redistributable fixture per supported importer. Test two observations of one entity, duplicate import, old states without the new fields, timestamp offsets and equivalent IDs from different sources.
- [ ] An absent observation time stays unknown in the client data. Embedded credentials, raw payloads and unapproved tags stay out. Update the evidence mapping documentation and offline handoff test.

## Sequencing

Independent foundation for G02, G05 and G06.

## Source artifact references

The client STIX extension `x_nexusrecon_observations` carries a source label
and, where available, an original record or run ID. For formats that lack a
unique observation ID, use `artifact_sha256` and the one-based
`record_index` to match the original file and locate the source record.

| Importer | Record index | Observation time |
|---|---|---|
| Amass | Parsed JSON object ordinal | Unknown |
| Nessus | XML `ReportHost` ordinal, including evidence derived for that host | Unknown |
| Nuclei | JSON array position or physical JSONL line number | Timestamp when an explicit offset is present |
| CSV | Data row ordinal after the header | Optional `--observed-at-column` with an ISO 8601 timestamp and offset |
| STIX | Position in the bundle’s objects array, plus canonical object and bundle IDs where present | A validated imported extension may carry an upstream time |

These references contain the file digest and logical location. They omit the
local path and raw record content. An observation imported from another
bundle remains a claim from that bundle. Signature verification is separate.
