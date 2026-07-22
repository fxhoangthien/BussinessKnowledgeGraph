import json
from pathlib import Path

from scripts.validate_graph import validate_graph_dir


def _write_graph(
    graph_dir: Path,
    *,
    dangling: bool = False,
    complete_modules: bool = True,
) -> None:
    graph_dir.mkdir(parents=True)
    nodes = [
        {
            "id": "MOD-HR02",
            "type": "Module",
            "label": "HR02 — Tiền lương",
            "properties": {
                "code": "HR02",
                "name": "Tiền lương",
                "status": "complete" if complete_modules else "pending",
            },
        },
        {
            "id": "FW-OKR",
            "type": "Framework",
            "label": "OKR",
            "properties": {"aliases": ["OKR"]},
        },
    ]
    edges = [{"from": "FW-OKR", "to": "MOD-HR02", "relation": "used_in"}]
    if dangling:
        edges.append({"from": "MOD-MISSING", "to": "FW-OKR", "relation": "used_in"})
    (graph_dir / "nodes.json").write_text(
        json.dumps(nodes, ensure_ascii=False), encoding="utf-8"
    )
    (graph_dir / "edges.json").write_text(
        json.dumps(edges, ensure_ascii=False), encoding="utf-8"
    )


def test_validate_graph_reports_dangling_as_warnings(tmp_path: Path) -> None:
    graph_dir = tmp_path / "graph"
    _write_graph(graph_dir, dangling=True)

    result = validate_graph_dir(graph_dir)

    assert result.ok is True
    assert result.exit_code == 0
    assert any("Dangling" in warning for warning in result.warnings)
    assert result.errors == []


def test_validate_graph_fails_when_no_complete_modules(tmp_path: Path) -> None:
    graph_dir = tmp_path / "graph"
    _write_graph(graph_dir, complete_modules=False)

    result = validate_graph_dir(graph_dir)

    assert result.ok is False
    assert result.exit_code == 1
    assert any("zero complete modules" in error for error in result.errors)


def test_validate_graph_fails_when_files_missing(tmp_path: Path) -> None:
    result = validate_graph_dir(tmp_path / "missing-graph")

    assert result.ok is False
    assert result.exit_code == 1
    assert any("missing graph file" in error for error in result.errors)
