import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from rag.core import ModuleChunk, TfidfIndex


def _settings(tmp_path: Path) -> Settings:
    app_root = tmp_path / "app-root"
    (app_root / "static").mkdir(parents=True)
    (app_root / "static" / "index.html").write_text(
        "<!doctype html><title>Business Ontology Chatbot</title>",
        encoding="utf-8",
    )
    return Settings(
        app_root=app_root,
        repo_root=tmp_path,
        docs_dir=tmp_path / "docs",
        schema_dir=tmp_path / "schema",
        graph_dir=tmp_path / "graph",
        index_dir=app_root / "data" / "index",
        gemini_api_key="replace-me",
    )


def _write_ready_data(settings: Settings) -> None:
    settings.graph_dir.mkdir(parents=True)
    (settings.graph_dir / "nodes.json").write_text(
        json.dumps(
            [
                {
                    "id": "MOD-HR02",
                    "type": "Module",
                    "label": "HR02 — Tiền lương",
                    "properties": {
                        "code": "HR02",
                        "name": "Tiền lương",
                        "status": "complete",
                    },
                },
                {
                    "id": "REG-13-2023",
                    "type": "Regulation",
                    "label": "Nghị định 13/2023",
                    "properties": {
                        "name": "Nghị định 13/2023",
                    },
                },
            ]
        ),
        encoding="utf-8",
    )
    (settings.graph_dir / "edges.json").write_text(
        json.dumps(
            [
                {
                    "from": "MOD-HR02",
                    "to": "REG-13-2023",
                    "relation": "complies_with",
                }
            ]
        ),
        encoding="utf-8",
    )
    TfidfIndex.build(
        [
            ModuleChunk(
                module_code="HR02",
                module_name="Tiền lương",
                domain="HR",
                section="Khung pháp lý",
                source_path="docs/hr02/README.md",
                content="Tiền lương phải tuân thủ quy định pháp luật.",
                related_entity_ids=[],
            )
        ]
    ).save(settings.index_dir)


def test_health_and_chat_report_not_ready_with_rebuild_hints(
    tmp_path: Path,
) -> None:
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        health = client.get("/api/v1/health")
        chat = client.post("/api/v1/chat", json={"message": "HR02 dạy gì?"})

    assert health.status_code == 200
    assert health.json()["ready"] is False
    assert "node tools/build-graph.mjs" in " ".join(health.json()["hints"])
    assert chat.status_code == 503
    assert chat.json()["error"] == "service_unavailable"
    assert "traceback" not in chat.text.lower()


def test_ready_health_chat_entity_and_static_routes(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _write_ready_data(settings)
    app = create_app(settings)

    with TestClient(app) as client:
        root = client.get("/")
        health = client.get("/api/v1/health")
        chat = client.post(
            "/api/v1/chat", json={"message": "HR02 dạy gì?", "top_k": 2}
        )
        entity = client.get("/api/v1/entities/MOD-HR02")
        missing = client.get("/api/v1/entities/UNKNOWN")
        invalid = client.post("/api/v1/chat", json={"message": "", "top_k": 99})

    assert root.status_code == 200
    assert "Business Ontology Chatbot" in root.text
    assert health.json()["ready"] is True
    assert health.json()["node_count"] == 2
    assert health.json()["chunk_count"] == 1
    assert chat.status_code == 200
    assert chat.json()["llm_backend"] == "extractive"
    assert entity.status_code == 200
    assert entity.json()["id"] == "MOD-HR02"
    assert missing.status_code == 404
    assert missing.json()["error"] == "not_found"
    assert invalid.status_code == 422
    assert invalid.headers["content-type"].startswith("application/json")


def test_graph_and_modules_endpoints(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    _write_ready_data(settings)
    app = create_app(settings)
    with TestClient(app) as client:
        graph = client.get(
            "/api/v1/graph",
            params={"mode": "subgraph", "seed_ids": "MOD-HR02", "depth": 1},
        )
        modules = client.get("/api/v1/modules", params={"q": "HR", "limit": 10})
        detail = client.get("/api/v1/modules/HR02")
        missing = client.get("/api/v1/modules/NOPE")
    assert graph.status_code == 200
    body = graph.json()
    assert body["mode"] == "subgraph"
    assert body["node_count"] == len(body["nodes"])
    assert modules.status_code == 200
    assert modules.json()["count"] >= 1
    assert detail.status_code == 200
    assert detail.json()["code"] == "HR02"
    assert missing.status_code == 404
    assert missing.json()["error"] == "not_found"


def test_graph_and_modules_503_when_unavailable(tmp_path: Path) -> None:
    app = create_app(_settings(tmp_path))
    with TestClient(app) as client:
        assert client.get("/api/v1/graph").status_code == 503
        assert client.get("/api/v1/modules").status_code == 503
