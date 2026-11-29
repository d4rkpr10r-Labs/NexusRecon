# Import theHarvester JSONL with producer outcomes intact

## Problem

theHarvester exports a summary followed by typed finding rows. Generic CSV conversion loses run metadata and cannot express that one producer returned partial evidence while another completed.

## Proposed implementation

Add `nexusrecon/ingest/theharvester.py` and a named offline ingest command in `nexusrecon/cli/main.py`. Validate against the pinned upstream contract at commit `dcd906d3270ef9125753053c91177785b6c065a2`. Map supported client-safe asset records and source/action attribution into G05's import path. Record upstream run identity, producer status and stop reason separately from local import status. Report counts and reasons for unsupported record types. Treat incoming values as inert data.

## Acceptance criteria

- [ ] Use self-authored fixtures matching the upstream format. Include one hostname attributed to two producers, a repeated row, a successful empty producer, a partial producer and an unsupported type.
- [ ] After import and native re-export, assert original attribution, run identity, supported observations and coverage outcomes. Verify idempotence and isolation between engagements.
- [ ] Exercise a malformed summary, undeclared producer, missing optional field and invalid row. Report line numbers where applicable and preserve prior state on failure. Confirm no provider calls or action execution. Document supported upstream version and field mapping.

## Sequencing

Implement after G01 and G05. The upstream reference is https://github.com/laramies/theHarvester/blob/dcd906d3270ef9125753053c91177785b6c065a2/theHarvester/lib/api/run_evidence.py.

## Command

`nexusrecon evidence import-theharvester INPUT.jsonl OUTPUT.jsonl` writes a
local evidence archive. It imports hostname and IP observations, retains
each named producer and its original status, and reports counts for other
record kinds. Review the archive before sharing any upstream stop reasons.
