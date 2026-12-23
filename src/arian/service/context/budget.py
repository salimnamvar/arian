"""Deterministic reduction of planned source entries under budget pressure."""

from dataclasses import replace

from arian.domain.context.models import ContextChunk
from arian.domain.context.models import ContextPlan
from arian.domain.context.models import MaterializedChunk

BUDGET_EXCEEDED = "Rendered context exceeds the requested token budget"


def reduce(
    a_plan: ContextPlan, a_chunks: tuple[MaterializedChunk, ...]
) -> tuple[str, tuple[ContextPlan, tuple[MaterializedChunk, ...]] | None]:
    """Keep the highest-priority half of the selected paths and omit the full tree."""
    msg = "success"
    output: tuple[ContextPlan, tuple[MaterializedChunk, ...]] | None = None
    b_continue = True
    priorities: dict[str, int] = {}
    for chunk in a_plan.chunks:
        for file in chunk.files:
            priorities[file.path] = min(priorities.get(file.path, file.importance), file.importance)
    if not priorities or (len(priorities) == 1 and not a_plan.repository_files):
        msg = BUDGET_EXCEEDED
        b_continue = False
    if b_continue:
        ordered = sorted(priorities, key=lambda path: (priorities[path], path))
        kept = set(ordered[: max(1, len(ordered) // 2)])
        planned: list[ContextChunk] = []
        materialized: list[MaterializedChunk] = []
        for chunk in a_plan.chunks:
            files = tuple(file for file in chunk.files if file.path in kept)
            if files:
                planned.append(replace(chunk, files=files, token_count=sum(file.tokens for file in files)))
        for materialized_chunk in a_chunks:
            entries = tuple(entry for entry in materialized_chunk.entries if entry.path in kept)
            if entries:
                materialized.append(
                    replace(materialized_chunk, entries=entries, token_count=sum(entry.tokens for entry in entries))
                )
        metadata = dict(a_plan.metadata or {})
        previous = metadata.get("budget_omitted_files", 0)
        metadata["budget_omitted_files"] = (previous if isinstance(previous, int) else 0) + len(priorities) - len(kept)
        plan = replace(
            a_plan,
            chunks=tuple(planned),
            total_tokens=sum(chunk.token_count for chunk in planned),
            total_files=sum(len(chunk.files) for chunk in planned),
            metadata=metadata,
            repository_files=(),
        )
        output = (plan, tuple(materialized))
    return msg, output
