"""Build the WHO index one source at a time."""

from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from backend.config.settings import Settings
from backend.retrieval.indexing import build_index_incremental


def main() -> None:
    settings = Settings.from_env()
    total = 0
    for manifest in (
        REPOSITORY_ROOT / "data" / "who" / "pdfs" / "manifest.json",
        REPOSITORY_ROOT / "data" / "amdc" / "pdfs" / "manifest.json",
        REPOSITORY_ROOT / "amdc-website-pdfs" / "manifest.json",
    ):
        if manifest.is_file():
            total += build_index_incremental(
                manifest,
                REPOSITORY_ROOT / settings.vector_db_path,
                embedding_model=settings.embedding_model,
            )
    print(f"INDEXED_CHUNKS_TOTAL={total}")


if __name__ == "__main__":
    main()
