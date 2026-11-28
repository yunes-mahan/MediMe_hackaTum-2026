"""Code found by the extraction model: checked like form input, restored flag decided in code."""
from app.services.contribution_extract import FoundCode, FoundQuestion, _take_code

CODE = "def f(n):\n    if n == 0:\n        return 1"


def found(code: str, restored: bool) -> FoundQuestion:
    return FoundQuestion(
        text="Explain this function.", type="technical", asked_in_real_interview=True,
        code=FoundCode(language="python", text=code, indentation_restored=restored),
    )


def test_code_present_in_document_is_not_flagged_even_if_model_says_so():
    q = found(CODE, restored=True)
    _take_code(q, "Explain this function.\n" + CODE)
    assert q.code_snippet == CODE and q.code_language == "python"
    assert q.code_indentation_restored is False
    assert q.code is None  # moved into the fields


def test_reindented_code_is_flagged():
    q = found(CODE, restored=False)
    _take_code(q, "Explain this function.\ndef f(n):\nif n == 0:\nreturn 1")
    assert q.code_indentation_restored is True


def test_too_long_code_is_dropped_with_a_note():
    q = found("x = 1\n" * 200, restored=False)
    _take_code(q, "")
    assert q.code_snippet is None and "too long" in q.note
