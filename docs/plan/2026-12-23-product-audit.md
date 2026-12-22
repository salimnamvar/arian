# Arian — product and engineering audit

Date: 2026-12-23 (Dubai). Baseline: `feature/next` at
`aba33337b6622608f35ef5fb3461a64f1730f928`.
`main` and `develop` both point to `e8721eabc7f1f89168e8c9423b8442859292a8ef`.
The feature branch is 63 commits ahead, 0 behind. Package metadata: 0.9.0.
This is a working-branch audit, not a released-version certification.

## Executive decision

Arian should be a **local-first context compiler for developers and coding agents**:
given a repository snapshot, task/query, and token budget, return a compact,
source-grounded, explainable context artifact or structured result. It should
work without a model API key and without replacing the coding agent. Context
quality, safety, latency and predictable budget compliance—not the number of
interfaces or abstractions—are the product's competitive measures.

Do not build a web service, embedding service, editor, agent orchestrator, or
persistent agent memory until core context quality is proven. Do not stop core
product work to enforce a universal callable schema. Preserve existing contracts
and architecture rules where they improve correctness; challenge rules that add
ceremony without evidence. The existing refactoring plan remains historical
context; this audit proposes reprioritization, not unilateral removal of rules.

## Evidence and scope

- GitHub tree at pinned head: 212 tracked files; 86 under src; 83 Python source
  files and 8,621 source lines in the fetched baseline.
- Retrieved 163 text files: source, tests, core docs, configuration, CI, plans.
  Direct git clone unavailable in this environment; source retrieved via GitHub.
- The five existing competitor documents plus implementation roadmap total 5,213
  lines. These overlap; some claims are marketing comparisons rather than
  measured results. Keep them as research archives and maintain one decision
  register and one benchmark table instead.
- Python 3.12.16, editable installation, latest resolved dependencies. Ruff
  check and source format check passed. Source compile passed.
- Test run after first patch: 472 passed in 6.62 seconds, with four tokenizer
  tests excluded because initial tokenizer-data download was not available.
  Pytest third-party plugin autoload disabled and asyncio fixture loop scope set
  explicitly due to environment/plugin incompatibility. Not a full green CI claim.
- No competitor executed in the same harness yet. No performance superiority
  or market-leadership claim. Published PyPI contents not independently inspected.

## Architecture as implemented

CLI -> bootstrap composition root -> Application -> ContextBuilder ->
FileCollector -> classifier -> memory index (metadata writes) -> planner
(task role boosts, size-based estimates) -> loader/redaction -> materializer
(Python compressor) -> Markdown renderer -> writer.

The composition root uses MemoryRepositoryIndex; SQLite is not the active CLI
backend. GitAnalyzer, SummaryService and MCP placeholder are not wired into
this path. Python AST symbol extraction exists, but builder calls planner
without symbols and the CLI supplies only max_tokens, not per_chunk_target.
Do not confuse tested building blocks with end-to-end functionality.

## Findings, ordered by user impact

| ID | Priority | Finding and evidence | Decision / acceptance |
|---|---|---|---|
| A01 | P0 | Planner estimates bytes/4; materializer copies estimates; renderer includes full tree, manifest, fences and summary; orchestrator saves without final token count. CLI with budget=1 reported 1 but emitted 553 bytes (before patch), 533 with a safe one-file fixture after patch. | Guarantee exact final rendered token budget for explicitly named tokenizer; shrink/drop deterministically or fail without writing. Count after redaction; report actual and estimated separately. Tests for tiny budgets, Unicode, Markdown, many paths, every scope. |
| A02 | P0 | Recursive collector followed symlinks, including outside-root links and directory cycles. Explicit paths have a separate validation boundary. | First patch skips discovered symlinks including directory cycles; tests pass. Still require load-time confinement, race handling, absolute-path policy, safe output writes and secret fixtures before MCP. |
| A03 | P0 | Collector called read_bytes()[:8192], reading entire files merely to detect binary, before size checks. | First patch reads only 8192 bytes; regression test. Next: stat/ignore/extension early where compatible, recheck size when loading, bound traversal/file count before collection finishes, benchmark memory. |
| A04 | P0 | Gitignore explicit-directory bypass can include ordinarily ignored content; regex redaction has limited pattern coverage. | Non-overridable safety denylist and reliable secret scanner; explicit opt-in to nonsecurity ignores only. Test synthetic .env, keys, credentials, hidden directories and logs. No claim of complete sanitization. |
| A05 | P1 | --query is exposed but planner ignores it; ranking uses role/task/path instead of query or dependencies. | Implement local lexical relevance and explanations; stable tie-break and benchmark recall at fixed budgets. Otherwise reject unsupported flags. |
| A06 | P1 | Python AST symbols not passed to planner; per-chunk target absent on normal CLI. Signatures compressor applies Python logic to all languages and falls back to text; a compressed representation may not shrink. | Wire analysis where useful and measure output; introduce language capability registry and preserve actual line ranges. Fall back to full/omit, not falsely labeled signatures. |
| A07 | P1 | Renderer hand-builds YAML via string concatenation; paths and query may contain YAML/Markdown delimiters. Template fixed triple-backtick fences; provenance object not emitted as source line ranges. | Machine-readable schema, escaped/serialized metadata, adaptive fences, path/line/commit/hash provenance, omission reasons; test special characters and honest counts. |
| A08 | P1 | Index persists within application instance, paths lack repo identity, collection stats overwrite for each source. Planner gets list directly rather than searching index. | Request-local state; aggregate correct stats/deduplicate appropriately; benchmark incremental index before enabling persistence. |
| A09 | P1 | CI only triggers pushes to main/develop and PRs to main. Advertised Python 3.10–3.13 but CI tests 3.13 only. Dependencies unbounded. | CI on feature/review branches, supported Python matrix (at least oldest/newest), deterministic dev lock/constraints and clean offline tokenizer strategy. |
| A10 | P2 | Config module 994 lines; layer bases, marker protocols, several historical architecture plans. | Reduce coupling gradually with evidence; no broad renaming sprint. Every abstraction needs an active use case or a removal/deprecation decision. |

