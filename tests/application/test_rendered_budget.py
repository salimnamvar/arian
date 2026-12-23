"""Rendered budget checks at the application write boundary."""

from pathlib import Path

import pytest

from arian.application.context import ContextRequest
from arian.bootstrap.application import create_application


@pytest.mark.parametrize("budget", [1, 100000])
async def test_rendered_budget_preserves_destination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, budget: int
) -> None:
    (tmp_path / "sample.py").write_text("value = 'hello'\n", encoding="utf-8")
    destination = tmp_path / "context.md"
    destination.write_text("previous output", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    app = create_application()
    monkeypatch.setattr(app, "_count_tokens", len)
    result = await app.execute(ContextRequest(paths=("sample.py",), output_path=str(destination), budget=budget))

    assert result.is_success is (budget == 100000)
    if budget == 100000:
        assert result.value is not None
        assert result.value.total_tokens == len(destination.read_text(encoding="utf-8"))
    else:
        assert "budget" in result.message
        assert destination.read_text(encoding="utf-8") == "previous output"


async def test_counter_failure_does_not_write(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "sample.py").write_text("value = 1\n", encoding="utf-8")
    destination = tmp_path / "context.md"
    monkeypatch.chdir(tmp_path)
    app = create_application()

    def unavailable(a_text: str) -> int:
        return int(a_text)

    monkeypatch.setattr(app, "_count_tokens", unavailable)
    result = await app.execute(ContextRequest(paths=("sample.py",), output_path=str(destination), budget=100000))
    assert not result.is_success
    assert result.message == "Exact token counting failed"
    assert not destination.exists()


async def test_budget_reduces_and_rerenders_deterministically(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for index in range(24):
        (tmp_path / f"module_{index:02}.py").write_text("value = 'example'\n" * 12, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    app = create_application()
    monkeypatch.setattr(app, "_count_tokens", len)
    destination = tmp_path / "context.md"
    request = ContextRequest(paths=(".",), output_path=str(destination), budget=2500)
    first = await app.execute(request)
    assert first.is_success
    assert first.value is not None
    artifact = destination.read_text(encoding="utf-8")
    assert len(artifact) <= 2500
    assert first.value.total_tokens == len(artifact)
    assert "budget_omitted_files:" in artifact
    assert "repository_tree: omitted for budget" in artifact
    destination.unlink()
    second = await app.execute(request)
    assert second.is_success
    assert destination.read_text(encoding="utf-8") == artifact
