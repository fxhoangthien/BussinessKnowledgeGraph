from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from app.config import get_settings  # noqa: E402
from rag.core import TfidfIndex, build_chunks  # noqa: E402


def load_entity_aliases(schema_dir: Path) -> dict[str, list[str]]:
    aliases: dict[str, list[str]] = {}
    registry_dir = schema_dir / "entities"
    for path in sorted(registry_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        for entity in payload:
            entity_id = str(entity["id"])
            aliases[entity_id] = [
                str(entity.get("label", "")),
                *[str(alias) for alias in entity.get("aliases", [])],
            ]
    return aliases


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Business OS TF-IDF index.")
    parser.add_argument(
        "--reset", action="store_true", help="Remove an existing index first."
    )
    args = parser.parse_args()
    settings = get_settings()

    if args.reset and settings.index_dir.exists():
        shutil.rmtree(settings.index_dir)

    chunks = build_chunks(
        settings.docs_dir,
        entity_aliases=load_entity_aliases(settings.schema_dir),
    )
    if not chunks:
        print("ERROR: no complete module chunks were found.", file=sys.stderr)
        return 1

    index = TfidfIndex.build(chunks)
    index.save(settings.index_dir)
    module_count = len({chunk.module_code for chunk in chunks})
    print(
        f"Built TF-IDF index: {index.chunk_count} chunks "
        f"from {module_count} complete modules at {settings.index_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
