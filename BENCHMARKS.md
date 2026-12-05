# Agent Forge Benchmarks

Evaluated across **30** multi-domain prompts (`mode=offline-mock`).

| Metric | Phase 0 (v1) | final |
| --- | --- | --- |
| Schema Conformance | 100.0% | 100.0% |
| Graph Structural Integrity | 100.0% | 100.0% |
| AST Compile Rate | 100.0% | 100.0% |
| Spec-to-Code Isomorphism | 0.0% | 100.0% |
| Trace Grounding | 100.0% | 100.0% |
| Latency p50 / p95 | 0.02 ms / 0.04 ms | 68.42 ms / 128.36 ms |

Reproduce: `backend/.venv/bin/python -m eval.run --mode mock`
