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

## Initial field mapping

| Format | Observation reference and time in this change |
|---|---|
| BBOT | Canonical typed event/run references, Unix observation time, producer, and enumerated safe tags |
| Amass | Existing source label. No standardized observation reference or timestamp mapping |
| Nessus | Existing graph mappings. Plugin IDs describe checks and do not uniquely identify individual observations |
| Nuclei | Existing graph mappings. Template IDs describe checks and do not uniquely identify individual observations |
| CSV | Existing column mapping and source label. External observation references require an explicit column contract |
| STIX | Native export writes the observation extension. Import of third-party extensions requires a defined trust and validation contract |
