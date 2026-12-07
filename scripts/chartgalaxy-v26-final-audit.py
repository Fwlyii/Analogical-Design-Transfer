from __future__ import annotations

import hashlib
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/chartgalaxy-v26"


def read(path: Path) -> dict:
    return json.loads(path.read_text())


def main():
    manifest = read(OUT / "manifest.json")
    mismatches = [name for name, expected in manifest["frozen_files"].items()
                  if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected]
    if mismatches:
        raise ValueError(f"frozen_files_changed: {mismatches}")
    previews = []
    for path in sorted(OUT.rglob("*.jpg")):
        with Image.open(path) as image:
            size = list(image.size)
        previews.append({"path": str(path.relative_to(OUT)), "size": size, "bytes": path.stat().st_size})
    if not all(max(item["size"]) <= 900 and item["bytes"] <= 204800 for item in previews):
        raise ValueError("preview_limit_exceeded")
    cases = {}
    for name in manifest["jobs"]:
        folder = OUT / "samples" / name
        cases[name] = {"verification": read(folder / "verification.json"), "conditions": {}}
        for condition in ["C", "G-text"]:
            target = folder / condition
            ocr = read(target / "ocr-normalized.json")
            cases[name]["conditions"][condition] = {
                "geometry": read(target / "display-measurement.json"),
                "ocr_values_missing": ocr.get("values_missing"),
                "ocr_error": ocr.get("error"),
                "ocr_scope": "text_presence_only_not_label_binding",
                "image": str((target / "display.preview.jpg").relative_to(OUT)),
            }
    calls = []
    for path in sorted(list((OUT / "calls").glob("*/*.json")) + list((OUT / "samples").glob("*/*/request.json"))):
        call = read(path)
        calls.append({"path": str(path.relative_to(OUT)), "state": call.get("state"),
                      "http_status": call.get("http_status"), "usage": call.get("usage")})
    exclusions = {
        "coins-G-text": ["schema_echo_no_judgment"],
        "coffee-G-text": ["schema_echo_no_judgment", "invalid_alpha_discarded_preview"],
        "coins-C": ["reviewer_explicitly_reports_image_description_not_pixel_inspection", "no_valid_paired_comparison"],
        "coffee-C": ["truncated_json_finish_reason_length", "partial_answer_mentions_image_description"],
    }
    audit = {
        "date": "2026-12-03",
        "kind": "post_run_offline_audit_no_new_model_calls",
        "frozen_files_checked": len(manifest["frozen_files"]),
        "frozen_file_mismatches": mismatches,
        "cases": cases,
        "display_normalization": read(OUT / "display-normalization.json"),
        "model_review_exclusions": exclusions,
        "valid_paired_aesthetic_reviews": 0,
        "human_blind_review": "not_run",
        "joint_design_and_accuracy_pass_rate": None,
        "superiority_over_direct_generation": "not_established",
        "calls": calls,
        "request_count": len(calls),
        "reported_total_tokens": sum((call["usage"] or {}).get("total_tokens", 0) for call in calls),
        "usage_missing_calls": [call["path"] for call in calls if call["usage"] is None],
        "cost": None,
        "usage_note": "partial_reported_tokens_only_missing_usage_is_unknown_not_zero; no_verified_price",
        "preview_validation": {"valid": True, "count": len(previews), "images": previews},
    }
    (OUT / "final-audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
    page_path = OUT / "review.html"
    page = page_path.read_text()
    if 'id="final-audit"' not in page:
        notice = ('<aside id="final-audit"><h2>最终结论</h2>'
                  '<p>两例代码图的最大归一化高度误差为0.313/0.400个百分点，反转数值也通过；'
                  '两例直接生图的几何均为未知，不能记为失败。四张图的目标数字均被OCR检出。'
                  '未证明设计感更好，也没有有效配对审美评分。下方原始记录中的模型评分不纳入结论。</p>'
                  '<p><a href="report.md">完整报告</a> · <a href="final-audit.json">最终审计记录</a></p></aside>')
        page = page.replace("</h1>", "</h1>" + notice, 1)
        page = page.replace("<pre>", '<details><summary>原始记录（含不纳入结论的模型评分）</summary><pre>')
        page = page.replace("</pre>", "</pre></details>")
        page_path.write_text(page)
    print(json.dumps({"requests": len(calls), "reported_tokens": audit["reported_total_tokens"],
                      "usage_missing": len(audit["usage_missing_calls"]), "previews": len(previews),
                      "frozen_files": len(manifest["frozen_files"])}))


if __name__ == "__main__":
    main()
