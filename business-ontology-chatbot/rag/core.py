from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, Mapping, Sequence

import joblib
import yaml
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer


_FRONTMATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*\r?\n", re.DOTALL)
_HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$", re.MULTILINE)
_PLACEHOLDER_MARKERS: tuple[str, ...] = ("todo", "tbd", "placeholder", "đang cập nhật")


@dataclass(frozen=True, slots=True)
class ParsedModule:
    code: str
    name: str
    domain: str
    status: str
    body: str
    source_path: str

    @property
    def is_complete(self) -> bool:
        status = self.status.strip().lower()
        if status:
            return status in {"complete", "completed", "done"}
        lowered = self.body.lower()
        return len(self.body.strip()) >= 500 and not any(
            marker in lowered for marker in _PLACEHOLDER_MARKERS
        )


@dataclass(frozen=True, slots=True)
class ModuleChunk:
    module_code: str
    module_name: str
    domain: str
    section: str
    source_path: str
    content: str
    related_entity_ids: list[str]


@dataclass(frozen=True, slots=True)
class SearchHit:
    chunk: ModuleChunk
    score: float


def parse_module(path: Path, docs_root: Path) -> ParsedModule | None:
    """Parse a handbook README and its YAML frontmatter."""

    raw = path.read_text(encoding="utf-8")
    match = _FRONTMATTER_RE.match(raw)
    if match is None:
        return None
    metadata = yaml.safe_load(match.group(1)) or {}
    code = str(metadata.get("code", "")).strip()
    if not code:
        return None
    relative_path = path.resolve().relative_to(docs_root.resolve()).as_posix()
    return ParsedModule(
        code=code,
        name=str(metadata.get("name", code)).strip(),
        domain=str(metadata.get("domain", "")).strip(),
        status=str(metadata.get("status", "")).strip(),
        body=raw[match.end() :].strip(),
        source_path=f"docs/{relative_path}",
    )


def _entity_ids_for_text(
    text: str, entity_aliases: Mapping[str, Sequence[str]]
) -> list[str]:
    lowered = text.casefold()
    matches = {
        entity_id
        for entity_id, aliases in entity_aliases.items()
        if any(alias.strip().casefold() in lowered for alias in aliases if alias.strip())
    }
    return sorted(matches)


def _section_chunks(module: ParsedModule) -> Iterable[ModuleChunk]:
    matches = list(_HEADING_RE.finditer(module.body))
    parent_heading = ""
    for index, match in enumerate(matches):
        level = len(match.group(1))
        heading = re.sub(r"\s+#+$", "", match.group(2)).strip()
        if level == 2:
            parent_heading = heading
            section = heading
        else:
            section = f"{parent_heading} > {heading}" if parent_heading else heading
        content_end = matches[index + 1].start() if index + 1 < len(matches) else len(
            module.body
        )
        content = module.body[match.end() : content_end].strip()
        if content:
            yield ModuleChunk(
                module_code=module.code,
                module_name=module.name,
                domain=module.domain,
                section=section,
                source_path=module.source_path,
                content=content,
                related_entity_ids=[],
            )


def build_chunks(
    docs_root: Path,
    entity_aliases: Mapping[str, Sequence[str]] | None = None,
) -> list[ModuleChunk]:
    """Build semantic heading chunks from complete handbook modules."""

    aliases = entity_aliases or {}
    chunks: list[ModuleChunk] = []
    for path in sorted(docs_root.glob("**/README.md")):
        module = parse_module(path, docs_root)
        if module is None or not module.is_complete:
            continue
        for chunk in _section_chunks(module):
            searchable_text = f"{chunk.section}\n{chunk.content}"
            chunks.append(
                ModuleChunk(
                    module_code=chunk.module_code,
                    module_name=chunk.module_name,
                    domain=chunk.domain,
                    section=chunk.section,
                    source_path=chunk.source_path,
                    content=chunk.content,
                    related_entity_ids=_entity_ids_for_text(
                        searchable_text, aliases
                    ),
                )
            )
    return chunks