## Dead code and feature disposition

No removal should be based solely on absence from CLI: Arian ships a typed Python
package and may have external users. Search imports, public exports, dynamic
entry points, configs, docs and tests; classify first. Remove verified private
dead code in small commits; deprecate published interfaces or intentionally
schedule breaking changes. Do not delete tests to improve coverage statistics.

| Candidate | Evidence | Action |
|---|---|---|
| SummaryService | Only its own module/export and isolated test; no production call from composition root. | Remove or consolidate with materializer after public API review. Do not maintain two summaries. |
| EnvironmentSecretProvider | Exported in domain; isolated tests and future MCP README; no runtime need for API keys. | Retire from default product; deprecate/remove with compatibility decision. |
| async_lifespan | Exported, future ASGI comment, not wired. | Keep sync lifetime; eliminate duplicate future-only lifecycle if no tested consumer. |
| GitAnalyzer | Exported, no composition wiring. | Keep only if next Git diff/provenance story activates it; otherwise retire. Current semantics are not a reliable review-base selector. |
| SQLiteRepositoryIndex + connection | Repository contract tests, but CLI uses memory. | Keep as candidate for incremental indexing; benchmark first; no second parallel persistence stack. |
| SyncFunctionProtocol / AsyncFunctionProtocol | Definitions and exports, no operational call sites in source. | Do not expand speculative callable framework. Remove if no real contract use; preserve user-approved architectural constraints. |
| execute_with_retry (async) | Exposed and tested; builder has separate retry loop. | Consolidate one implementation if policies/cancellation match; sync helper active in writer. |
| MCP package | README and empty package, no executable server. | Implement thin read-only adapter after P0; not a shipping feature today. |
| Fragmentation/structure/summary levels | Planner supports paths not used by normal CLI; tests alone are not proof of usage. | Integrate with budgeted context benchmark or remove unneeded knobs. |
| --query | Real input but no relevance impact. | Implement; not a dead feature to remove permanently. |

First patch deliberately removes the wasteful complete-file read and symlink
traversal behavior, not entire exported packages. Further deletion requires
the reachability/compatibility inventory.

## Competitor report (verified official sources, 2026-12-23)

