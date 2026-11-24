# Knowledge-Base Governance

The knowledge base is a controlled information asset. A document may support patient-facing answers only after its provenance, permission, review status, and effective version have been recorded.

## Required metadata

Every document and every indexed chunk must retain:

- Stable source identifier
- Source type: `who`, `amdc`, or another explicitly approved source
- Title and publisher or owner
- Official URL or controlled internal file reference
- Page or section where available
- Publication, effective, and review dates where available
- Version
- Approval status: `draft`, `approved`, `expired`, or `withdrawn`
- Language and controlled topic

## Intake rules

1. Use only public WHO material or AMDC-authorized content.
2. Confirm permission and document ownership before ingestion.
3. Do not place patient-identifiable information in this repository or knowledge base.
4. Inspect extracted text, especially OCR and tables, against the source document.
5. Mark superseded documents inactive rather than allowing old and current versions to compete.
6. Route conflicting, stale, or clinically consequential content to the designated AMDC reviewer.

The `data/who` and `data/amdc` directories intentionally contain no source documents yet. Adding AMDC material requires an assigned owner and explicit approval.
