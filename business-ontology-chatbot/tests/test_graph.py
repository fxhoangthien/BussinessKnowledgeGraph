import json
from pathlib import Path

from app.schemas.chat import GraphSliceResponse
from app.services.graph import GraphService


def _write_graph(graph_dir: Path, dangling: bool = False) -> None:
    graph_dir.mkdir(exist_ok=True)
    nodes = [
        {
            "id": "MOD-HR01",
            "type": "Module",
            "label": "HR01 — Tuyển dụng",
            "properties": {"code": "HR01", "name": "Tuyển dụng", "aliases": []},
        },
        {
            "id": "MOD-HR02",
            "type": "Module",
            "label": "HR02 — Tiền lương",
            "properties": {"code": "HR02", "name": "Tiền lương"},
        },
        {
            "id": "LAW-BLLD",
            "type": "Law",
            "label": "Bộ Luật Lao Động 2019",
            "properties": {
                "aliases": [
                    "BLLĐ 2019",
                    "BLLĐ 45/2019",
                    "45/2019/QH14",
                    "Luật Lao Động 2019",
                    "Bộ Luật Lao Động",
                ]
            },
        },
        {
            "id": "FW-OKR",
            "type": "Framework",
            "label": "OKR",
            "properties": {"aliases": ["Objectives and Key Results", "OKR"]},
        },
        {
            "id": "LAW-ND13",
            "type": "Law",
            "label": "Nghị Định 13/2023/NĐ-CP (Bảo vệ dữ liệu cá nhân)",
            "properties": {
                "aliases": [
                    "NĐ 13/2023",
                    "NĐ13/2023",
                    "13/2023/NĐ-CP",
                    "PDPA VN",
                    "Nghị định 13",
                ]
            },
        },
        {
            "id": "STD-IFRS15",
            "type": "Standard",
            "label": "IFRS 15 — Revenue from Contracts with Customers",
            "properties": {
                "aliases": ["IFRS 15", "IFRS15", "Revenue Recognition IFRS"]
            },
        },
        {
            "id": "STD-IFRS16",
            "type": "Standard",
            "label": "IFRS 16 — Leases",
            "properties": {"aliases": ["IFRS 16", "IFRS16"]},
        },
    ]
    edges = [
        {"from": "MOD-HR01", "to": "MOD-HR02", "relation": "prerequisite_of"},
        {"from": "MOD-HR02", "to": "LAW-BLLD", "relation": "regulated_by"},
        {"from": "FW-OKR", "to": "MOD-HR01", "relation": "used_in"},
        {"from": "MOD-HR02", "to": "STD-IFRS15", "relation": "implements"},
    ]
    if dangling:
        edges.append({"from": "MOD-MISSING", "to": "FW-OKR", "relation": "used_in"})
    (graph_dir / "nodes.json").write_text(
        json.dumps(nodes, ensure_ascii=False), encoding="utf-8"
    )
    (graph_dir / "edges.json").write_text(
        json.dumps(edges, ensure_ascii=False), encoding="utf-8"
    )


def test_resolves_aliases_and_module_codes(tmp_path: Path) -> None:
    _write_graph(tmp_path / "graph")
    graph = GraphService.load(tmp_path / "graph")

    hits = graph.resolve_entities("BLLĐ ảnh hưởng HR02 như thế nào?")

    assert [node.id for node in hits] == ["LAW-BLLD", "MOD-HR02"]


def test_resolves_short_queries_against_production_shaped_aliases(
    tmp_path: Path,
) -> None:
    _write_graph(tmp_path / "graph")
    graph = GraphService.load(tmp_path / "graph")

    assert [node.id for node in graph.resolve_entities("BLLĐ")] == ["LAW-BLLD"]
    assert [node.id for node in graph.resolve_entities("NĐ 13")] == ["LAW-ND13"]
    assert [node.id for node in graph.resolve_entities("IFRS 15")] == ["STD-IFRS15"]


def test_alias_matching_is_boundary_aware(tmp_path: Path) -> None:
    _write_graph(tmp_path / "graph")
    graph = GraphService.load(tmp_path / "graph")

    assert graph.resolve_entities("IFRS1500") == []
    assert graph.resolve_entities("BLL") == []
    assert [node.id for node in graph.resolve_entities("broker OKR")] == ["FW-OKR"]


