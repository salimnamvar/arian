"""Restricted files and symlinks remain excluded for explicit scans."""

from pathlib import Path

import pytest

from arian.application.context import ContextRequest
from arian.bootstrap.application import create_application


async def test_explicit_directory_cannot_include_secrets_or_external_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "repo"
    root.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("OUTSIDE_CANARY_8274", encoding="utf-8")
    (root / "outside-link.py").symlink_to(outside)
    (root / "cycle").symlink_to(root, target_is_directory=True)
    (root / ".env").write_text("SECRET_CANARY_8274", encoding="utf-8")
    (root / ".env.production").write_text("SECRET_CANARY_8274", encoding="utf-8")
    (root / "private.key").write_text("SECRET_CANARY_8274", encoding="utf-8")
    (root / "safe.py").write_text("safe_value = 1\n", encoding="utf-8")
    monkeypatch.chdir(root)
    destination = tmp_path / "context.md"
    result = await create_application().execute(ContextRequest(paths=(".",), output_path=str(destination)))
    assert result.is_success
    content = destination.read_text(encoding="utf-8")
    assert "safe_value" in content
    assert "SECRET_CANARY_8274" not in content
    assert "OUTSIDE_CANARY_8274" not in content
