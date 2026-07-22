from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings, load_settings
from app.schemas.chat import ChatRequest


def test_settings_resolve_paths_from_repository_root(tmp_path: Path) -> None:
    app_root = tmp_path / "business-ontology-chatbot"
    app_root.mkdir()
    config_path = app_root / "config.yaml"
    config_path.write_text(
        "\n".join(
            [
                "paths:",
                "  docs: ../docs",
                "  schema: ../schema",
                "  graph: ../graph",
                "  index: data/index",
                "retrieval:",
                "  top_k: 5",
                "llm:",
                "  model: gemini-test",
            ]
        ),
        encoding="utf-8",
    )

    settings = load_settings(config_path=config_path, environ={})

    assert settings.repo_root == tmp_path.resolve()
    assert settings.docs_dir == (tmp_path / "docs").resolve()
    assert settings.index_dir == (app_root / "data" / "index").resolve()


@pytest.mark.parametrize(
    "api_key",
    ["your-api-key", "replace-me", "changeme", "GEMINI_API_KEY", ""],
)
def test_placeholder_gemini_keys_select_extractive_backend(api_key: str) -> None:
    settings = Settings(
        app_root=Path.cwd(),
        repo_root=Path.cwd(),
        docs_dir=Path.cwd(),
        schema_dir=Path.cwd(),
        graph_dir=Path.cwd(),
        index_dir=Path.cwd(),
        gemini_api_key=api_key,
    )

    assert settings.gemini_enabled is False
    assert settings.llm_backend == "extractive"


def test_chat_request_enforces_message_and_top_k_bounds() -> None:
    with pytest.raises(ValidationError):
        ChatRequest(message=" ", top_k=5)
    with pytest.raises(ValidationError):
        ChatRequest(message="HR02", top_k=0)
    with pytest.raises(ValidationError):
        ChatRequest(message="HR02", top_k=21)

    request = ChatRequest(message="  HR02 dạy gì?  ", top_k=7)
    assert request.message == "HR02 dạy gì?"
    assert request.top_k == 7
