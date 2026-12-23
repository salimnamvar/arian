"""Markdown renderer using Jinja2 templates."""

from __future__ import annotations

import logging
from pathlib import Path

from jinja2 import Environment
from jinja2 import FileSystemLoader
from jinja2 import TemplateError
from jinja2 import TemplateNotFound
from jinja2 import select_autoescape

from arian.domain.context.models import ContextPlan
from arian.domain.context.models import MaterializedChunk
from arian.domain.shared.output import RendererProtocol
from arian.domain.shared.result import Result
from arian.infrastructure.base import BaseInfrastructureModule
from arian.infrastructure.config import RendererConfig
from arian.util.base import ModuleMetadata

logger = logging.getLogger(__name__)


class MarkdownRenderer(RendererProtocol, BaseInfrastructureModule):
    """Renders materialized chunks as Markdown output.

    Uses Jinja2 templates for flexible output formatting.
    Receives only MaterializedChunks — never raw repository state.

    Attributes:
        _environment: Jinja2 template environment.
        _template: Loaded Jinja2 template.
    """

    def __init__(self, a_config: RendererConfig = RendererConfig()) -> None:
        """Initialize renderer with template environment.

        Args:
            a_config: Renderer configuration (template location).
        """
        BaseInfrastructureModule.__init__(
            self,
            a_metadata=ModuleMetadata(
                name="arian.infrastructure.markdown_renderer",
                layer="infrastructure",
                capabilities=frozenset({"sync"}),
            ),
        )
        self._environment: Environment = Environment(
            loader=FileSystemLoader(str(a_config.template_dir)),
            trim_blocks=True,
            lstrip_blocks=True,
            autoescape=select_autoescape(),
        )
        try:
            self._template = self._environment.get_template("document.md.jinja2")
        except TemplateNotFound:
            logger.exception("Template not found: document.md.jinja2")
            raise
        except TemplateError:
            logger.exception("Failed to load template: document.md.jinja2")
            raise

    def render(
        self,
        a_chunks: tuple[MaterializedChunk, ...],
        a_plan: ContextPlan,
    ) -> Result[str]:
        """Render materialized chunks to Markdown.

        Args:
            a_chunks: Materialized chunks with compressed content.
            a_plan: Original context plan for metadata.

        Returns:
            Result[str] with is_success, value (rendered string), and message.
        """
        result: Result[str] = Result[str].failure("uninitialized")

        try:
            chunks_data: list[dict[str, object]] = []
            total_files: int = 0

            for chunk in a_chunks:
                files_data: list[dict[str, object]] = []
                for entry in chunk.entries:
                    lang: str = entry.language or ""

                    file_data: dict[str, object] = {
                        "path": entry.path,
                        "representation": entry.compression.value,
                        "content": entry.content,
                        "language": lang,
                        "is_fragment": entry.is_fragment,
                        "fragment_label": "",
                        "continuation_hint": "",
                    }

                    if entry.is_fragment and entry.fragment_index is not None and entry.fragment_total is not None:
                        file_data["fragment_label"] = f"Fragment {entry.fragment_index + 1}/{entry.fragment_total}"

                    if entry.continues_in_chunk is not None:
                        file_data["continuation_hint"] = f"Continues in Chunk {entry.continues_in_chunk}"

                    files_data.append(file_data)
                    total_files += 1

                chunks_data.append(
                    {
                        "header": chunk.header,
                        "files": files_data,
                    }
                )

            directory_structure: str = self._map_to_directory_structure(a_plan.repository_files)
            manifest: str = self._map_to_manifest(a_plan, total_files)

            rendered: str = self._template.render(
                manifest=manifest,
                directory_structure=directory_structure,
                chunks=chunks_data,
                total_files=total_files,
                total_tokens=a_plan.total_tokens,
            )
            result = Result[str].success(rendered)
            logger.debug("Rendered materialized chunks to markdown (%d tokens)", a_plan.total_tokens)
        except TemplateError as e:
            msg = f"Template rendering failed: {e}"
            logger.exception("%s", msg)
            result = Result[str].failure(msg)

        return result

    def _map_to_directory_structure(
        self,
        a_repository_files: tuple[str, ...],
    ) -> str:
        """Build a directory tree string from all repository files.

        Renders proper hierarchy with directory nodes and Unicode box-drawing
        characters for visual clarity. Uses the full file list, not just
        materialized files, so the tree shows the complete repository structure.

        Args:
            a_repository_files: All collected file paths from the repository.

        Returns:
            Multi-line directory tree string.
        """
        paths: set[str] = set(a_repository_files)

        dirs: set[str] = set()
        for path in paths:
            parent = Path(path).parent
            while parent != Path():
                dirs.add(str(parent))
                parent = parent.parent

        all_entries: set[str] = paths | dirs
        lines: list[str] = []

        for entry_path in sorted(all_entries):
            depth = len(Path(entry_path).parts)
            indent = "│   " * (depth - 1) + "├── "
            name = Path(entry_path).name
            if entry_path in dirs:
                name += "/"
            lines.append(f"{indent}{name}")

        result: str = "\n".join(lines)
        return result

    def _map_to_manifest(self, a_plan: ContextPlan, a_total_files: int) -> str:
        """Build a YAML manifest for the context.

        Args:
            a_plan: Context plan for metadata.
            a_total_files: Total file count in plan (after budget enforcement).

        Returns:
            YAML manifest string.
        """
        meta: dict[str, str | int | dict[str, str | int | None] | dict[str, int] | list[str]] = (
            a_plan.metadata if a_plan.metadata is not None else {}
        )
        collected_count: int = len(a_plan.repository_files)
        lines: list[str] = [
            "# Arian Context Manifest",
        ]
        if "repository" in meta:
            lines.append("repository: " + str(meta["repository"]))
        if "paths" in meta:
            raw_paths = meta["paths"]
            if isinstance(raw_paths, list):
                lines.append("paths:")
                for p in raw_paths:
                    lines.append("  - " + str(p))
        lines.append("task: " + a_plan.task.value)
        if a_plan.query:
            lines.append("query: " + a_plan.query)
        if "budget" in meta:
            raw_budget = meta["budget"]
            if isinstance(raw_budget, dict):
                lines.append("budget:")
                for key in raw_budget:
                    lines.append(f"  {key}: {raw_budget[key]}")
        lines.append("collected: " + str(collected_count))
        lines.append("files: " + str(a_total_files))
        lines.append("chunks: " + str(len(a_plan.chunks)))
        lines.append("tokens: " + str(a_plan.total_tokens))
        if "scope" in meta:
            lines.append("scope: " + str(meta["scope"]))
        self._append_collection_stats(lines, meta)
        self._append_pattern_tally(lines, meta)

        result: str = "\n".join(lines)
        return result

    def _append_collection_stats(
        self,
        a_lines: list[str],
        a_meta: dict[str, str | int | dict[str, str | int | None] | dict[str, int] | list[str]],
    ) -> None:
        """Append collection statistics to manifest lines.

        Args:
            a_lines: Manifest lines to append to.
            a_meta: Metadata dict from ContextPlan.
        """
        if "budget_omitted_files" in a_meta:
            a_lines.append("budget_omitted_files: " + str(a_meta["budget_omitted_files"]))
            a_lines.append("repository_tree: omitted for budget")
        if "collection" in a_meta:
            raw_collection = a_meta["collection"]
            if isinstance(raw_collection, dict):
                a_lines.append("collection:")
                for key in raw_collection:
                    a_lines.append(f"  {key}: {raw_collection[key]}")

    def _append_pattern_tally(
        self,
        a_lines: list[str],
        a_meta: dict[str, str | int | dict[str, str | int | None] | dict[str, int] | list[str]],
    ) -> None:
        """Append the per-pattern gitignore skip tally to manifest lines.

        Args:
            a_lines: Manifest lines to append to.
            a_meta: Metadata dict from ContextPlan.
        """
        raw_patterns = a_meta.get("skipped_gitignore_by_pattern")
        if isinstance(raw_patterns, dict):
            a_lines.append("skipped_gitignore_by_pattern:")
            if not raw_patterns:
                a_lines.append("  {}")
            else:
                for key in raw_patterns:
                    a_lines.append(f"  {key}: {raw_patterns[key]}")
