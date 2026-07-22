from pathlib import Path

from rag.core import TfidfIndex, build_chunks, parse_module


def _write_module(
    root: Path, code: str, status: str, body: str, name: str = "Module Test"
) -> Path:
    path = root / "01-domain" / f"{code}-module" / "README.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        f"---\ncode: {code}\nname: {name}\ndomain: Test\nstatus: {status}\n---\n"
        f"# {code} — {name}\n\n{body}",
        encoding="utf-8",
    )
    return path


def test_parse_module_reads_frontmatter_and_relative_source(tmp_path: Path) -> None:
    module_path = _write_module(
        tmp_path, "T01", "complete", "## Tổng quan\n\nNội dung."
    )

    module = parse_module(module_path, docs_root=tmp_path)

    assert module is not None
    assert module.code == "T01"
    assert module.name == "Module Test"
    assert module.source_path == "docs/01-domain/T01-module/README.md"


def test_build_chunks_excludes_pending_and_splits_markdown_headings(
    tmp_path: Path,
) -> None:
    _write_module(
        tmp_path,
        "T01",
        "complete",
        "## Khái niệm\n\nĐịnh nghĩa quan trọng.\n\n"
        "### Chi tiết\n\nNội dung chi tiết.\n\n"
        "## Áp dụng\n\nCách áp dụng thực tế.",
    )
    _write_module(tmp_path, "T02", "pending", "## Chưa xong\n\nPlaceholder.")

    chunks = build_chunks(tmp_path, entity_aliases={"FW-TEST": ["quan trọng"]})

    assert [chunk.section for chunk in chunks] == [
        "Khái niệm",
        "Khái niệm > Chi tiết",
        "Áp dụng",
    ]
    assert all(chunk.module_code == "T01" for chunk in chunks)
    assert chunks[0].related_entity_ids == ["FW-TEST"]


def test_tfidf_index_search_filters_modules_and_persists(tmp_path: Path) -> None:
    _write_module(
        tmp_path,
        "T01",
        "complete",
        "## Tồn kho\n\nMô hình số lượng đặt hàng kinh tế EOQ.",
        name="Quản trị tồn kho",
    )
    _write_module(
        tmp_path,
        "T02",
        "complete",
        "## Tuyển dụng\n\nQuy trình tuyển dụng nhân sự.",
        name="Nhân sự",
    )
    chunks = build_chunks(tmp_path)
    index = TfidfIndex.build(chunks)

    hits = index.search("số lượng đặt hàng EOQ", top_k=2)
    filtered_hits = index.search(
        "quy trình", top_k=2, module_codes={"T02"}
    )
    index.save(tmp_path / "index")
    restored = TfidfIndex.load(tmp_path / "index")

    assert hits[0].chunk.module_code == "T01"
    assert hits[0].score > 0
    assert [hit.chunk.module_code for hit in filtered_hits] == ["T02"]
    assert restored.chunk_count == 2
    assert restored.search("tuyển dụng", top_k=1)[0].chunk.module_code == "T02"


def test_list_modules_filters_and_limits(tmp_path: Path) -> None:
    _write_module(tmp_path, "HR01", "complete", "## A\n\nx", name="Tuyển dụng")
    _write_module(tmp_path, "HR02", "complete", "## B\n\ny", name="Tiền lương")
    index = TfidfIndex.build(list(build_chunks(tmp_path)))
    listing = index.list_modules(q="hr02", limit=10)
    assert listing.count == 1
    assert listing.modules[0].code == "HR02"
    assert listing.modules[0].status == "complete"


def test_module_detail_dedupes_sections(tmp_path: Path) -> None:
    _write_module(
        tmp_path,
        "HR02",
        "complete",
        "## Khung\n\na\n## Khung\n\nb\n## Lương\n\nc",
        name="Tiền lương",
    )
    index = TfidfIndex.build(list(build_chunks(tmp_path)))
    detail = index.module_detail("HR02")
    assert detail is not None
    sections = [s.section for s in detail.sections]
    assert sections.count("Khung") == 1
    assert "Lương" in sections
    assert index.module_detail("NOPE") is None
