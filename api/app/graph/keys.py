"""Id and duplicate-key rules shared by contributions and the future import script.

Both must produce the same shape, so the rules live here and nowhere else.
"""
from __future__ import annotations

import re
import unicodedata

_MAX_SLUG = 60


def normalize(text: str) -> str:
    """Duplicate-detection key: case-insensitive, whitespace-collapsed."""
    return " ".join(text.split()).casefold()


def skill_key(text: str) -> str:
    """Duplicate key for skills/technologies: also ignores spaces, '-', '.', '_'.

    "Azure Open AI" == "Azure OpenAI", "Node.js" == "NodeJS", while "C" != "C#"
    and "C++" stay distinct. Synonyms (k8s / Kubernetes) are not merged.
    """
    return re.sub(r"[\s\-._]+", "", text.casefold())


def slugify(text: str) -> str:
    """'Data Engineer (Munich)' -> 'data-engineer-munich'; 'Müller' -> 'muller'."""
    ascii_text = (
        unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")
    if not slug:
        raise ValueError(f"Cannot build an id from {text!r}")
    return slug[:_MAX_SLUG].rstrip("-")


def role_id(company_name: str, title: str) -> str:
    return f"{slugify(company_name)}-{slugify(title)}"


def project_id(role_id_: str, name: str) -> str:
    return f"{role_id_}-{slugify(name)}"


def interviewer_id(company_name: str, name: str) -> str:
    return f"{slugify(company_name)}-{slugify(name)}"