def test_digit_only_alias_variants_do_not_resolve_laws(tmp_path: Path) -> None:
    _write_graph(tmp_path / "graph")
    graph = GraphService.load(tmp_path / "graph")

    assert graph.resolve_entities("Mục 13 nói gì?") == []
    assert graph.resolve_entities("Phụ lục 45?") == []
    assert [node.id for node in graph.resolve_entities("NĐ 13")] == ["LAW-ND13"]
    assert [node.id for node in graph.resolve_entities("BLLĐ")] == ["LAW-BLLD"]
    assert [node.id for node in graph.resolve_entities("45/2019/QH14")] == [
        "LAW-BLLD"
    ]
    assert [node.id for node in graph.resolve_entities("13/2023/NĐ-CP")] == [
        "LAW-ND13"
    ]


def test_module_and_law_context_return_neighbors_and_relations(tmp_path: Path) -> None:
    _write_graph(tmp_path / "graph")
    graph = GraphService.load(tmp_path / "graph")

    module_context = graph.module_context("HR02")
    law_context = graph.entity_context("LAW-BLLD")

    assert {entity.id for entity in module_context.entities} == {
        "MOD-HR01",
        "MOD-HR02",
        "LAW-BLLD",
        "STD-IFRS15",
    }
    assert [relation.type for relation in law_context.relations] == ["regulated_by"]
    assert law_context.module_codes == {"HR02"}


def test_entity_context_finds_modules_using_framework(tmp_path: Path) -> None:
    _write_graph(tmp_path / "graph")
    graph = GraphService.load(tmp_path / "graph")

    context = graph.entity_context("FW-OKR")

    assert context.module_codes == {"HR01"}
    assert context.relations[0].type == "used_in"


def test_entity_card_returns_exact_matched_entity(tmp_path: Path) -> None:
    _write_graph(tmp_path / "graph")
    graph = GraphService.load(tmp_path / "graph")

    card = graph.entity_card("STD-IFRS15")
    context = graph.entity_context("STD-IFRS15")

    assert card is not None
    assert card.id == "STD-IFRS15"
    assert context.entities[0].id != "STD-IFRS15"
    assert card.id == "STD-IFRS15"


def test_shortest_module_path_and_dangling_validation(tmp_path: Path) -> None:
    _write_graph(tmp_path / "graph", dangling=True)
    graph = GraphService.load(tmp_path / "graph")

    path = graph.shortest_path("HR01", "HR02")
    errors = graph.validate()

    assert [node.id for node in path] == ["MOD-HR01", "MOD-HR02"]
    assert errors == ["Dangling edge endpoint: MOD-MISSING -> FW-OKR"]


def test_path_context_returns_only_path_nodes_and_edges(tmp_path: Path) -> None:
    graph_dir = tmp_path / "graph"
    graph_dir.mkdir()
    nodes = [
        {
            "id": "MOD-F01",
            "type": "Module",
            "label": "F01",
            "properties": {"code": "F01", "name": "F01"},
        },
        {
            "id": "MOD-HR01",
            "type": "Module",
            "label": "HR01",
            "properties": {"code": "HR01", "name": "HR01"},
        },
        {
            "id": "MOD-HR02",
            "type": "Module",
            "label": "HR02",
            "properties": {"code": "HR02", "name": "HR02"},
        },
        {
            "id": "FW-EXTRA",
            "type": "Framework",
            "label": "Extra",
            "properties": {},
        },
    ]
    edges = [
        {"from": "MOD-F01", "to": "MOD-HR01", "relation": "prerequisite_of"},
        {"from": "MOD-HR01", "to": "MOD-HR02", "relation": "prerequisite_of"},
        {"from": "FW-EXTRA", "to": "MOD-HR01", "relation": "used_in"},
    ]
    (graph_dir / "nodes.json").write_text(
        json.dumps(nodes, ensure_ascii=False), encoding="utf-8"
    )
    (graph_dir / "edges.json").write_text(
        json.dumps(edges, ensure_ascii=False), encoding="utf-8"
    )
    graph = GraphService.load(graph_dir)

    context = graph.path_context("F01", "HR02")

    assert [entity.id for entity in context.entities] == [
        "MOD-F01",
        "MOD-HR01",
        "MOD-HR02",
    ]
    assert [relation.type for relation in context.relations] == [
        "prerequisite_of",
        "prerequisite_of",
    ]
    assert "FW-EXTRA" not in {entity.id for entity in context.entities}
    assert context.module_codes == {"F01", "HR01", "HR02"}


