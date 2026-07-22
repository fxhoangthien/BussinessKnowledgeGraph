from app.schemas.chat import GraphSliceResponse, ModuleDetailResponse, ModuleListResponse


def test_graph_slice_response_counts_match_lists() -> None:
    payload = GraphSliceResponse(
        mode="subgraph",
        nodes=[{"id": "A", "type": "Law", "label": "A", "aliases": []}],
        edges=[],
        truncated=False,
        node_count=1,
        edge_count=0,
    )
    assert payload.node_count == 1
    assert payload.nodes[0].id == "A"


def test_module_list_and_detail_shapes() -> None:
    listing = ModuleListResponse(
        modules=[
            {
                "code": "HR02",
                "name": "Tiền lương",
                "domain": "HR",
                "status": "complete",
                "source_path": "docs/hr/HR02/README.md",
            }
        ],
        count=1,
    )
    assert listing.count == 1
    detail = ModuleDetailResponse(
        code="HR02",
        name="Tiền lương",
        domain="HR",
        status="complete",
        source_path="docs/hr/HR02/README.md",
        sections=[{"section": "Khung pháp lý", "source_path": "docs/hr/HR02/README.md"}],
    )
    assert detail.sections[0].section == "Khung pháp lý"
