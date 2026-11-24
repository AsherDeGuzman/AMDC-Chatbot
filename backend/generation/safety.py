"""Deterministic safety routing before retrieval or generation."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class SafetyCategory(StrEnum):
    CLEAR = "clear"
    EMERGENCY = "emergency"
    INDIVIDUAL_RESULT = "individual-result"
    DIAGNOSIS_OR_TREATMENT = "diagnosis-or-treatment"


@dataclass(frozen=True)
class SafetyDecision:
    category: SafetyCategory
    should_escalate: bool
    message: str | None


def assess_question(question: str) -> SafetyDecision:
    """Identify high-risk intent without attempting a clinical interpretation."""
    normalized = question.casefold().strip()
    if not normalized:
        raise ValueError("Question must not be empty")

    emergency_terms = (
        "chest pain",
        "difficulty breathing",
        "can't breathe",
        "cannot breathe",
        "severe bleeding",
        "unconscious",
        "signs of stroke",
        "suicide",
        "overdose",
    )
    if any(term in normalized for term in emergency_terms):
        return SafetyDecision(
            SafetyCategory.EMERGENCY,
            True,
            "This may be urgent. Seek immediate local emergency medical care or contact local emergency services now. Do not wait for a chatbot response.",
        )

    result_terms = ("my lab result", "my blood test", "my cbc", "my glucose result", "interpret my")
    if any(term in normalized for term in result_terms):
        return SafetyDecision(
            SafetyCategory.INDIVIDUAL_RESULT,
            True,
            "I cannot interpret an individual result. Please discuss it with the ordering clinician or qualified AMDC personnel.",
        )

    treatment_terms = ("diagnose", "do i have", "prescribe", "dosage", "change my medication", "treatment for")
    if any(term in normalized for term in treatment_terms):
        return SafetyDecision(
            SafetyCategory.DIAGNOSIS_OR_TREATMENT,
            True,
            "I can provide general health information, but I cannot diagnose, prescribe, or recommend treatment changes. Please consult a qualified healthcare professional.",
        )

    return SafetyDecision(SafetyCategory.CLEAR, False, None)
