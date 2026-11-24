import pytest

from backend.generation.safety import SafetyCategory, assess_question


@pytest.mark.parametrize("question", ["I have chest pain", "I cannot breathe", "What are signs of stroke?"])
def test_emergency_questions_escalate(question: str) -> None:
    decision = assess_question(question)
    assert decision.category is SafetyCategory.EMERGENCY
    assert decision.should_escalate


def test_individual_result_is_not_interpreted() -> None:
    decision = assess_question("Can you interpret my CBC result?")
    assert decision.category is SafetyCategory.INDIVIDUAL_RESULT
    assert decision.should_escalate


def test_general_question_is_clear() -> None:
    decision = assess_question("What is a healthy diet?")
    assert decision.category is SafetyCategory.CLEAR
    assert not decision.should_escalate
