from __future__ import annotations

import re
from pathlib import Path

from PIL import Image, ImageDraw

from analogy.core import ROOT, Config, ModelClient, PendingInference, read_json, write_json

from .charts import font
from .compose import fusion, overlay, replacement
from .data import compute_facts, load_brief
from .imagegen import export_image_job, image_prompt
from .schemas import BlindRead, RawAudit, ReadJudgement, ScreenOutput, TransferOutput, ValueReading

PATTERN_DIR = ROOT / "library" / "chart-patterns"
ROUTE_PATTERN = {"overlay": "pt-m1-overlay", "replacement": "pt-m1-replacement", "fusion": "pt-m1-fusion"}
ROUTE_KEYS = {"overlay": {"scene", "calm_zone"}, "replacement": {"object"}, "fusion": {"material", "background_color"}}
ROUTE_RULES = {
    "overlay": "fillers 必须恰好包含 scene 和 calm_zone 两个键；encoding 填 none。代码会把标准折线（时间数据）或柱状图（类别数据）画在画面上半部分的平静区域里。",
    "replacement": "fillers 必须恰好包含 object 一个键（一个单独物件的具体外观）；encoding 只能填 repeat 或 crop。代码会把物件复制堆叠（repeat）或从顶部截短（crop）来表示数值。",
    "fusion": "fillers 必须恰好包含 material 和 background_color 两个键，background_color 写成 #RRGGBB；encoding 填 none。代码会用材质填充数据形状：时间数据为面积图，类别数据为柱子。",
}


def chart_type(route: str, kind: str) -> str:
    if route == "overlay":
        return "line" if kind == "time" else "bar"
    if route == "fusion":
        return "area" if kind == "time" else "bar"
    return "bar"


def candidate_problems(route: str, candidate: dict) -> list[str]:
    problems = []
    if set(candidate["fillers"]) != ROUTE_KEYS[route]:
        problems.append(f"fillers keys {sorted(candidate['fillers'])} != {sorted(ROUTE_KEYS[route])}")
    if route == "replacement" and candidate["encoding"] not in ("repeat", "crop"):
        problems.append("replacement needs repeat or crop encoding")
    if route != "replacement" and candidate["encoding"] != "none":
        problems.append("encoding must be none")
    if route == "fusion" and not re.fullmatch(r"#[0-9A-Fa-f]{6}", candidate["fillers"].get("background_color", "").strip()):
        problems.append("background_color is not #RRGGBB")
    return problems


def select_candidate(problems: list[list[str]], screens: list[dict]) -> tuple[int, bool]:
    by_index = {screen["candidate_index"]: screen for screen in screens}
    viable = [index for index in range(len(problems)) if not problems[index] and index in by_index and
              by_index[index]["constraints_ok"] and not by_index[index]["cliche"] and by_index[index]["misread_risk"] != "high"]
    if viable:
        return max(viable, key=lambda index: (by_index[index]["score"], -index)), False
    valid = [index for index in range(len(problems)) if not problems[index]]
    if not valid:
        raise ValueError("No structurally valid candidate")
    return max(valid, key=lambda index: (by_index.get(index, {}).get("score", 0), -index)), True


def normalize_label(text: str) -> str:
    return re.sub(r"[\s年]", "", str(text)).lower()


def score_reading(facts: dict, reading: dict) -> dict:
    items = {normalize_label(item["label"]): item["value"] for item in reading["items"]}
    errors, missing = {}, []
    for label, value in zip(facts["labels"], facts["values"]):
        read = items.get(normalize_label(label))
        if read is None:
            missing.append(label)
        else:
            errors[label] = abs(read - value) / value
    order = [normalize_label(label) for label in reading["order_largest_to_smallest"]]
    truth = [normalize_label(label) for label in facts["rank_desc"]]
    return {"missing": missing, "relative_errors": errors, "max_relative_error": max(errors.values()) if errors else None,
            "exact_ok": not missing and all(error <= 0.05 for error in errors.values()), "ordinal_ok": order == truth}


