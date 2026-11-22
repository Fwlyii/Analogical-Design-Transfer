import httpx
import pytest
from pathlib import Path

from analogy.core import Config, InvalidOutput, ModelClient, PendingInference, read_json, write_json
from analogy.models import Guesses
from analogy.cli import app
from analogy.core import ROOT
from typer.testing import CliRunner


def test_session_exports_validates_and_replays_without_http(tmp_path):
    config = Config()
    config.data["llm"].update(backend="session", session_dir=str(tmp_path / "bridge"), model="codex/gpt-6.1-sol")

    def no_network(request):
        pytest.fail("Session backend must not call an HTTP endpoint")

    client = ModelClient(config, tmp_path / "run", httpx.MockTransport(no_network))
    with pytest.raises(PendingInference):
        client.complete("guess", {"abstract_description": "test"}, Guesses)
    assert client.calls == 0
    request_file = next((tmp_path / "bridge/requests").glob("*.json"))
    job = read_json(request_file)
    assert job["model"] == "codex/gpt-6.1-sol"
    assert "does not expose seed or temperature" in job["sampling_control"]
    write_json(Path(job["output_path"]), {"guesses": ["甲", "乙", "丙", "丁", "戊"]})
    assert len(client.complete("guess", {"abstract_description": "test"}, Guesses).guesses) == 5
    assert client.calls == 1
    client.complete("guess", {"abstract_description": "test"}, Guesses)
    assert client.calls == 1


def test_invalid_session_response_is_not_accepted(tmp_path):
    config = Config()
    config.data["llm"].update(backend="session", session_dir=str(tmp_path / "bridge"))
    client = ModelClient(config, tmp_path / "run")
    with pytest.raises(PendingInference):
        client.complete("guess", {"abstract_description": "invalid"}, Guesses)
    job = read_json(next((tmp_path / "bridge/requests").glob("*.json")))
    write_json(Path(job["output_path"]), {"guesses": ["too few"]})
    with pytest.raises(InvalidOutput):
        client.complete("guess", {"abstract_description": "invalid"}, Guesses)


def test_session_doctor_describes_bridge_without_http():
    result = CliRunner().invoke(app, ["doctor", "--config", str(ROOT / "config.sol.toml")])
    assert result.exit_code == 0
    assert "codex/gpt-6.1-sol" in result.output
    assert "not an HTTP endpoint" in result.output


def test_session_shares_images_and_requires_vision(tmp_path):
    from analogy.core import InvalidOutput
    image = tmp_path / "preview.png"
    image.write_bytes(b"\x89PNG fake")
    config = Config()
    config.data["llm"].update(backend="session", session_dir=str(tmp_path / "bridge"), vision=False)
    with pytest.raises(InvalidOutput):
        ModelClient(config, tmp_path / "run").complete("guess", {"abstract_description": "img"}, Guesses, images=[image])
    config.data["llm"]["vision"] = True
    with pytest.raises(PendingInference):
        ModelClient(config, tmp_path / "run").complete("guess", {"abstract_description": "img"}, Guesses, images=[image])
    job = read_json(next((tmp_path / "bridge/requests").glob("*.json")))
    assert len(job["images"]) == 1 and Path(job["images"][0]).exists()
    assert job["images"][0] in job["messages"][-1]["content"]
