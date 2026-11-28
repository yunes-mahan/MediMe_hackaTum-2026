"""Code snippets on questions: kept verbatim, within limits, with a language."""
import pytest
from pydantic import ValidationError

from app.schemas.contribute import CODE_MAX_CHARS, CODE_MAX_LINES, QuestionDraft

FACTORIAL = "def f(n):\n    if n == 0:\n        return 1\n    else:\n        return n * f(n - 1)\n\nprint(f(4))"


def draft(**kw) -> QuestionDraft:
    return QuestionDraft(text="Can you explain the following function?", type="technical", **kw)


def test_code_is_kept_verbatim():
    q = draft(code_snippet=FACTORIAL, code_language="python")
    assert q.code_snippet == FACTORIAL  # indentation and the blank line inside survive


def test_line_endings_trailing_spaces_and_blank_edges_are_normalised():
    q = draft(code_snippet="\n\r\ndef f():   \r\n    return 1\r\n\n", code_language="python")
    assert q.code_snippet == "def f():\n    return 1"


def test_tabs_are_kept():
    q = draft(code_snippet="if x:\n\treturn 1", code_language="python")
    assert q.code_snippet == "if x:\n\treturn 1"


def test_too_long_is_rejected():
    with pytest.raises(ValidationError, match=f"{CODE_MAX_CHARS} characters"):
        draft(code_snippet="x" * (CODE_MAX_CHARS + 1), code_language="python")


def test_too_many_lines_is_rejected():
    with pytest.raises(ValidationError, match=f"{CODE_MAX_LINES} lines"):
        draft(code_snippet="\n".join(["x = 1"] * (CODE_MAX_LINES + 1)), code_language="python")


def test_unknown_language_is_rejected():
    with pytest.raises(ValidationError):
        draft(code_snippet="SELECT 1", code_language="cobol")


def test_code_and_language_must_be_set_together():
    with pytest.raises(ValidationError, match="set together"):
        draft(code_snippet="SELECT 1")
    with pytest.raises(ValidationError, match="set together"):
        draft(code_language="sql")


def test_blank_code_counts_as_no_code():
    with pytest.raises(ValidationError, match="set together"):
        draft(code_snippet="   \n  ", code_language="python")
    assert draft().code_snippet is None


def test_fingerprint_includes_code():
    from app.services.embeddings import question_text_for_embedding as fp

    same_words = "Explain the following function."
    assert fp(same_words, code="def f(): return 1") != fp(same_words, code="def g(): return 2")
    assert fp(same_words) == same_words  # no image, no code: just the text
    assert fp(same_words, "A line chart", "x = 1") == f"{same_words}\nImage: A line chart\nCode:\nx = 1"


def test_check_input_needs_one_code_per_text():
    from app.schemas.contribute import QuestionsCheckIn

    QuestionsCheckIn(role_id="r", texts=["Explain this function."], codes=["def f(): pass"])
    with pytest.raises(ValidationError, match="one entry per text"):
        QuestionsCheckIn(role_id="r", texts=["Explain this function."], codes=[])
