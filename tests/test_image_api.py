import base64
import io
import json

import httpx
import pytest
from PIL import Image

from chartmeta.image_api import ImageAPIError, credential, generate_one, public_preflight


CONFIG = {"base_url": "https://provider.test/v1", "endpoint": "/images/generations",
          "model": "codex/gpt-image-2", "size": "32x32", "api_key_env": "INFERERA_API_KEY",
          "api_key_file": ".secrets/inferera-api-key"}
JOB = {"job_id": "b-plastic-overlay-s1", "prompt": "Quiet sky above a field. No text."}
KEY = "test-secret-never-log"


def png_bytes():
    output = io.BytesIO()
    Image.new("RGB", (32, 32), "lightblue").save(output, format="PNG")
    return output.getvalue()


def test_credential_environment_and_local_file(tmp_path, monkeypatch):
    monkeypatch.delenv("INFERERA_API_KEY", raising=False)
    with pytest.raises(ImageAPIError, match="missing_credential"):
        credential(CONFIG, tmp_path)
    monkeypatch.setenv("INFERERA_API_KEY", "{" * 2 + "TEST_PLACEHOLDER" + "}" * 2)
    with pytest.raises(ImageAPIError, match="missing_credential"):
        credential(CONFIG, tmp_path)
    monkeypatch.delenv("INFERERA_API_KEY")
    directory = tmp_path / ".secrets"
    directory.mkdir()
    (directory / "inferera-api-key").write_text(KEY)
    assert credential(CONFIG, tmp_path) == KEY
    monkeypatch.setenv("INFERERA_API_KEY", "environment-wins")
    assert credential(CONFIG, tmp_path) == "environment-wins"


def test_exact_alias_payload_metadata_and_reuse(tmp_path):
    requests = []

    def handler(request):
        requests.append(request)
        assert str(request.url) == "https://provider.test/v1/images/generations"
        assert request.headers["authorization"] == "Bearer " + KEY
        assert json.loads(request.content) == {"model": "codex/gpt-image-2", "prompt": JOB["prompt"], "size": "32x32", "n": 1}
        return httpx.Response(200, headers={"x-request-id": "request-test"}, json={
            "model": "provider-returned-model", "data": [{"b64_json": base64.b64encode(png_bytes()).decode()}],
            "usage": {"total_tokens": 42, "unexpected_text": KEY}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, httpx.Client() as download:
        result = generate_one(CONFIG, JOB, tmp_path, KEY, client, download)
        assert result["state"] == "generated" and result["dimensions_match_request"]
        assert result["returned_model"] == "provider-returned-model"
        assert result["provider_request_id"] == "request-test"
        assert result["usage"] == {"total_tokens": 42}
        assert generate_one(CONFIG, JOB, tmp_path, KEY, client, download) == result
    assert len(requests) == 1
    assert (tmp_path / "original.bin").read_bytes() == png_bytes()
    assert KEY not in (tmp_path / "request.json").read_text()


def test_url_download_has_no_authentication(tmp_path):
    def handler(request):
        return httpx.Response(200, json={"data": [{"url": "https://images.test/art.png?signature=private"}]})

    def download(request):
        assert "authorization" not in request.headers
        assert request.url.host == "images.test"
        return httpx.Response(200, content=png_bytes())

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, \
            httpx.Client(transport=httpx.MockTransport(download)) as downloader:
        record = generate_one(CONFIG, JOB, tmp_path, KEY, client, downloader)
    assert record["state"] == "generated" and record["returned_model"] is None
    assert "signature" not in (tmp_path / "request.json").read_text()


@pytest.mark.parametrize("status", [401, 404, 429, 500])
def test_http_errors_are_sanitized_and_not_retried(tmp_path, status):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(status, json={"error": {"message": KEY}})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, httpx.Client() as downloader:
        with pytest.raises(ImageAPIError, match=f"http_{status}"):
            generate_one(CONFIG, JOB, tmp_path, KEY, client, downloader)
        with pytest.raises(ImageAPIError, match="previous_attempt_exists"):
            generate_one(CONFIG, JOB, tmp_path, KEY, client, downloader)
    assert len(calls) == 1
    assert KEY not in (tmp_path / "request.json").read_text()


def test_timeout_is_not_automatically_retried(tmp_path):
    def handler(request):
        raise httpx.ReadTimeout("contains " + KEY, request=request)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, httpx.Client() as downloader:
        with pytest.raises(ImageAPIError, match="transport_or_response_failure"):
            generate_one(CONFIG, JOB, tmp_path, KEY, client, downloader)
        with pytest.raises(ImageAPIError, match="previous_attempt_exists"):
            generate_one(CONFIG, JOB, tmp_path, KEY, client, downloader)
    record = (tmp_path / "request.json").read_text()
    assert KEY not in record and json.loads(record)["state"] == "outcome_uncertain"


@pytest.mark.parametrize("item", [{"b64_json": "not-base64"}, {"b64_json": "aW52YWxpZA=="}, {"url": "http://images.test/a.png"}])
def test_invalid_image_is_not_accepted(tmp_path, item):
    with httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"data": [item]}))) as client, \
            httpx.Client() as downloader:
        with pytest.raises(ImageAPIError):
            generate_one(CONFIG, JOB, tmp_path, KEY, client, downloader)
    assert json.loads((tmp_path / "request.json").read_text())["state"] != "generated"


@pytest.mark.parametrize("changed", ["prompt", "model", "image"])
def test_changed_request_or_corrupted_image_prevents_duplicate_billing(tmp_path, changed):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client, httpx.Client() as downloader:
        generate_one(CONFIG, JOB, tmp_path, KEY, client, downloader)
        config, job = dict(CONFIG), dict(JOB)
        if changed == "prompt":
            job["prompt"] += " New instruction."
        elif changed == "model":
            config["model"] = "another-model"
        else:
            (tmp_path / "raw.png").write_bytes(b"corrupted")
        with pytest.raises(ImageAPIError):
            generate_one(config, job, tmp_path, KEY, client, downloader)
    assert len(calls) == 1


def test_public_preflight_is_not_an_authenticated_generation():
    def handler(request):
        assert request.method == "GET" and "authorization" not in request.headers
        return httpx.Response(200, json={"data": [{"id": "another-model"}]})

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        result = public_preflight(CONFIG, client)
    assert result["exact_model_listed"] is False and result["authenticated"] is False


def test_reference_images_use_edit_endpoint_multipart_and_resume(tmp_path):
    requests = []
    reference = tmp_path / "reference.png"
    reference.write_bytes(png_bytes())

    def handler(request):
        requests.append(request)
        assert str(request.url) == "https://provider.test/v1/images/edits"
        assert request.headers["content-type"].startswith("multipart/form-data")
        assert b'name="image"' in request.content and b'name="prompt"' in request.content
        return httpx.Response(200, json={"data": [{"b64_json": base64.b64encode(png_bytes()).decode()}]})

    output = tmp_path / "job"
    with httpx.Client(transport=httpx.MockTransport(handler)) as client, httpx.Client() as download:
        result = generate_one(CONFIG, JOB, output, KEY, client, download, images=[reference])
        assert result["endpoint"] == "/images/edits" and len(result["reference_images"]) == 1
        assert generate_one(CONFIG, JOB, output, KEY, client, download, images=[reference]) == result
        reference.write_bytes(png_bytes() + b"changed")
        with pytest.raises(ImageAPIError, match="request_changed"):
            generate_one(CONFIG, JOB, output, KEY, client, download, images=[reference])
    assert len(requests) == 1
