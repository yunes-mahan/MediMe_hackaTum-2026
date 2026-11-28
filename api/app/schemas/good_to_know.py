"""Good to know: shared knowledge about a company or role that is not a question."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class GoodToKnowItem(BaseModel):
    id: str
    text: str
    kind: Literal["values", "format", "preparation"]
    times_reported: int
    scope: Literal["company", "role"]
