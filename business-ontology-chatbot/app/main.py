from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from app.config import Settings, get_settings
from app.routers.chat import router as chat_router
from app.services.chat_service import ChatService
from app.services.graph import GraphService
from app.services.llm import GeminiLLM
from app.services.retriever import HybridRetriever
from rag.core import TfidfIndex


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = resolved_settings
        app.state.graph = None
        app.state.index = None
        app.state.chat_service = None
        hints: list[str] = []

        try:
            app.state.graph = GraphService.load(resolved_settings.graph_dir)
        except (FileNotFoundError, OSError, ValueError):
            hints.append(
                "Graph unavailable. Run `node tools/build-graph.mjs` "
                "from the repository root."
            )
        try:
            app.state.index = TfidfIndex.load(resolved_settings.index_dir)
        except (FileNotFoundError, OSError, ValueError, KeyError):
            hints.append(
                "Index unavailable. Run "
                "`python scripts/index_modules.py --reset` from the app root."
            )

        if app.state.graph is not None and app.state.index is not None:
            retriever = HybridRetriever(
                app.state.graph,
                app.state.index,
                max_context_chunks=resolved_settings.max_context_chunks,
            )
            llm = GeminiLLM(resolved_settings)
            app.state.chat_service = ChatService(retriever, llm)
        app.state.startup_hints = hints
        yield

    app = FastAPI(
        title="Business Ontology Chatbot",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.include_router(chat_router)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        del request
        return JSONResponse(
            status_code=422,
            content={"error": "validation_error", "detail": str(exc)},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        del request, exc
        return JSONResponse(
            status_code=500,
            content={
                "error": "internal_error",
                "detail": "An unexpected server error occurred.",
            },
        )

    @app.get("/", include_in_schema=False, response_model=None)
    async def static_index() -> FileResponse | JSONResponse:
        index_path = resolved_settings.app_root / "static" / "index.html"
        if not index_path.is_file():
            return JSONResponse(
                status_code=503,
                content={
                    "error": "static_unavailable",
                    "detail": "Static UI has not been installed.",
                },
            )
        return FileResponse(index_path)

    return app


app = create_app()
