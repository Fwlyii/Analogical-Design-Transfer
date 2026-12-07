from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from PIL import Image

MAX_IMAGE_BYTES = 50 * 1024 * 1024


class ImageAPIError(RuntimeError):
    pass


def save_record(path: Path, record: dict) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def credential(config: dict, root: Path) -> str:
    value = os.environ.get(config["api_key_env"], "").strip()
    if not value and config.get("api_key_file"):
        path = root / config["api_key_file"]
        if path.is_file():
            value = path.read_text(encoding="utf-8").strip()
    if not value or "{{" in value or "}}" in value or "\n" in value or "\r" in value:
        raise ImageAPIError("missing_credential: configure INFERERA_API_KEY or the local key file")
    return value


def public_preflight(config: dict, client: httpx.Client) -> dict:
    result = {"authenticated": False, "requested_model": config["model"]}
    try:
        response = client.get(config["base_url"].rstrip("/") + "/models")
        result["http_status"] = response.status_code
        rows = response.json().get("data", []) if response.is_success else []
        if not isinstance(rows, list):
            raise ValueError("unexpected model catalog")
        result["public_model_count"] = len(rows)
        result["exact_model_listed"] = any(isinstance(row, dict) and row.get("id") == config["model"] for row in rows)
    except (httpx.HTTPError, ValueError, AttributeError):
        result["error"] = "public_catalog_unavailable"
    return result


def numeric_usage(value):
    if isinstance(value, dict):
        allowed = {"input_tokens", "output_tokens", "total_tokens", "input_tokens_details", "output_tokens_details",
                   "text_tokens", "image_tokens", "cached_tokens"}
        return {key: numeric_usage(item) for key, item in value.items() if key in allowed}
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def image_bytes(item: dict, download_client: httpx.Client) -> bytes:
    if isinstance(item.get("b64_json"), str):
        encoded = item["b64_json"]
        if len(encoded) > MAX_IMAGE_BYTES * 4 // 3 + 4:
            raise ImageAPIError("image_too_large")
        try:
            return base64.b64decode(encoded, validate=True)
        except ValueError:
            raise ImageAPIError("invalid_base64") from None
    address = item.get("url")
    parsed = urlsplit(address) if isinstance(address, str) else None
    if parsed is None or parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ImageAPIError("missing_or_unsafe_image_url")
    with download_client.stream("GET", address, follow_redirects=False) as response:
        if not response.is_success:
            raise ImageAPIError("image_download_failed")
        chunks, total = [], 0
        for chunk in response.iter_bytes():
            total += len(chunk)
            if total > MAX_IMAGE_BYTES:
                raise ImageAPIError("image_too_large")
            chunks.append(chunk)
        return b"".join(chunks)


def generate_one(config: dict, job: dict, folder: Path, key: str,
                 client: httpx.Client, download_client: httpx.Client, images: list[Path] | None = None) -> dict:
    payload = {"model": config["model"], "prompt": job["prompt"], "size": config["size"], "n": 1}
    images = images or []
    endpoint = config.get("edit_endpoint", "/images/edits") if images else config["endpoint"]
    source = {"base_url": config["base_url"], "endpoint": endpoint, "payload": payload}
    if images:
        source["images"] = [digest(path.read_bytes()) for path in images]
    fingerprint = digest(json.dumps(source, sort_keys=True).encode())
    folder.mkdir(parents=True, exist_ok=True)
    record_path, raw_path, png_path = folder / "request.json", folder / "original.bin", folder / "raw.png"
    if record_path.exists():
        record = json.loads(record_path.read_text())
        if record.get("request_sha256") != fingerprint:
            raise ImageAPIError("request_changed: use a new output directory")
        if record.get("state") == "generated" and png_path.exists() and raw_path.exists():
            if digest(png_path.read_bytes()) == record["png_sha256"] and digest(raw_path.read_bytes()) == record["original_sha256"]:
                return record
        raise ImageAPIError("previous_attempt_exists: inspect request.json; automatic paid retry is disabled")
    if png_path.exists() or raw_path.exists():
        raise ImageAPIError("untracked_output_exists")
    record = {"job_id": job["job_id"], "requested_model": config["model"], "returned_model": None,
              "request_sha256": fingerprint, "state": "attempt_started", "request": payload,
              "started_at_unix": time.time(), "base_url": config["base_url"], "endpoint": endpoint,
              "reference_images": [{"path": str(path), "sha256": digest(path.read_bytes())} for path in images]}
    with record_path.open("x", encoding="utf-8") as handle:
        json.dump(record, handle, ensure_ascii=False, indent=2)
    started = time.monotonic()
    try:
        url, headers = config["base_url"].rstrip("/") + endpoint, {"Authorization": "Bearer " + key}
        if images:
            field = "image[]" if len(images) > 1 else "image"
            files = [(field, (path.name, path.read_bytes(), "image/png" if path.suffix == ".png" else "image/jpeg"))
                     for path in images]
            response = client.post(url, data={field: str(value) for field, value in payload.items()}, files=files,
                                   headers=headers, follow_redirects=False)
        else:
            response = client.post(url, json=payload, headers=headers, follow_redirects=False)
        record["http_status"] = response.status_code
        request_id = response.headers.get("x-request-id") or response.headers.get("request-id")
        record["provider_request_id"] = request_id[:256].replace(key, "[REDACTED]") if request_id else None
        if not response.is_success:
            try:
                error = response.json().get("error", {})
                if isinstance(error, str):
                    error = {"message": error}
                if isinstance(error, dict):
                    record["provider_error"] = {field: str(error[field]).replace(key, "[REDACTED]")[:800]
                                                for field in ("code", "type", "message") if field in error}
            except (ValueError, AttributeError):
                pass
            raise ImageAPIError(f"http_{response.status_code}")
        record["state"] = "response_received"
        save_record(record_path, record)
        data = response.json()
        if not isinstance(data, dict) or not isinstance(data.get("data"), list) or len(data["data"]) != 1:
            raise ImageAPIError("unexpected_image_response")
        returned_model = data.get("model")
        record["returned_model"] = returned_model[:256].replace(key, "[REDACTED]") if isinstance(returned_model, str) else None
        record["usage"] = numeric_usage(data.get("usage"))
        if not isinstance(data["data"][0], dict):
            raise ImageAPIError("unexpected_image_response")
        raw = image_bytes(data["data"][0], download_client)
        if not raw or len(raw) > MAX_IMAGE_BYTES:
            raise ImageAPIError("invalid_image_size")
        with raw_path.open("xb") as handle:
            handle.write(raw)
        with Image.open(io.BytesIO(raw)) as image:
            image.verify()
        with Image.open(io.BytesIO(raw)) as image:
            record.update(width=image.width, height=image.height, original_format=image.format)
            image.load()
            normalized = image.convert("RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB")
            with png_path.open("xb") as handle:
                normalized.save(handle, format="PNG")
        record.update(state="generated", original_sha256=digest(raw), png_sha256=digest(png_path.read_bytes()),
                      dimensions_match_request=f"{record['width']}x{record['height']}" == config["size"])
    except ImageAPIError as exc:
        record.update(state="failed", error=str(exc))
        raise
    except (httpx.HTTPError, ValueError, OSError, Image.DecompressionBombError):
        record.update(state="outcome_uncertain", error="transport_or_response_failure; inspect before any paid retry")
        raise ImageAPIError(record["error"]) from None
    finally:
        record["latency_s"] = round(time.monotonic() - started, 3)
        save_record(record_path, record)
    return record
