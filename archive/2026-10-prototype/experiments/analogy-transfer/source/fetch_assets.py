"""Bounded public-source retrieval. Never execute downloaded code or remove credits."""
from __future__ import annotations
import concurrent.futures as cf
import hashlib
import json
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin
import requests

ROOT = Path(__file__).resolve().parents[1]

class Images(HTMLParser):
    def __init__(self):
        super().__init__(); self.og = []; self.images = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta" and a.get("property", a.get("name")) == "og:image":
            self.og.append(a.get("content", ""))
        if tag == "img" and a.get("src"):
            self.images.append(a["src"])

def get(url, path):
    r = requests.get(url, timeout=(8, 25), headers={"User-Agent": "Research reference collection; private local analysis"})
    r.raise_for_status()
    if len(r.content) > 40_000_000:
        raise ValueError("source exceeds bounded download size")
    path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(r.content)
    return r

def reference(item):
    out = dict(item, page_downloaded=False, image_downloaded=False)
    if item.get("synthetic_source"):
        out["status"] = "synthetic_concept"; return out
    page = ROOT / "cache" / (item["id"] + ".html")
    try:
        r = get(item["url"], page); out["page_downloaded"] = True
        out["page_sha256"] = hashlib.sha256(r.content).hexdigest()
        parser = Images(); parser.feed(r.content.decode(r.encoding or "utf-8", errors="replace"))
        candidates = ([item["image_url"]] if item.get("image_url") else []) + parser.og + parser.images
        # Prefer actual project images over generic site logos.
        if item["id"] == "deardata": candidates = parser.images[1:4] + candidates
        if item["id"] == "onezoom" and not item.get("image_url"):
            candidates = [u for u in parser.images if any(s in u.lower() for s in ["screenshot", "tree", "fractal"]) and "logo" not in u.lower()] + candidates
        for u in candidates[:7]:
            try:
                u = urljoin(item["url"], u)
                if u.startswith("http://"): u = "https://" + u[7:]
                ir = requests.get(u, timeout=(8, 15)); ir.raise_for_status()
                typ = ir.headers.get("content-type", "").split(";")[0]
                if typ not in {"image/png", "image/jpeg", "image/webp", "image/gif"}: continue
                ext = {"image/png":"png", "image/jpeg":"jpg", "image/webp":"webp", "image/gif":"gif"}[typ]
                dest = ROOT / "assets/references" / (item["id"] + "." + ext)
                dest.write_bytes(ir.content)
                out.update(image_downloaded=True, local_image=str(dest.relative_to(ROOT)),
                           retrieved_image_url=u, image_sha256=hashlib.sha256(ir.content).hexdigest())
                break
            except Exception: continue
        if not out["image_downloaded"]:
            dest = ROOT / "assets/references" / (item["id"] + ".png")
            try:
                subprocess.run(["google-chrome", "--headless", "--no-sandbox", "--disable-dev-shm-usage",
                                "--disable-gpu", "--hide-scrollbars", "--window-size=1440,1000",
                                "--virtual-time-budget=5000", "--screenshot="+str(dest), item["url"]],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=45, check=True)
                if dest.exists() and dest.stat().st_size > 5000:
                    out.update(image_downloaded=True, local_image=str(dest.relative_to(ROOT)),
                               retrieved_image_url=item["url"], capture="browser screenshot; full source credits retained",
                               image_sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
            except Exception as e: out["image_error"] = type(e).__name__
        out["status"] = ("retrieved_visual_reviewed" if item.get("visual_review") else "retrieved_visual_pending_review") if out["image_downloaded"] else "page_only"
    except Exception as e:
        out.update(status="retrieval_failed", error=type(e).__name__)
    print("reference", item["id"], out["status"], flush=True)
    return out

def paper(item):
    out = dict(item)
    try:
        r = get(item.get("asset_url", item["url"]), ROOT / "cache" / ("paper-"+item["id"]+".source"))
        out.update(download_status="saved", fetched_url=r.url, bytes=len(r.content), sha256=hashlib.sha256(r.content).hexdigest())
    except Exception as e: out.update(download_status="failed", error=type(e).__name__)
    print("paper", item["id"], out["download_status"], flush=True)
    return out

def run():
    catalog = json.loads((ROOT/"source/catalog.json").read_text(encoding="utf-8"))
    with cf.ThreadPoolExecutor(max_workers=5) as pool:
        refs = list(pool.map(reference, catalog["references"]))
        papers = list(pool.map(paper, catalog["papers"]))
    result = dict(catalog, references=refs, papers=papers)
    (ROOT/"build/retrieved_sources.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result

if __name__ == "__main__": run()
