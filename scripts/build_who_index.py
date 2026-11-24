"""Build the local WHO vector index for developer evaluation."""

from pathlib import Path
import sys

REPOSITORY_ROOT = Path(__file__).parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from backend.config.settings import Settings
from backend.retrieval.indexing import build_index


def main() -> None:
    settings = Settings.from_env()
    manifest_path = REPOSITORY_ROOT / "data" / "who" / "pdfs" / "manifest.json"
    count = build_index(
        manifest_path,
        REPOSITORY_ROOT / settings.vector_db_path,
        embedding_model=settings.embedding_model,
    )
    print(f"INDEXED_CHUNKS={count}")


if __name__ == "__main__":
    main()