def test_slice_graph_subgraph_includes_one_hop_neighbors(tmp_path: Path) -> None:
    _write_graph(tmp_path)
    graph = GraphService.load(tmp_path)
    result = graph.slice_graph(mode="subgraph", seed_ids=["MOD-HR02"], depth=1, limit=120)
    assert isinstance(result, GraphSliceResponse)
    ids = {node.id for node in result.nodes}
    assert "MOD-HR02" in ids
    assert "LAW-BLLD" in ids  # regulated_by neighbor
    assert "MOD-HR01" in ids  # prerequisite neighbor
    assert any(e.relation == "regulated_by" for e in result.edges)
    assert result.truncated is False
    assert result.node_count == len(result.nodes)


def test_slice_graph_full_respects_type_filter_and_limit(tmp_path: Path) -> None:
    _write_graph(tmp_path)
    graph = GraphService.load(tmp_path)
    result = graph.slice_graph(
        mode="full",
        seed_ids=[],
        types=["Module"],
        limit=1,
    )
    assert result.mode == "full"
    assert len(result.nodes) == 1
    assert result.nodes[0].type == "Module"
    assert result.truncated is True


def test_slice_graph_ignores_unknown_seeds(tmp_path: Path) -> None:
    _write_graph(tmp_path)
    graph = GraphService.load(tmp_path)
    result = graph.slice_graph(mode="subgraph", seed_ids=["MISSING"], depth=1)
    assert result.nodes == []
    assert result.edges == []


def test_slice_graph_full_prefers_seed_neighborhood_when_truncating(
    tmp_path: Path,
) -> None:
    _write_graph(tmp_path)
    graph = GraphService.load(tmp_path)
    result = graph.slice_graph(
        mode="full",
        seed_ids=["MOD-HR02"],
        limit=3,
    )
    ids = {node.id for node in result.nodes}
    assert len(ids) == 3
    assert result.truncated is True
    assert "MOD-HR02" in ids
    seed_neighborhood = {"MOD-HR02", "MOD-HR01", "LAW-BLLD", "STD-IFRS15"}
    assert ids.issubset(seed_neighborhood)
    assert "LAW-ND13" not in ids
    assert "STD-IFRS16" not in ids
    assert "FW-OKR" not in ids


def test_slice_graph_clamps_depth_and_limit(tmp_path: Path) -> None:
    graph_dir = tmp_path / "chain"
    graph_dir.mkdir()
    nodes = [
        {
            "id": f"MOD-N{i}",
            "type": "Module",
            "label": f"N{i}",
            "properties": {"code": f"N{i}"},
        }
        for i in range(5)
    ]
    edges = [
        {"from": f"MOD-N{i}", "to": f"MOD-N{i + 1}", "relation": "prerequisite_of"}
        for i in range(4)
    ]
    (graph_dir / "nodes.json").write_text(json.dumps(nodes), encoding="utf-8")
    (graph_dir / "edges.json").write_text(json.dumps(edges), encoding="utf-8")
    graph = GraphService.load(graph_dir)

    depth_two = graph.slice_graph(
        mode="subgraph", seed_ids=["MOD-N0"], depth=2, limit=300
    )
    depth_five = graph.slice_graph(
        mode="subgraph", seed_ids=["MOD-N0"], depth=5, limit=300
    )
    ids_two = {node.id for node in depth_two.nodes}
    ids_five = {node.id for node in depth_five.nodes}
    assert ids_five == ids_two
    assert ids_two == {"MOD-N0", "MOD-N1", "MOD-N2"}
    assert "MOD-N3" not in ids_five
    assert "MOD-N4" not in ids_five

    uncapped_small = graph.slice_graph(mode="full", seed_ids=[], limit=500)
    assert len(uncapped_small.nodes) == 5
    assert uncapped_small.truncated is False

    large_dir = tmp_path / "large"
    large_dir.mkdir()
    large_nodes = [
        {"id": f"MOD-X{i}", "type": "Module", "label": f"X{i}", "properties": {}}
        for i in range(350)
    ]
    (large_dir / "nodes.json").write_text(
        json.dumps(large_nodes), encoding="utf-8"
    )
    (large_dir / "edges.json").write_text("[]", encoding="utf-8")
    large_graph = GraphService.load(large_dir)
    capped = large_graph.slice_graph(mode="full", seed_ids=[], limit=500)
    assert len(capped.nodes) == 300
    assert capped.truncated is True
