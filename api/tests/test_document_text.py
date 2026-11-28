"""Reading uploaded documents: code keeps its indentation, prose is unchanged."""
import io

from docx import Document

from app.services.document_text import extract_text


def docx(lines: list[str]) -> bytes:
    doc = Document()
    for line in lines:
        doc.add_paragraph(line)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def test_word_code_keeps_indentation():
    lines = [
        "Can you explain the following python function",
        "def f(n):",
        "    if n == 0:",
        "        return 1",
        "    else:",
        "        return n * f(n - 1)",
        "print(f(4))",
    ]
    assert extract_text("notes.docx", docx(lines)).text == "\n".join(lines)


def test_prose_is_unchanged_and_blank_lines_dropped():
    data = docx(["Interview at Airbus.  ", "", "Tell me about yourself."])
    assert extract_text("notes.docx", data).text == "Interview at Airbus.\nTell me about yourself."


def test_plain_text_keeps_indentation():
    text = "SELECT *\n  FROM orders\n  WHERE id = 1\n"
    assert extract_text("q.txt", text.encode()).text == "SELECT *\n  FROM orders\n  WHERE id = 1"
