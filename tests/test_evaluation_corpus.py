import json
from pathlib import Path


def test_evaluation_corpus_has_planned_size() -> None:
    path = Path(__file__).parents[1] / "evaluation" / "corpus.json"
    corpus = json.loads(path.read_text(encoding="utf-8"))
    errors = [sentence for group in corpus["error_groups"] for sentence in group["sentences"]]
    assert len(errors) == 100
    assert len(corpus["correct_sentences"]) == 25
    assert all(group["expected_category"] for group in corpus["error_groups"])