| Alternative | Actual documented capability | Arian implication |
|---|---|---|
| [Repomix](https://repomix.com/guide/command-line-options) | Repo packing, multiple tokenizer options, output token budget gate, MCP; [tree-sitter compression](https://repomix.com/guide/code-compress), [Secretlint security](https://repomix.com/guide/security), [MCP sandbox](https://repomix.com/guide/mcp-server). | Primary direct competitor. Compete on real task relevance and budget-safe selection, not basic packing. Its budget gate fails on overflow after generation; don't claim it optimizes under a hard cap. |
| [Gitingest](https://github.com/coderamp-labs/gitingest) | Repository URL or directory digest; web/link workflow, CLI, Python package and token statistics. | Benchmark time-to-first-context; keep Arian installation and export similarly simple. |
| [code2prompt](https://github.com/mufeedvh/code2prompt) | CLI repository-to-prompt, tree, templates, token count. | Baseline for portability and output ergonomics. |
| [Aider repository map](https://aider.chat/docs/repomap.html) | [Tree-sitter](https://aider.chat/2023/10/22/repomap.html) symbol graph ranking and chat-aware map budget. | Strong structural relevance baseline; Arian must demonstrate independent context utility. Aider is an agent workflow, not only a packer. |
| [Serena](https://github.com/oraios/serena) | MCP agent tools for semantic symbol retrieval, references, editing/refactoring. | Agent-facing benchmark; do not duplicate its editor. Provide context assembly over reliable read-only retrieval. |
| [Claude Context](https://github.com/zilliztech/claude-context) | MCP semantic code search using chunk embeddings and vector database; hybrid retrieval documented in [architecture guidance](https://github.com/zilliztech/claude-context/blob/master/CLAUDE.md). | Compare retrieval effectiveness; default to local lexical + graph ranking first, embeddings optional only with measured benefit. |

This selection narrows the older broad landscape. Context7 and library-doc
grounding are complementary, not the primary product to replace. Market share,
stars, vendor token-saving claims and old estimates are not benchmark values.
No tool is assumed to lack a capability merely because it is undocumented.

## Roadmap and release gates

1. **Trust (P0)** — exact final token budget, safe traversal/load policy,
   secret exclusion, correct manifests, bounded resource use, clean test CI.
   Acceptance: zero budget overflows and zero synthetic out-of-root/secret
   leakage across adversarial fixtures; no regressions; explicit unsupported
   input errors. Publish a small corrective release after integration review.
2. **Relevance (P1)** — query-aware lexical retrieval, Python symbol-aware
   selection, dependency/test adjacency, explicit include/pin, Git diff/base
   context. Compare naive pack, current Arian, and alternatives; use fixed
   budgets. Add structured JSON output with versioned schema and actual token
   counts, Markdown as one adapter.
3. **Agent integration (P1)** — stable CLI, stdout/JSON, meaningful exit
   codes, installable library, read-only stdio MCP (get_context, search,
   get_symbol, explain_context). Same request pipeline; agent cannot widen
   authorized roots. Check Codex, Claude Code and other MCP clients.
4. **Scale (P2)** — measured multi-language parsers (Python, TypeScript/JS,
   then Go/Rust/Java as demand warrants), incremental cache keyed by commit
   and content hashes, graph ranking, optional semantic retrieval.
5. **Distribution** — concise docs and demos, public reproducible benchmark,
   feedback-driven releases. Web GUI, hosted service, persistent conversation
   memory and automated editing are non-goals until justified.

## Benchmark protocol

Use fixed Git revisions; public or synthetic data only. Include small/medium/
large Python repos, one mixed TS/Python repo, synthetic secret/link/large binary
fixtures and bug/feature/review/onboarding tasks with gold source spans.
Store machine-readable fixture metadata, commands, tool versions, model/encoding,
budget, runtime, peak RSS and raw outputs outside the source package, not secrets.
Start at 1k/4k/16k budgets. No LLM judging required for first stage.

| Metric | Gate / target (proposal, not achieved claim) |
|---|---|
| Final budget overflow | 0% |
| Outside-root/secret leakage (fixture corpus) | 0 |
| Gold relevant file and symbol recall at k/budget | improve over current Arian and naive packing; publish absolute and relative |
| Context precision and redundancy | report relevant spans / supplied spans and duplicated tokens |
| Retrieval time + peak RSS | report p50/p95, cold/warm; no >10% regression absent documented tradeoff |
| Reproducibility | same revision/config/encoding yields same output, except explicitly excluded timestamps |
| Freshness | changed/deleted paths reflected on next request; no cross-repo leakage |
| Downstream task result | held-out tasks under same model, input budget and tool allowances; report failures as well as wins |

## Continuous engineering loop

Research -> choose a measurable weakness -> reproduce on pinned fixture ->
implement the smallest production improvement -> compare baseline vs new
-> run targeted plus broader tests/lint/type checks -> commit with evidence
-> update this decision register -> continue with next highest-impact item.

Use repository GitFlow and existing docs/rules. Never merge, publish or delete
public interfaces merely to satisfy a benchmark. Keep working-tree changes and
unverified experiments separate; no unbounded refactors or repeated tests without
a decision. Each milestone reports commit, reproducible command, result, limitation
and next action. Stop or request guidance when blocked, not when tests merely pass.
Review competitor docs monthly; only revise roadmap based on evidence.

## First iteration status

Completed: bounded header read, skip symbolic links at scan time, two regression
tests, CLI verification on synthetic fixtures. Pending: token counter correctness,
stronger load-time confinement and secret scanner, full CI/tokenizer run,
reachability audit/deprecations, query relevance and comparative benchmark.
