"""Enforce the reviewed contracts for the budget orchestration slice."""

import ast
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from arian.infrastructure.config import DomainLimitsConfig

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs/plan/layering/callable-contract-matrix.yaml"
SOURCE = ROOT / "src/arian/application/orchestrator.py"
BUDGET_METHODS = {"_render_with_budget", "_check_rendered_budget"}


def budget_violations(source, entries):
    tree = ast.parse(source)
    application = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Application")
    errors = []
    for method in application.body:
        if not isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef)) or method.name not in BUDGET_METHODS:
            continue
        entry = next((item for item in entries if item["new"] == method.name), None)
        if entry is None:
            errors.append(f"{method.name}: missing matrix entry")
        else:
            signature = ast.parse(f"def operation{entry['signature']}: pass").body[0]
            if ast.dump(signature.args) != ast.dump(method.args) or ast.unparse(method.returns) != entry["result"]:
                errors.append(f"{method.name}: signature mismatch")
        nodes = [node for statement in method.body for node in ast.walk(statement)]
        if sum(isinstance(node, ast.Return) for node in nodes) != 1 or not isinstance(method.body[-1], ast.Return):
            errors.append(f"{method.name}: return contract")
        if any(isinstance(node, ast.Raise) for node in nodes):
            errors.append(f"{method.name}: explicit raise")
        if any(isinstance(node, (ast.Import, ast.ImportFrom)) for node in nodes):
            errors.append(f"{method.name}: local dependency")
    return errors


def test_budget_contracts_match_matrix():
    entries = yaml.safe_load(MATRIX.read_text())["application"]["classes"]["Application"]
    assert {entry["new"] for entry in entries} >= BUDGET_METHODS
    assert not budget_violations(SOURCE.read_text(), entries)


def test_reduction_contract_matches_matrix():
    matrix = yaml.safe_load(MATRIX.read_text())["module_functions"]
    entry = next(item for item in matrix if item["new"] == "arian.service.context.budget.reduce")
    source = (ROOT / "src/arian/service/context/budget.py").read_text()
    tree = ast.parse(source)
    operation = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "reduce")
    signature = ast.parse(f"def operation{entry['signature']}: pass").body[0]
    assert ast.dump(operation.args) == ast.dump(signature.args)
    assert ast.unparse(operation.returns) == entry["result"]
    assert sum(isinstance(node, ast.Return) for node in ast.walk(operation)) == 1
    assert isinstance(operation.body[-1], ast.Return)
    assert not any(isinstance(node, (ast.Raise, ast.Import, ast.ImportFrom)) for node in ast.walk(operation))


@pytest.mark.parametrize(
    ("body", "entries", "error"),
    [
        ("return 1", [], "missing matrix entry"),
        (
            "return 1",
            [{"new": "_render_with_budget", "signature": "(self, a: int)", "result": "int"}],
            "signature mismatch",
        ),
        ("if True: return 1\n        return 2", [], "return contract"),
        ("raise ValueError()", [], "explicit raise"),
        ("import os\n        return 1", [], "local dependency"),
    ],
)
def test_budget_contract_rejects_invalid_source(body, entries, error):
    source = f"class Application:\n    def _render_with_budget(self) -> int:\n        {body}\n"
    assert any(error in message for message in budget_violations(source, entries))


def test_limits_reject_invalid_configuration():
    with pytest.raises(ValidationError):
        DomainLimitsConfig(max_token_budget=0)
