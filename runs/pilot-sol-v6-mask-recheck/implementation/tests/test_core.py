import json

import httpx
import pytest
from pydantic import ValidationError

from analogy.core import BudgetExceeded, Config, InvalidOutput, ModelClient, ROOT, Taxonomy, lexical_hits, normalize, read_json, similarity
from analogy.library import consensus, mask_surface
from analogy.models import Brief, Guesses


def test_taxonomy_and_symmetric_neighbors():
    taxonomy = Taxonomy()
    assert taxonomy.distance("plant.flower", "plant.seed") == 0
    assert taxonomy.distance("plant.flower", "food.snack") == 1
    assert taxonomy.distance("food.snack", "plant.flower") == 1
    assert taxonomy.distance("plant.flower", "machine.gear") == 2
    with pytest.raises(ValueError):
        taxonomy.distance("unknown", "food")


def test_normalization_and_surface_words():
    assert normalize("ＡＢＣ，种 子") == "abc种子"
    assert lexical_hits("一朵蒲公英", ["蒲公英", "风"]) == ["蒲公英"]
    assert similarity("冰糖葫芦", "冰糖葫芦") == pytest.approx(1)
    assert similarity("机械齿轮", "蒲公英") == 0


def test_consensus_counts_distinct_samples_not_duplicate_relations():
    relation = {"relation_type": "part_whole", "channel": "area", "target_attribute": "占比"}
    selected, agreement = consensus([{"relations": [relation, relation]}, {"relations": []}], 2, 2)
    assert selected == []
    assert agreement == 0
    selected, agreement = consensus([{"relations": [relation]}, {"relations": [relation]}], 2, 3)
    assert len(selected) == 1
    assert agreement == pytest.approx(2 / 3)


def test_surface_masking_does_not_expose_original_objects_to_abstractor():
    masked = mask_surface({"target": "剩余时间", "source_surface": ["沙漏", "沙子"],
                           "relations": [{"source_property": "沙漏中沙子总量不变", "target_attribute": "剩余时间",
                                          "relation_type": "conserved_transfer", "channel": "count"}]})
    assert "沙漏" not in json.dumps(masked, ensure_ascii=False)
    assert "沙子" not in json.dumps(masked, ensure_ascii=False)
    assert masked["relations"][0]["relation_type"] == "conserved_transfer"


def test_brief_rejects_reversed_range():
    brief = read_json(ROOT / "examples/brief-remaining-time.json")
    brief["value_range"]["max"] = -1
    with pytest.raises(ValidationError):
        Brief.model_validate(brief)


def test_model_cache_budget_and_schema_retry(tmp_path, monkeypatch):
    config = Config()
    config.data["llm"].update(max_retries=1, max_calls=2)
    replies = ["not json", '{"guesses":["甲","乙","丙","丁","戊"]}']
    requests = []

    def handle(request):
        requests.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": replies.pop(0)}}]})

    monkeypatch.setattr("analogy.core.time.sleep", lambda amount: None)
    client = ModelClient(config, tmp_path, httpx.MockTransport(handle))
    client.cache = tmp_path / "cache"
    result = client.complete("guess", {"abstract_description": "test"}, Guesses)
    assert len(result.guesses) == 5
    assert client.calls == 2
    assert len(requests[1]["messages"]) == 3
    assert client.complete("guess", {"abstract_description": "test"}, Guesses) == result
    assert client.calls == 2
    with pytest.raises(BudgetExceeded):
        client.complete("guess", {"abstract_description": "different"}, Guesses)
    assert all("Authorization" not in line for line in (tmp_path / "calls.jsonl").read_text().splitlines())


def test_model_auth_failure_does_not_become_fake_result(tmp_path):
    client = ModelClient(Config(), tmp_path, httpx.MockTransport(lambda request: httpx.Response(401)))
    client.cache = tmp_path / "cache"
    with pytest.raises(InvalidOutput, match="rejected"):
        client.complete("guess", {"abstract_description": "test-auth"}, Guesses)
