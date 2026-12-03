"""Index or update the approved AMDC PDF manifest into the existing Chroma vector DB."""

from __future__ import annotations

from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from backend.config.settings import Settings
from backend.retrieval.indexing import build_index_incremental


def main() -> None:
    settings = Settings.from_env()
    count = 0
    for amdc_manifest in (
        REPOSITORY_ROOT / "data" / "amdc" / "pdfs" / "manifest.json",
        REPOSITORY_ROOT / "amdc-website-pdfs" / "manifest.json",
    ):
        if amdc_manifest.is_file():
            count += build_index_incremental(
                amdc_manifest,
                REPOSITORY_ROOT / settings.vector_db_path,
                embedding_model=settings.embedding_model,
            )
    print(f"INDEXED_AMDC_CHUNKS={count}")


if __name__ == "__main__":
    main()
