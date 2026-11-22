import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}


def image_url(item, size):
    return item["thumbnail_url"].replace("/medium.", f"/{size}.")


def download(client, item, size, folder):
    suffix = Path(item["thumbnail_url"]).suffix or ".jpg"
    target = folder / f"{item['id']}{suffix}"
    if target.exists():
        return item["id"], str(target), None
    try:
        response = client.get(image_url(item, size))
        response.raise_for_status()
        target.write_bytes(response.content)
        Image.open(target).verify()
        time.sleep(0.2)
        return item["id"], str(target), None
    except Exception as error:
        target.unlink(missing_ok=True)
        return item["id"], None, type(error).__name__


def main():
    parser = argparse.ArgumentParser(description="Download IIB catalogue images.")
    parser.add_argument("--folder", type=Path, default=ROOT / "library/reference-screening")
    parser.add_argument("--size", choices=["medium", "large"], default="medium")
    parser.add_argument("--ids", type=Path, help="JSON list of ids to download; defaults to the whole catalogue")
    args = parser.parse_args()
    catalogue = json.loads((args.folder / "catalog.json").read_text())["items"]
    if args.ids:
        wanted = set(json.loads(args.ids.read_text()))
        catalogue = [item for item in catalogue if item["id"] in wanted]
    output = args.folder / ("thumbnails" if args.size == "medium" else "large")
    output.mkdir(parents=True, exist_ok=True)
    failures = []
    with httpx.Client(headers=HEADERS, timeout=40, follow_redirects=True) as client:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for item_id, path, error in pool.map(lambda item: download(client, item, args.size, output), catalogue):
                if error:
                    failures.append({"id": item_id, "error": error})
    print(f"Downloaded {len(catalogue) - len(failures)} / {len(catalogue)} {args.size} images; failures {len(failures)}")
    (output / "failures.json").write_text(json.dumps(failures, indent=2))


if __name__ == "__main__":
    main()
