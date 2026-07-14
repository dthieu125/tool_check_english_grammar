from offline_writing_assistant.services.grammar import (
    parse_languagetool_response,
    utf16_offset_to_index,
)


def test_utf16_offset_conversion_with_non_bmp_character() -> None:
    text = "😀 I has a apple."
    assert utf16_offset_to_index(text, 0) == 0
    assert utf16_offset_to_index(text, 2) == 1
    assert utf16_offset_to_index(text, 5) == 4


def test_parse_languagetool_response() -> None:
    text = "😀 I has a apple."
    payload = {
        "matches": [
            {
                "message": "Use 'have' with I.",
                "offset": 5,  # UTF-16 offset after emoji + " I "
                "length": 3,
                "replacements": [{"value": "have"}],
                "rule": {
                    "id": "SUBJECT_VERB_AGREEMENT",
                    "category": {"name": "Grammar"},
                },
            }
        ]
    }
    issues = parse_languagetool_response(text, payload)
    assert len(issues) == 1
    assert issues[0].start == 4
    assert issues[0].original == "has"
    assert issues[0].replacements == ["have"]
    assert issues[0].rule_id == "SUBJECT_VERB_AGREEMENT"


def test_parse_missing_optional_fields() -> None:
    issue = parse_languagetool_response("bad", {"matches": [{"offset": 0, "length": 3}]})[0]
    assert issue.original == "bad"
    assert issue.rule_id == "UNKNOWN"
    assert issue.replacements == []

