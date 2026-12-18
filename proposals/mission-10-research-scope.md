# Mission 10 — Knowledge Graph research scope

Status: **reserved / research-only / proposal**. Founder approved documentation preparation only (2026-12-18). No implementation, license grant, release or activation. Refer to [central plan](https://github.com/AZWORXSCIENCE/science/blob/main/proposals/mission-10-plan.md) and [pinned inventory](https://github.com/AZWORXSCIENCE/science/blob/main/proposals/mission-10-preparation.json).

## Scope

Design a deterministic, read-only prerequisite graph built from the 16 pinned CONCEPT_DEPENDENCIES.json files. Normalize existing manifest variants without changing concept IDs or source files. Edges point from prerequisite to dependent; deduplicate identical edges while retaining all declaration provenance and reject conflicting own-node declarations. Resolve every endpoint; reject self-loops, missing nodes and cycles. No general semantic inference, embeddings, remote graph service, mutable database, or duplication of domain content.
 
Proposed contracts (v0.1, not approved schemas):
- snapshot: schema_version, snapshot_id, source_refs (repository, revision, path, git_blob_sha), nodes (concept_id, owning_source_ref), edges (prerequisite_id, dependent_id, declaration_refs), deterministic topological_order, snapshot_sha256.
- query-spec: schema_version, snapshot_sha256, operation (get_node, prerequisites, dependents, learning_order), concept_id, max_depth, max_results; enforce finite bounded limits.
- query-result: schema_version, snapshot_sha256, query_digest, status, ordered concept_ids/edges, provenance, truncated flag, diagnostics. Distinguish empty results, unknown concepts and invalid snapshots; deterministic tie-breaking by exact stable ID.
- Git blob hashes identify Git objects, SHA-256 identifies raw artifact bytes; for self-digest use project-defined UTF-8 compact sorted-key JSON excluding that digest field. Reject ambiguous or non-finite JSON and unsafe paths.
 
Research must inspect the precise manifest variants, document deterministic normalization and verify each source pin. The baseline structural inventory is 96 unique concepts, 188 unique prerequisite edges, 0 unresolved endpoints, 0 cycles; not a scientific review. No unverified placeholder concept or inferred prerequisite.

## Proposed acceptance cases (all NOT_RUN)

- KG-01: Exact 16-source 96/188 reconstruction.
- KG-02: Manifest variants and direction normalization.
- KG-03: Duplicate edge with multiple provenance refs.
- KG-04: Ownership conflict rejected.
- KG-05: Missing endpoint rejected.
- KG-06: Self-loop rejected.
- KG-07: Cycle rejected.
- KG-08: Deterministic topological ordering.
- KG-09: Identical content yields identical digest.
- KG-10: Changed pin or digest rejected.
- KG-11: Unknown concept distinguished from empty.
- KG-12: Transitive prerequisite query.
- KG-13: Dependent query direction.
- KG-14: Depth and result limits with truncation.
- KG-15: Invalid JSON/nonfinite values/unsafe path rejected.
- KG-16: Version mismatch and producer provenance preserved.

## Research handoff

Nine files: `RESEARCH_REPORT.md`, `REUSE_MATRIX.json`, `CONTRACT_PROPOSAL.json`, `ACCEPTANCE_CASES.json`, `RISK_REGISTER.md`, `SOURCE_REGISTRY.json`, `REFERENCES.bib`, `IMPLEMENTATION_HANDOFF.md`, `MANIFEST.json`. Report actual source access, precise revision and blob identity, versioned contract proposals and examples, fixture inputs and expected outcomes, risk mitigations and implementation order. No claimed execution without evidence. The founder will provide the research archive externally. Human scientific and rights review remain deferred; no permission to reuse third-party assets is implied.
