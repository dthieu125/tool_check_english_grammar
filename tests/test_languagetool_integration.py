import pytest

from offline_writing_assistant.paths import resource_dir
from offline_writing_assistant.services.grammar import GrammarService


@pytest.mark.integration
def test_bundled_languagetool_detects_grammar_and_stops() -> None:
    java = resource_dir() / "java" / "bin" / "java.exe"
    jar = resource_dir() / "languagetool" / "languagetool-server.jar"
    if not java.exists() or not jar.exists():
        pytest.skip("bundled LanguageTool runtime is not bootstrapped")
    service = GrammarService(timeout=20)
    try:
        issues = service.check("He go to a office every day.")
        rule_ids = {issue.rule_id for issue in issues}
        assert "HE_VERB_AGR" in rule_ids
        assert "EN_A_VS_AN" in rule_ids
        assert service.process is not None and service.process.poll() is None
    finally:
        service.stop()
    assert service.process is None
