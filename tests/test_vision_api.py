import json

import httpx
import pytest
from PIL import Image
from pydantic import BaseModel

from chartmeta.image_api import ImageAPIError
from chartmeta.mini import compare_values, retrieve
from chartmeta.vision_api import VisionJSONClient
from chartmeta.schemas import ScreenOutput


CONFIG = {"base_url": "https://provider.test/v1", "endpoint": "/chat/completions", "model": "gpt-6.1-sol", "timeout_s": 5}


class Answer(BaseModel):
    description: str


def test_vision_request_and_resume_without_network(tmp_path):
    calls = []
    image = tmp_path / "input.png"
    Image.new("RGB", (24, 24), "red").save(image)

    def handler(request):
        calls.append(request)
        body = json.loads(request.content)
        assert body["model"] == "gpt-6.1-sol"
        assert body["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
        return httpx.Response(200, json={"model": "returned-model", "choices": [{"message": {"content": '{"description":"red image"}'}}]})

    client = VisionJSONClient(CONFIG, "private-key", tmp_path / "calls", httpx.MockTransport(handler))
    assert client.complete("observe", "Describe it", Answer, [image]) == {"description": "red image"}
    assert client.complete("observe", "Describe it", Answer, [image]) == {"description": "red image"}
    assert len(calls) == 1
    Image.new("RGB", (24, 24), "blue").save(image)
    with pytest.raises(ImageAPIError, match="vision_request_changed"):
        client.complete("observe", "Describe it", Answer, [image])
    assert len(calls) == 1


@pytest.mark.parametrize("status,answer", [(400, {}), (200, {"choices": [{"message": {"content": "not JSON"}}]})])
def test_failed_vision_is_not_retried(tmp_path, status, answer):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, json=answer)

    client = VisionJSONClient(CONFIG, "private-key", tmp_path, httpx.MockTransport(handler))
    with pytest.raises(ImageAPIError):
        client.complete("observe", "Describe it", Answer)
    with pytest.raises(ImageAPIError, match="vision_previous_attempt"):
        client.complete("observe", "Describe it", Answer)
    assert len(calls) == 1


def test_vision_response_cannot_persist_api_key(tmp_path):
    key = "never-persist-this-key"
    body = {"choices": [{"message": {"content": json.dumps({"description": key})}}]}
    client = VisionJSONClient(CONFIG, key, tmp_path, httpx.MockTransport(lambda request: httpx.Response(200, json=body)))
    assert client.complete("observe", "Describe it", Answer)["description"] == "[REDACTED]"
    assert key not in (tmp_path / "observe.json").read_text()


def test_http_200_with_error_payload_is_not_marked_successful(tmp_path):
    key = "never-persist-this-key"
    client = VisionJSONClient(CONFIG, key, tmp_path, httpx.MockTransport(
        lambda request: httpx.Response(200, json={"error": {"message": "failed " + key}})))
    with pytest.raises(ImageAPIError, match="vision_invalid_response"):
        client.complete("observe", "Describe it", Answer)
    record = json.loads((tmp_path / "observe.json").read_text())
    assert record["state"] == "outcome_uncertain" and record["http_status"] == 200
    assert key not in json.dumps(record) and record["response_keys"] == ["error"]


def test_part_to_whole_reference_is_excluded_for_intensities():
    cards = [{"card_id": "pie", "source_chart": "pie", "data_relations": ["comparison", "composition"],
              "visual_channel": "area", "rendering_routes": ["fusion"]},
             {"card_id": "length", "source_chart": "bar", "data_relations": ["comparison"],
              "visual_channel": "length", "rendering_routes": ["replacement"]}]
    ranking = retrieve(cards, "replacement")
    assert ranking[0]["card_id"] == "length" and ranking[0]["eligible"]
    assert not next(item for item in ranking if item["card_id"] == "pie")["eligible"]


def test_unreadable_labels_are_not_counted_as_correct():
    result = compare_values([{"label": "1950年", "value": None}, {"label": "2019", "value": 460}],
                            {"labels": ["1950", "2019"], "values": [2, 460]})
    assert result["missing"] == ["1950"] and result["labels_within_5_percent"] == 1
    assert not result["all_labels_within_5_percent"]


@pytest.mark.parametrize("indices", [[1, 2, 3], [0, 0, 1]])
def test_candidate_screen_rejects_shifted_or_duplicate_indices(indices):
    body = {"screens": [{"candidate_index": index, "constraints_ok": True, "constraint_notes": "",
                          "reader_read": "", "misread_risk": "low", "cliche": False, "score": 3} for index in indices]}
    with pytest.raises(ValueError):
        ScreenOutput.model_validate(body)


def test_strip_fence_accepts_markdown_wrapped_json():
    from chartmeta.vision_api import strip_fence
    assert strip_fence('```json\n{"description": "x"}\n```') == '{"description": "x"}'
    assert strip_fence('{"description": "x"}') == '{"description": "x"}'