class TfidfIndex:
    """Persisted TF-IDF index over semantic module chunks."""

    _FILENAME = "tfidf_index.joblib"
    _MANIFEST = "manifest.json"

    def __init__(
        self,
        chunks: Sequence[ModuleChunk],
        vectorizer: TfidfVectorizer,
        matrix: csr_matrix,
    ) -> None:
        self.chunks = list(chunks)
        self.vectorizer = vectorizer
        self.matrix = matrix

    @property
    def chunk_count(self) -> int:
        return len(self.chunks)

    @classmethod
    def build(cls, chunks: Sequence[ModuleChunk]) -> TfidfIndex:
        if not chunks:
            raise ValueError("cannot build an index without module chunks")
        vectorizer = TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            sublinear_tf=True,
            token_pattern=r"(?u)\b\w[\w&./-]*\b",
        )
        documents = [
            f"{chunk.module_code} {chunk.module_name} {chunk.section} {chunk.content}"
            for chunk in chunks
        ]
        matrix = vectorizer.fit_transform(documents).tocsr()
        return cls(chunks, vectorizer, matrix)

    def search(
        self,
        query: str,
        top_k: int,
        module_codes: set[str] | None = None,
    ) -> list[SearchHit]:
        if not query.strip() or top_k < 1:
            return []
        query_vector = self.vectorizer.transform([query])
        scores = (self.matrix @ query_vector.T).toarray().ravel()
        candidates = [
            index
            for index, chunk in enumerate(self.chunks)
            if module_codes is None or chunk.module_code in module_codes
        ]
        ranked = sorted(candidates, key=lambda index: scores[index], reverse=True)
        return [
            SearchHit(chunk=self.chunks[index], score=float(scores[index]))
            for index in ranked[:top_k]
            if scores[index] > 0
        ]

    def list_modules(self, q: str = "", limit: int = 50) -> ModuleListResponse:
        from app.schemas.chat import ModuleListResponse, ModuleSummary

        limit = max(1, min(int(limit), 200))
        needle = q.strip().casefold()
        by_code: dict[str, ModuleSummary] = {}
        for chunk in self.chunks:
            if chunk.module_code in by_code:
                continue
            summary = ModuleSummary(
                code=chunk.module_code,
                name=chunk.module_name,
                domain=chunk.domain,
                status="complete",
                source_path=chunk.source_path,
            )
            if needle and needle not in summary.code.casefold() and needle not in summary.name.casefold():
                continue
            by_code[chunk.module_code] = summary
        modules = sorted(by_code.values(), key=lambda m: m.code)[:limit]
        return ModuleListResponse(modules=modules, count=len(modules))

    def module_detail(self, code: str) -> ModuleDetailResponse | None:
        from app.schemas.chat import ModuleDetailResponse, ModuleSection

        normalized = code.strip()
        chunks = [c for c in self.chunks if c.module_code.casefold() == normalized.casefold()]
        if not chunks:
            return None
        first = chunks[0]
        sections: list[ModuleSection] = []
        seen: set[str] = set()
        for chunk in chunks:
            if chunk.section in seen:
                continue
            seen.add(chunk.section)
            sections.append(ModuleSection(section=chunk.section, source_path=chunk.source_path))
        return ModuleDetailResponse(
            code=first.module_code,
            name=first.module_name,
            domain=first.domain,
            status="complete",
            source_path=first.source_path,
            sections=sections,
        )

    def save(self, index_dir: Path) -> None:
        index_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(
            {
                "chunks": [asdict(chunk) for chunk in self.chunks],
                "vectorizer": self.vectorizer,
                "matrix": self.matrix,
            },
            index_dir / self._FILENAME,
        )
        (index_dir / self._MANIFEST).write_text(
            json.dumps({"chunk_count": self.chunk_count}, indent=2),
            encoding="utf-8",
        )

    @classmethod
    def load(cls, index_dir: Path) -> TfidfIndex:
        payload = joblib.load(index_dir / cls._FILENAME)
        chunks = [ModuleChunk(**item) for item in payload["chunks"]]
        return cls(chunks, payload["vectorizer"], payload["matrix"])
