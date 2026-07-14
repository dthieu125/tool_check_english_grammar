from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Literal

RewriteMode = Literal["natural", "formal", "professional", "friendly"]
Dialect = Literal["en-US", "en-GB"]


@dataclass(frozen=True, slots=True)
class GrammarIssue:
    id: str
    start: int
    length: int
    original: str
    replacements: list[str]
    rule_id: str
    category: str
    message: str
    explanation_vi: str | None = None

    def with_explanation(self, explanation: str) -> GrammarIssue:
        return replace(self, explanation_vi=explanation)


@dataclass(frozen=True, slots=True)
class RewriteRequest:
    text: str
    mode: RewriteMode
    variant_count: int = 3
    dialect: Dialect = "en-US"

    def __post_init__(self) -> None:
        if not 1 <= self.variant_count <= 5:
            raise ValueError("variant_count must be between 1 and 5")
        if not self.text.strip():
            raise ValueError("text must not be blank")


@dataclass(frozen=True, slots=True)
class RewriteVariant:
    text: str
    mode: RewriteMode


@dataclass(slots=True)
class AppSettings:
    dialect: Dialect = "en-US"
    variant_count: int = 3
    backend: Literal["auto", "cuda", "cpu"] = "auto"
    model_dir: str = ""
    ignored_rule_ids: list[str] = field(default_factory=list)


def apply_replacements(text: str, edits: list[tuple[int, int, str]]) -> str:
    """Apply non-overlapping (start, length, replacement) edits safely.

    Edits are applied from right to left so earlier offsets remain valid.
    """
    ordered = sorted(edits, key=lambda item: item[0], reverse=True)
    previous_start = len(text) + 1
    for start, length, replacement in ordered:
        if start < 0 or length < 0 or start + length > len(text):
            raise ValueError("replacement offset is outside the text")
        if start + length > previous_start:
            raise ValueError("replacement ranges overlap")
        text = text[:start] + replacement + text[start + length :]
        previous_start = start
    return text


def word_count(text: str) -> int:
    return len(text.split())
