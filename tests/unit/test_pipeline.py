import json
from pathlib import Path
from shutil import copyfile

from backend.ingestion.pipeline import ingest_pdf_manifest, load_manifest


def test_who_manifest_loads_all_staged_sources() -> None:
    repository_root = Path(__file__).parents[2]
    manifest_path = repository_root / "data" / "who" / "pdfs" / "manifest.json"

    entries = load_manifest(manifest_path)

    assert len(entries) == 66
    assert {entry["approval_status"] for entry in entries} == {"approved"}


def test_manifest_pipeline_produces_chunks_with_provenance(tmp_path) -> None:
    repository_root = Path(__file__).parents[2]
    manifest_path = repository_root / "data" / "who" / "pdfs" / "manifest.json"
    manifest_entries = list(load_manifest(manifest_path))
    representative_entry = manifest_entries[0]
    copyfile(
        manifest_path.parent / representative_entry["filename"],
        tmp_path / representative_entry["filename"],
    )
    representative_manifest = tmp_path / "manifest.json"
    representative_manifest.write_text(
        json.dumps([representative_entry]), encoding="utf-8"
    )

    chunks = ingest_pdf_manifest(representative_manifest, chunk_size=900, overlap=180)

    assert len(chunks) > 4
    assert all(chunk.metadata.source_type.value == "who" for chunk in chunks)
    assert all(chunk.metadata.source_id.startswith("who-") for chunk in chunks)
    assert {chunk.metadata.approval_status.value for chunk in chunks} == {"approved"}


def test_amdc_manifest_loads_and_chunks_website_pdf() -> None:
    repository_root = Path(__file__).parents[2]
    manifest_path = repository_root / "data" / "amdc" / "pdfs" / "manifest.json"

    entries = load_manifest(manifest_path)

    assert len(entries) == 1
    assert entries[0]["source_type"] == "amdc"
    assert entries[0]["approval_status"] == "approved"

    chunks = ingest_pdf_manifest(manifest_path, chunk_size=900, overlap=180)
    assert len(chunks) > 20
    assert all(chunk.metadata.source_type.value == "amdc" for chunk in chunks)
    assert any("Assumption Road" in chunk.text for chunk in chunks)
    assert any("La Trinidad" in chunk.text for chunk in chunks)