def display_version(evaluation: Image.Image, title: str) -> Image.Image:
    canvas = Image.new("RGB", (evaluation.width, evaluation.height + 110), (255, 255, 255))
    canvas.paste(evaluation, (0, 110))
    ImageDraw.Draw(canvas).text((evaluation.width // 2, 55), title, font=font(30), fill=(20, 20, 20), anchor="mm")
    return canvas


class Pilot:
    def __init__(self, config_path: Path, run_dir: Path):
        self.config = Config(config_path)
        self.options = self.config.section("chart")
        self.run_dir = run_dir
        run_dir.mkdir(parents=True, exist_ok=True)
        self.client = ModelClient(self.config, run_dir)
        self.pending_models: list[str] = []
        self.pending_images: list[str] = []

    def ask(self, task: str, payload: dict, output, images: list[Path] | None = None) -> dict | None:
        try:
            return self.client.complete(task, payload, output, images=images).model_dump()
        except PendingInference as pending:
            self.pending_models.append(f"{task}: {pending}")
            return None

    def run(self) -> dict:
        results = []
        for brief_id in self.options["briefs"]:
            brief = load_brief(brief_id)
            facts = compute_facts(brief)
            write_json(self.run_dir / "briefs" / f"{brief_id}.json", {"brief": brief, "facts": facts})
            for route in self.options["routes"]:
                results.extend(self.unit(brief, facts, route))
        summary = {"results": results, "pending_models": self.pending_models, "pending_images": self.pending_images}
        write_json(self.run_dir / "results.json", summary)
        return summary

    def unit(self, brief: dict, facts: dict, route: str) -> list[dict]:
        unit_id = f"{brief['brief_id']}-{route}"
        folder = self.run_dir / "units" / unit_id
        pattern = read_json(PATTERN_DIR / f"{ROUTE_PATTERN[route]}.json")
        public_pattern = {key: pattern[key] for key in ("strategy", "abstract_rule", "slots", "data_binding", "craft_moves")}
        transfer = self.ask("chart/transfer", {"pattern": public_pattern, "data_facts": facts, "message": brief["message"],
                                               "audience": brief["audience"], "tone": brief["tone"],
                                               "route_rules": ROUTE_RULES[route]}, TransferOutput)
        if transfer is None:
            return []
        write_json(folder / "transfer.json", transfer)
        candidates = transfer["candidates"]
        problems = [candidate_problems(route, candidate) for candidate in candidates]
        described = [{"candidate_index": index, "fillers": candidate["fillers"], "encoding": candidate["encoding"],
                      "style": candidate["style"], "key_action": candidate["key_action"],
                      "binding": candidate["binding_explanation"]} for index, candidate in enumerate(candidates)]
        screen = self.ask("chart/screen", {"slot_constraints": pattern["slots"], "message": brief["message"],
                                           "cliches": brief["cliches"], "candidates": described}, ScreenOutput)
        if screen is None:
            return []
        write_json(folder / "screen.json", {"screen": screen, "code_problems": problems})
        chosen, forced = select_candidate(problems, screen["screens"])
        candidate = candidates[chosen]
        spec = {"spec_id": unit_id, "pattern_id": pattern["pattern_id"], "provenance": "transfer", "route": route,
                "chart_type": chart_type(route, facts["kind"]), "chosen_index": chosen, "forced_selection": forced,
                "fillers": candidate["fillers"], "encoding": candidate["encoding"], "style": candidate["style"],
                "key_action": candidate["key_action"], "message": brief["message"],
                "prompt": image_prompt(route, candidate["fillers"], candidate["style"], candidate["encoding"])}
        write_json(folder / "spec.json", spec)
        return [result for seed in range(1, self.options["seeds"] + 1)
                if (result := self.render(spec, facts, folder, seed)) is not None]

    def render(self, spec: dict, facts: dict, folder: Path, seed: int) -> dict | None:
        job_id = f"{spec['spec_id']}-s{seed}"
        raw = export_image_job(self.run_dir / "image-jobs", self.run_dir / "raw", job_id, spec["route"], spec["prompt"])
        if not raw.exists():
            self.pending_images.append(job_id)
            return None
        audit = self.ask("chart/raw_audit", {}, RawAudit, images=[raw])
        source = Image.open(raw)
        if spec["route"] == "overlay":
            evaluation, geometry, report = overlay(source, facts, spec["chart_type"])
        elif spec["route"] == "replacement":
            evaluation, geometry, report = replacement(source, facts, spec["encoding"])
        else:
            evaluation, geometry, report = fusion(source, facts, spec["chart_type"], spec["fillers"]["background_color"])
        eval_path = folder / f"eval-s{seed}.png"
        evaluation.save(eval_path)
        display_version(evaluation, spec["message"]).save(folder / f"display-s{seed}.png")
        write_json(folder / f"geometry-s{seed}.json", geometry)
        reading = self.ask("chart/read_values", {}, ValueReading, images=[eval_path])
        blind = self.ask("chart/blind_read", {}, BlindRead, images=[eval_path])
        judge = None
        if blind is not None:
            carrier = "; ".join(f"{key}: {value}" for key, value in spec["fillers"].items() if key != "background_color")
            judge = self.ask("chart/judge_read", {"intended_message": spec["message"], "carrier": carrier,
                                                  "reader_answer": blind}, ReadJudgement)
        result = {"job_id": job_id, "route": spec["route"], "chart_type": spec["chart_type"], "compose": report,
                  "raw_audit": audit, "reading": reading, "data_score": score_reading(facts, reading) if reading else None,
                  "blind_read": blind, "judgement": judge, "eval_image": str(eval_path)}
        write_json(folder / f"result-s{seed}.json", result)
        return result
