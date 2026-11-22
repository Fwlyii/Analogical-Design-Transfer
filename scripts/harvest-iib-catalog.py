import argparse
import html
import json
import re
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.informationisbeautifulawards.com"
YEARS = [2012, 2013, 2014, 2015, 2016, 2017, 2018, 2019, 2022, 2023, 2024]
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
ITEM = re.compile(r'<li class="block[^"]*"[^>]*>(.*?)</li>', re.S)


def fetch(client, url, cache):
    if cache.exists():
        return cache.read_text(encoding="utf-8")
    response = client.get(url)
    response.raise_for_status()
    cache.write_text(response.text, encoding="utf-8")
    time.sleep(1.0)
    return response.text


def clean(text):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text))).strip()


def parse(page, year):
    items = []
    for block in ITEM.findall(page):
        link = re.search(r'href="/showcase/(\d+)-([^"]+)"', block)
        image = re.search(r'<img src="([^"]+)"', block)
        if not link or not image:
            continue
        title = re.search(r'<h4><a[^>]*>(.*?)</a></h4>', block, re.S)
        text = re.search(r'<div class="text">(.*?)</div>', block, re.S)
        external = re.search(r'<div class="link">\s*<a href="([^"]+)"', block)
        badges = re.findall(r'class="icon ([a-z0-9-]+) tooltip"', block)
        items.append({"id": f"iib-{link.group(1)}", "year": year, "title": clean(title.group(1)) if title else "",
                      "summary": clean(text.group(1)) if text else "", "badges": badges,
                      "page_url": f"{BASE}/showcase/{link.group(1)}-{link.group(2)}",
                      "external_url": html.unescape(external.group(1)) if external else "",
                      "thumbnail_url": image.group(1).split("?")[0]})
    return items


def main():
    parser = argparse.ArgumentParser(description="Collect the Information is Beautiful Awards shortlist catalogue.")
    parser.add_argument("--out", type=Path, default=ROOT / "library/reference-screening")
    args = parser.parse_args()
    cache_folder = args.out / "raw-pages"
    cache_folder.mkdir(parents=True, exist_ok=True)
    catalogue = {}
    with httpx.Client(headers=HEADERS, timeout=30, follow_redirects=True) as client:
        for year in YEARS:
            page_number = 1
            while True:
                url = f"{BASE}/showcase?action=index&award={year}&controller=showcase&page={page_number}&pcategory=short-list&type=awards"
                items = parse(fetch(client, url, cache_folder / f"{year}-p{page_number}.html"), year)
                fresh = [item for item in items if item["id"] not in catalogue]
                for item in fresh:
                    catalogue[item["id"]] = item
                print(f"{year} page {page_number}: {len(items)} items, {len(fresh)} new", flush=True)
                if not fresh or page_number >= 20:
                    break
                page_number += 1
    records = sorted(catalogue.values(), key=lambda item: (item["year"], item["id"]))
    (args.out / "catalog.json").write_text(json.dumps({"source": BASE, "filter": "shortlist and above, all published award years",
                                                       "count": len(records), "items": records}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved {len(records)} catalogue entries", flush=True)


if __name__ == "__main__":
    main()
