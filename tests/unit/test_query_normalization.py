import pytest

from backend.retrieval.query_normalization import (
    extract_content_terms_query,
    normalize_retrieval_query,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("i have diabetes", "diabetes"),
        ("I've been diagnosed with hypertension", "hypertension"),
        ("I have a headache", "headache"),
        ("hi, i have hepatitis b", "hepatitis b"),
        ("my child has pneumonia", "pneumonia"),
        ("can you tell me about malaria?", "malaria"),
        ("may diabetes ako", "diabetes"),
        ("meron akong asthma", "asthma"),
        ("what is diabetes", "what is diabetes"),
        ("my blood pressure is high", "hypertension high blood pressure"),
        ("i feel depressed", "depression depressive disorder mental health"),
        ("i am feeling anxious", "anxiety disorder mental health"),
        ("how much sugar can i eat per day?", "how much free sugars intake can i eat per day"),
        ("how much exercise do i need?", "how much physical activity exercise do i need"),
        ("high bp", "hypertension high blood pressure"),
        ("what is rsv?", "what is respiratory syncytial virus RSV"),
        ("may ubo ako", "cough difficult breathing acute respiratory infection"),
        ("may lagnat anak ko", "fever child"),
        ("masakit ulo ko", "headache"),
        ("ano ang alta presyon?", "hypertension high blood pressure"),
        ("my stomach hurts man", "abdominal pain gastroenteritis gastritis"),
        ("dude my stomach hurts so bad", "abdominal pain gastroenteritis gastritis"),
        ("I have a stomach ache", "abdominal pain gastroenteritis gastritis"),
        ("my throat hurts", "sore throat pharyngitis tonsillitis"),
        ("my head hurts so bad", "headache"),
        ("I have diarrhea", "diarrhoea acute watery dehydration"),
        ("I have the flu", "influenza seasonal acute respiratory infection"),
        ("my back hurts", "low back pain"),
        ("my eyes are red and itchy", "conjunctivitis red eye infection"),
        ("I'm constipated", "constipation abdominal pain"),
        ("masakit ang tiyan ko", "abdominal pain gastroenteritis gastritis"),
        ("may sipon ako", "common cold runny nose upper respiratory tract infection"),
        ("masakit lalamunan ko", "sore throat pharyngitis tonsillitis"),
        ("nahihilo ako", "dizziness vertigo dehydration anaemia"),
        ("nasusuka ako", "nausea vomiting gastroenteritis"),
    ],
)
def test_normalize_retrieval_query_strips_conversational_wrappers(raw: str, expected: str) -> None:
    assert normalize_retrieval_query(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "how much is a diabetes test at amdc?",
        "What is the price of a CBC test at AMDC?",
        "what are your clinic hours?",
        "where is amdc located?",
        "i have a question about billing",
    ],
)
def test_logistics_queries_are_not_stripped(raw: str) -> None:
    assert normalize_retrieval_query(raw) == raw
    assert extract_content_terms_query(raw) == ""


def test_extract_content_terms_query_handles_longer_conversational_sentences() -> None:
    assert (
        extract_content_terms_query("recently i found out i have diabetes and im worried")
        == "diabetes"
    )
