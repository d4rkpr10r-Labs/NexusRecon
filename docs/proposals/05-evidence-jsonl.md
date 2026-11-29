# Round-trip a completed run as versioned evidence JSONL

## Problem

Current findings JSON, audit JSONL, Jira records and STIX expose different views. A recipient needs one documented interchange format for the supported evidence of a completed run, including coverage.

## Proposed implementation

Define a versioned JSONL format with a run summary, source outcomes, stable observation/finding records, relationships, citations and defined redaction rules. Add local export and import entry points, reusing `nexusrecon/ingest/types.py` and the validated graph/state writers. List exactly which completed-run fields round-trip and which sensitive or operational fields are excluded. Stage and validate records before committing imported state. Imported records must remain offline evidence, with collection disabled.

## Acceptance criteria

- [ ] Export a synthetic run, import it into an empty workspace and re-export. Compare normalized records for identifiers, observation times, attribution, relationships, counts and partial or failed source outcomes.
- [ ] Import the same file twice with stable results. Reject duplicate conflicting IDs, invalid references, truncated files and unsupported major versions without partial state changes. Test a large input with bounded processing.
- [ ] Read legacy campaign state; ensure missing historical values are explicit. Inspect recipient files for raw credentials, private notes and operational configuration. Document schema, limits, compatibility and redaction.

## Sequencing

Use G01 provenance and G03 review semantics. Provides the common ingestion contract for G06.
