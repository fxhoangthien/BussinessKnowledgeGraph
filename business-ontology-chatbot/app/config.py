from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Mapping

import yaml
from pydantic import BaseModel, ConfigDict, Field


_PLACEHOLDER_KEYS: frozenset[str] = frozenset(
    {
        "",
        "your-api-key",
        "your_api_key",
        "replace-me",
        "replace_me",
        "changeme",
        "gemini_api_key",
    }
)


class Settings(BaseModel):
    """Resolved application settings."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    app_root: Path
    repo_root: Path
    docs_dir: Path
    schema_dir: Path
    graph_dir: Path
    index_dir: Path
    default_top_k: int = Field(default=5, ge=1, le=20)
    max_context_chunks: int = Field(default=8, ge=1, le=30)
    gemini_model: str = "gemini-flash-latest"
    gemini_api_key: str = ""
    requested_llm_backend: str = "gemini"
    request_timeout_seconds: float = Field(default=30.0, gt=0)

    @property
    def gemini_enabled(self) -> bool:
        normalized_key = self.gemini_api_key.strip().lower()
        return (
            self.requested_llm_backend.strip().lower() == "gemini"
            and normalized_key not in _PLACEHOLDER_KEYS
            and len(normalized_key) >= 10
        )

    @property
    def llm_backend(self) -> str:
        return "gemini" if self.gemini_enabled else "extractive"


def _read_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip("\"'")
    return values


def _resolve_path(app_root: Path, configured_path: str) -> Path:
    path = Path(configured_path)
    if not path.is_absolute():
        path = app_root / path
    return path.resolve()


def load_settings(
    config_path: Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Settings:
    """Load YAML plus this app's .env and resolve all configured paths."""

    resolved_config = (
        config_path.resolve()
        if config_path is not None
        else (Path(__file__).resolve().parents[1] / "config.yaml")
    )
    app_root = resolved_config.parent
    repo_root = app_root.parent.resolve()
    raw_config = yaml.safe_load(resolved_config.read_text(encoding="utf-8")) or {}
    paths = raw_config.get("paths", {})
    retrieval = raw_config.get("retrieval", {})
    llm = raw_config.get("llm", {})

    environment: dict[str, str] = _read_dotenv(app_root / ".env")
    environment.update(dict(os.environ if environ is None else environ))

    return Settings(
        app_root=app_root,
        repo_root=repo_root,
        docs_dir=_resolve_path(app_root, str(paths.get("docs", "../docs"))),
        schema_dir=_resolve_path(app_root, str(paths.get("schema", "../schema"))),
        graph_dir=_resolve_path(app_root, str(paths.get("graph", "../graph"))),
        index_dir=_resolve_path(app_root, str(paths.get("index", "data/index"))),
        default_top_k=int(retrieval.get("top_k", 5)),
        max_context_chunks=int(retrieval.get("max_context_chunks", 8)),
        gemini_model=environment.get(
            "GEMINI_MODEL", str(llm.get("model", "gemini-flash-latest"))
        ),
        gemini_api_key=environment.get("GEMINI_API_KEY", ""),
        requested_llm_backend=environment.get(
            "LLM_BACKEND", str(llm.get("backend", "gemini"))
        ),
        request_timeout_seconds=float(llm.get("timeout_seconds", 30.0)),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return one cached Settings instance for dependency injection."""

    return load_settings()
