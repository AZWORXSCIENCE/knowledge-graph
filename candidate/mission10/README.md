# Mission 10 — read-only graph candidate

Owner-approved engineering scope; scientific review pending, rights deferred, L0 / NOASSERTION. The founder-supplied Gemini nine-file package remains in the founder's archive; audit hashes are recorded in research-audit.json. All 16 source manifest bytes are retained as pinned same-organization metadata fixtures (no license grant); source references are verified as Git blobs and raw SHA-256. No external source assertions were independently reviewed.

## Reproduce
From this directory: `python -m pip install -r requirements.txt`; `python -m unittest discover -s tests -v`.
`graph.build(graph.pinned_sources())` returns the exact 96-node / 188-edge DAG. `graph.query(snapshot, spec)` returns versioned, deterministic read-only results. No network/storage service, inference, or source rewrites.

## Research reconciliation
- Existing schemas extracted from Gemini's proposal and checked structurally. Runtime checks enforce ownership, resolvability, cycle rejection, provenance and digest semantics.
- KG-09 corrected: different raw bytes require different Git blob/byte digests and therefore different snapshot identities; test permutes ingestion order of identical pins, then confirms repinned bytes change identity. This is stronger than equating different provenance.
- Source examples and 140 bibliography keys across both research bundles were checked structurally, not certified as external scientific references. Metadata from duplicate edge declarations is preserved by source and declaration kind, not individual byte offsets.
- Query bounds: graph <=1,000 nodes/10,000 edges, <=128 sources. BFS shortest-depth then ID; learning order uses Kahn tie-breaking; incomplete traversal is explicit. Result edges induced by returned nodes plus target; no implicit prerequisites. Query callers must supply a trusted snapshot digest; content hashes are not signatures. No claim of hostile-input sandbox.
- The separate graph-interop fixture is entirely synthetic with dummy revision identity. It exists solely to test matching graph/Agents schema and status contracts.

17 local checks passed, including KG-01–16 and synthetic interoperability regeneration. Verify CI before activation. No scientific review, public release or license change.
