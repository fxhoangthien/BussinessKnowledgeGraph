from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from app.config import get_settings  # noqa: E402
from app.services.graph import GraphService  # noqa: E402


@dataclass(slots=True)
class ValidationResult:
    ok: bool
    exit_code: int
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    node_count: int = 0
    edge_count: int = 0
    complete_module_count: int = 0


def validate_graph_dir(graph_dir: Path) -> ValidationResult:
    """Validate graph files; dangling endpoints are warnings, not hard failures."""

    required_files = [graph_dir / "nodes.json", graph_dir / "edges.json"]
    missing = [path for path in required_files if not path.is_file()]
    if missing:
        return ValidationResult(
            ok=False,
            exit_code=1,
            errors=[f"missing graph file: {path}" for path in missing],
        )

    graph = GraphService.load(graph_dir)
    complete_modules = [
        node
        for node in graph.nodes.values()
        if node.type == "Module"
        and str(node.properties.get("status", "")).lower() == "complete"
    ]
    warnings = graph.validate()
    errors: list[str] = []
    if not complete_modules:
        errors.append("Graph contains zero complete modules")

    return ValidationResult(
        ok=not errors,
        exit_code=0 if not errors else 1,
        errors=errors,
        warnings=warnings,
        node_count=graph.node_count,
        edge_count=graph.edge_count,
        complete_module_count=len(complete_modules),
    )


def main() -> int:
    settings = get_settings()
    result = validate_graph_dir(settings.graph_dir)
    for error in result.errors:
        print(f"ERROR: {error}", file=sys.stderr)
    for warning in result.warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    if result.errors and any("missing graph file" in error for error in result.errors):
        print("Run: node tools/build-graph.mjs", file=sys.stderr)
    if result.ok:
        print(
            f"Graph valid: {result.node_count} nodes, {result.edge_count} edges, "
            f"{result.complete_module_count} complete modules"
            + (
                f" ({len(result.warnings)} dangling-edge warnings)"
                if result.warnings
                else ""
            )
        )
    return result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
