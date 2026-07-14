import pytest

from offline_writing_assistant.domain import RewriteRequest, apply_replacements, word_count


def test_apply_replacements_uses_original_offsets() -> None:
    text = "I has a apple."
    result = apply_replacements(text, [(2, 3, "have"), (6, 1, "an")])
    assert result == "I have an apple."


def test_apply_replacements_handles_unicode() -> None:
    assert apply_replacements("😀 I has", [(4, 3, "have")]) == "😀 I have"


def test_apply_replacements_rejects_overlap_and_bad_offsets() -> None:
    with pytest.raises(ValueError, match="overlap"):
        apply_replacements("abcdef", [(1, 3, "x"), (2, 2, "y")])
    with pytest.raises(ValueError, match="outside"):
        apply_replacements("abc", [(3, 1, "x")])


def test_rewrite_request_validation() -> None:
    with pytest.raises(ValueError):
        RewriteRequest(text=" ", mode="natural")
    with pytest.raises(ValueError):
        RewriteRequest(text="hello", mode="natural", variant_count=6)


def test_word_count() -> None:
    assert word_count("one\n two   three") == 3

