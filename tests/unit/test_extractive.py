from datetime import date

from backend.generation.extractive import ExtractiveGroundedGenerator
from backend.generation.text_cleanup import clean_pdf_text
from backend.ingestion.metadata import ApprovalStatus, SourceMetadata, SourceType
from backend.retrieval.vector_store import RetrievedChunk


def _sample_chunk(text: str | None = None) -> RetrievedChunk:
    metadata = SourceMetadata(
        source_id="who-sugars-2015",
        source_type=SourceType.WHO,
        title="Guideline: sugars intake for adults and children",
        publisher_or_owner="World Health Organization",
        source_uri="https://iris.who.int/handle/10665/149782",
        page_or_section="Page 4",
        published_date=date(2015, 1, 1),
        effective_date=None,
        reviewed_date=date(2026, 11, 24),
        version="1.0",
        approval_status=ApprovalStatus.APPROVED,
        language="en",
        topic="sugars-and-nutrition",
    )
    return RetrievedChunk(
        chunk_id="who-sugars-2015-p4-c0",
        text=text
        or (
            "WHO recommends reducing the intake of free sugars to less than 10% of total energy intake. "
            "A further reduction to below 5% of total energy intake would provide additional health benefits."
        ),
        distance=0.18,
        metadata=metadata,
    )


def test_extractive_generator_returns_grounded_citations() -> None:
    generator = ExtractiveGroundedGenerator()
    result = generator.generate("What is the recommended free sugars intake?", (_sample_chunk(),))
    assert "[S1]" in result.text
    assert "free sugars" in result.text.lower()
    assert len(result.citations) == 1
    assert result.citations[0].page_or_section == "Page 4"
    assert result.generation_mode == "extractive"


def test_extractive_generator_adds_unvalidated_translation_notice_for_ilocano() -> None:
    generator = ExtractiveGroundedGenerator()
    result = generator.generate(
        "What is the recommended free sugars intake?",
        (_sample_chunk(),),
        language="ilo",
    )
    assert "Ilocano" in result.text
    assert "AMDC" in result.text
    assert "[S1]" in result.text


def test_clean_pdf_text_strips_superscripts_while_preserving_clinical_numbers() -> None:
    raw = (
        "Studies have been conducted.60,217,334,429,485 "
        "Reducing intake below 10% and 5% of t otal energy lowers risk (strong recommendation1). "
        "CO2 levels in 2008 were measured."
    )
    cleaned = clean_pdf_text(raw)
    assert "60,217" not in cleaned
    assert "recommendation1" not in cleaned
    assert "10%" in cleaned
    assert "5%" in cleaned
    assert "total" in cleaned
    assert "CO2" in cleaned
    assert "2008" in cleaned


def test_extractive_generator_drops_cutoff_boundary_fragments() -> None:
    messy_chunk = _sample_chunk(
        "e and hand hygiene Th e impact of improved hand hygiene has been shown in multiple trials. "
        "Improved hand hygiene practices reduce the risk of healthcare-associated infections. "
        "This makes direct comparison across hospitals diffic"
    )
    generator = ExtractiveGroundedGenerator()
    result = generator.generate("impact of improved hand hygiene", (messy_chunk,))
    assert "e and hand hygiene" not in result.text
    assert "diffic" not in result.text
    assert "Improved hand hygiene practices reduce" in result.text


def test_extractive_generator_strips_who_running_headers_and_hyphens() -> None:
    chunk = _sample_chunk(
        "WHO| Guideline Sugars intake for adults and children 4 Remarks Recommendations • "
        "WHO recom- mends a reduced intake of free sugars throughout the lifecourse (strong recommendation). "
        "In both adults and children, WHO recommends reducing the intake of free sugars to less than 10% of total energy intake."
    )
    generator = ExtractiveGroundedGenerator()
    result = generator.generate("What are the WHO recommendations on daily sugar intake?", (chunk,))
    assert "WHO|" not in result.text
    assert "recom- mends" not in result.text
    assert "WHO recommends a reduced intake of free sugars" in result.text
    assert "less than 10%" in result.text


def test_definition_query_returns_direct_clean_prose_without_pdf_headers() -> None:
    chunk = _sample_chunk(
        "Introduction Definition of diabetes Diabetes mellitus, commonly known as diabetes, "
        "is a group of metabolic disorders characterized by the presence of hyperglycaemia in the absence of treatment. "
        "People with diabetes are also at increased risk of other diseases, including cataracts and erectile dysfunction. "
        "Epidemiology and global burden of diabetes Diabetes is found in every population in the world."
    )
    generator = ExtractiveGroundedGenerator()
    result = generator.generate("what is diabetes", (chunk,))
    assert "Introduction Definition of diabetes" not in result.text
    assert "erectile dysfunction" not in result.text
    assert "found in every population" not in result.text
    assert result.text.startswith("Diabetes mellitus, commonly known as diabetes")
    assert not result.text.startswith("• ")
    assert "[S1]" in result.text


def test_clean_pdf_text_repairs_ligature_splits_and_strips_reference_parens() -> None:
    raw = (
        "Asthma is a chronic infl ammatory disorder of the airways, associated with variable "
        "airfl ow obstruction (50). See details (Table 30, p. 180)."
    )
    cleaned = clean_pdf_text(raw)
    assert "inflammatory" in cleaned
    assert "airflow" in cleaned
    assert "(50)" not in cleaned
    assert "Table 30" not in cleaned


def test_multi_fact_query_formats_with_lead_paragraph_and_section_bullets() -> None:
    chunk = _sample_chunk(
        "According to AMDC FAQs, the tests that require fasting are Lipid Profile (cholesterol, HDL, LDL, and triglycerides), "
        "Glucose or Fasting Blood Sugar (FBS), and Whole Abdomen Ultrasound. "
        "Certain blood tests require 8–10 hours of overnight fasting. "
        "All other tests not mentioned above do not require fasting."
    )
    generator = ExtractiveGroundedGenerator()
    result = generator.generate("What tests require fasting at AMDC?", (chunk,))
    assert "**Fasting details:**" in result.text
    assert "\n• " in result.text
    assert not result.text.startswith("• ")
    assert "Lipid Profile" in result.text


def test_extractive_generator_rejects_broken_differential_diagnosis_table_rows() -> None:
    chunk = _sample_chunk(
        "463 6.20 HEADACHE Diagnosis In favour Common causes Migraine (p. "
        "Headache is commonly caused by tension, migraine, or viral illness including acute sinusitis."
    )
    generator = ExtractiveGroundedGenerator()
    result = generator.generate("what causes headache", (chunk,))
    assert "Diagnosis In favour" not in result.text
    assert "(p." not in result.text
    assert "Headache is commonly caused by" in result.text
