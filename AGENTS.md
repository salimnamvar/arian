# Arian engineering agent guide

Arian is a local-first repository context compiler for developers and agents.
For a pinned source revision, task/query and budget it must produce reliable,
relevant, source-grounded context. Read README.md, docs/USAGE.md,
docs/developer/GITFLOW.md, docs/rules/index.yaml, and
[the product audit](docs/plan/2026-12-23-product-audit.md) before changes.

## Work independently in bounded iterations

1. Inspect git status and the actual current code, tests and open changes.
2. Select the highest-impact unblocked product weakness and define a measurable
   acceptance condition. Research official competitor sources only as needed.
3. Reproduce it on pinned or synthetic fixtures. Save the baseline and command.
4. Implement a small production improvement; add regression tests. Prefer a
   working product over speculative interfaces or pure naming churn.
5. Benchmark against the baseline, run relevant tests, then lint/type checks
   and broader regression tests. Report blocked tests honestly.
6. Commit with a conventional message; record evidence, remaining limitations,
   and the next task in the audit or a concise milestone document. Continue
   with the next weakness when time and access allow.

## Non-negotiable product gates

- Never expose secrets or traverse unauthorized roots; treat repository data as
  untrusted input. Do not rely on ignore patterns as a security boundary.
- A requested hard token budget applies to the complete rendered artifact,
  including metadata and tree. Never claim estimated tokens are exact.
- Preserve provenance and explain selection, omissions and compression.
- No fabricated benchmarks, claims of superiority, or test pass reports.
- Delete code only after checking production reachability, exports, documented
  APIs, tests, configuration and dynamically loaded paths. Retire unused public
  APIs through an explicit compatibility decision; do not erase tests to pass.
- Use existing layer/rule guidance. Do not invent new layers, marker classes or
  protocols without a concrete production need.
- Keep changes isolated in a feature branch. Do not merge into develop/main,
  release, or publish without an explicit review decision.

Prioritize the audit's P0 trust gaps, then relevance, agent integration, and scale.
