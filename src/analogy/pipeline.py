from __future__ import annotations

import csv
import html
import json
import random
from pathlib import Path

from .core import BudgetExceeded, Config, InvalidOutput, ModelClient, PendingInference, ROOT, Taxonomy, lexical_hits, load_vocab, normalize, parallel_map, read_json, similarity, timestamp, write_json
from .gates import evaluate_candidate, validate_candidate
from .models import Adaptation, Attributes, Brief, Candidate, Candidates, Review
from .render import render_candidate
from .protocol import PROTOCOL_VERSION, numeric_contract


def match_structures(client: ModelClient, brief: dict, library: Path, output: Path) -> list[dict]:
    path = output / "s2-match/matches.json"
    if path.exists():
        return read_json(path)["ranked"]
    attributes = client.complete("match", {"brief": brief, "relation_types": list(load_vocab().values())}, Attributes)
    required = attributes.required_relations
    denominator = sum(item.weight for item in required)
    ranked = []
    for file in sorted((library / "structures").glob("*.json")):
        structure = read_json(file)
        types = {relation["relation_type"] for relation in structure["relations"]}
        if not any(item["channel"] in ("count", "length", "area", "position") for item in structure["relations"]):
            continue
        coverage = sum(item.weight for item in required if item.relation_type in types) / denominator
        if coverage < client.config.section("generation").get("min_coverage", 0.5):
            continue
        ranked.append({"structure": structure, "coverage": coverage})
    ranked.sort(key=lambda entry: (-entry["coverage"], entry["structure"]["structure_id"]))
    write_json(path, {"required_relations": [item.model_dump() for item in required], "ranked": ranked})
    return ranked


def adapt_structure(client: ModelClient, brief: dict, structure: dict, mms: list[dict], output: Path) -> dict:
    path = output / "s2-match" / f'adapted-{structure["structure_id"]}.json'
    if path.exists():
        return read_json(path)
    adaptation = client.complete("adapt", {"brief": {key: brief[key] for key in ("metric", "attributes", "affect")},
                                           "abstract_structure": {key: structure[key] for key in ("abstract_description", "relations")}}, Adaptation)
    vocabulary = load_vocab()
    by_role = {item.role: item for item in adaptation.relations}
    problems = []
    if sorted(by_role) != sorted(relation["role"] for relation in structure["relations"]) or len(by_role) != len(adaptation.relations):
        problems.append("roles_mismatch")
    kept = []
    for relation in structure["relations"]:
        item = by_role.get(relation["role"])
        if item is None or not item.keep:
            continue
        if not item.target_role.strip():
            problems.append("empty_target_role:" + relation["role"])
        kept.append({"role": item.target_role.strip(), "relation_type": relation["relation_type"], "channel": relation["channel"],
                     "source_role": relation["role"], "dropped_detail": item.dropped_detail})
    if not any(vocabulary[relation["relation_type"]]["encodes_value"] for relation in kept):
        problems.append("no_value_relation_kept")
    if len({relation["role"] for relation in kept}) != len(kept):
        problems.append("duplicate_target_role")
    surface = [term for item in mms if item["exemplar_id"] in structure["source_exemplars"] for term in item["source_surface"]]
    leaks = lexical_hits(adaptation.target_description + " ".join(relation["role"] for relation in kept), surface)
    if leaks:
        problems.append("source_surface_leak:" + ",".join(leaks))
    record = dict(structure, adaptation=adaptation.model_dump(), adaptation_errors=problems)
    if not problems:
        record.update(abstract_description=adaptation.target_description, relations=kept, source_relations=structure["relations"])
    write_json(path, record)
    return record


def write_cards(run_dir: Path, entries: list[dict], brief: dict, limit: int) -> list[str]:
    selected = sorted([entry for entry in entries if entry.get("eligible")], key=lambda entry: (-entry["gates"]["results"]["G3"]["recovery"], entry["candidate_id"]))[:limit]
    folder = run_dir / "s7-cards"
    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for rank, entry in enumerate(selected, start=1):
        candidate = entry["candidate"]
        identifier = entry["candidate_id"]
        mapping = "\n".join(f'|{item["element"]}|{item["role"]}|{item["meaning"]}|' for item in candidate["mapping"])
        sources = "\n".join(f'- {source.get("title", "未命名")}，{source.get("author", "作者未知")}，{source["url"]}' for source in entry.get("source_refs", []))
        text = (f'# {rank}. {candidate["imagery"]} → {brief["metric"]}\n\n'
                f'![各档预览](../s5-render/{identifier}/preview.png)\n\n'
                f'{candidate["visual_description"]}\n\n'
                f'结构：{entry["structure_id"]}\n\n|画面元素|抽象角色|含义|\n|---|---|---|\n{mapping}\n\n'
                f'生成方法：{entry.get("method", "transfer")}。\n\n关系结构：{entry["structure"]["abstract_description"]}\n\n参考出处：\n{sources or "直接生成时没有向模型提供范例。"}\n\n'
                f'盲解码还原率：{entry["gates"]["results"]["G3"]["recovery"]:.2f}。\n\n'
                '查新：**not_checked，未执行公开查新。**\n\n'
                f'场景布局：{candidate["scene"]["layout"]}；盲读输入：{entry["gates"]["results"]["G3"].get("input", "text")}。模型盲读不能代替真人测试。\n')
        path = folder / f"{rank}-{identifier}.md"
        path.write_text(text)
        paths.append(str(path.relative_to(run_dir)))
    if not selected:
        failures = [f'- {entry["candidate"]["imagery"]}：{", ".join(entry.get("validation_errors", [])) or "闸门或渲染未通过"}' for entry in entries]
        (folder / "near-miss.md").write_text("# 未达标结果\n\n" + "\n".join(failures) + "\n")
    (folder / "index.md").write_text("# 运行结果\n\n" + ("\n".join(f"- [{path}]({Path(path).name})" for path in paths) if paths else "没有候选通过全部本地检查，见 near-miss.md。") + "\n\n公开查新未执行。\n")
    return paths


def run_pipeline(config: Config, brief: dict, library: Path, run_dir: Path, method: str = "transfer", repeats_seed: int = 0,
                 count: int | None = None, rounds: int | None = None, resume: bool = False) -> dict:
    brief = Brief.model_validate(brief).model_dump()
    summary_path = run_dir / "summary.json"
    if resume and summary_path.exists():
        return read_json(summary_path)
    if run_dir.exists() and any(run_dir.iterdir()) and not resume:
        raise ValueError(f"Output directory exists: {run_dir}. Use resume or a different run ID.")
    run_dir.mkdir(parents=True, exist_ok=True)
    write_json(run_dir / "s1-brief/brief.json", brief)
    write_json(run_dir / "config.snapshot.json", config.data)
    if not (run_dir / "state.json").exists():
        write_json(run_dir / "state.json", {"status": "running", "method": method, "seed": repeats_seed, "round": 0})
    client = ModelClient(config, run_dir)
    settings = config.section("generation")
    requested = count if count is not None else settings["batch_size"]
    maximum_rounds = rounds if rounds is not None else settings["rounds"]
    ranked = match_structures(client, brief, library, run_dir)
    if not ranked:
        summary = {"status": "no_result", "reason": "No library structure covers at least the minimum required relations.",
                   "method": method, "brief_id": brief["brief_id"], "seed": repeats_seed,
                   "requested": requested, "generated": 0, "eligible": 0, "model_calls": client.calls,
                   "cards": [], "rounds": 0, "prior_art_verdict": "not_checked"}
        write_cards(run_dir, [], brief, settings["target_cards"])
        write_json(summary_path, summary)
        write_json(run_dir / "state.json", summary)
        return summary
    mms = [read_json(file) for file in sorted((library / "mms").glob("*.json"))]
    reference_examples = read_json(library / "exemplars.json")
    entries = [read_json(file) for file in sorted((run_dir / "evaluated").glob("*.json"))]
    memory = [record for record in entries if not record.get("eligible")]
    taxonomy = Taxonomy()
    status = "running"
    completed_round = 0
    try:
        for round_index in range(maximum_rounds):
            completed_round = round_index + 1
            structure = ranked[round_index % min(len(ranked), settings["top_k"])]["structure"]
            if method == "transfer":
                structure = adapt_structure(client, brief, structure, mms, run_dir)
                if structure.get("adaptation_errors"):
                    raise InvalidOutput("Target adaptation failed: " + ", ".join(structure["adaptation_errors"]))
            print(f'[{method}][S3] {brief["brief_id"]} round={completed_round}, structure={structure["structure_id"]}', flush=True)
            batch_path = run_dir / "s3-generate" / f"round-{completed_round}.json"
            if batch_path.exists():
                batch = Candidates.model_validate(read_json(batch_path))
            else:
                payload = {"method": method, "brief": brief, "n": requested, "numeric_contract": numeric_contract(brief),
                           "allowed_domains": taxonomy.allowed(structure["excluded_domains"] if method == "transfer" else []),
                           "memory": [{"imagery": record["candidate"]["imagery"], "failures": record.get("validation_errors", []) + [key for key, value in record["gates"]["results"].items() if value.get("passed") is False]} for record in memory]}
                if method == "transfer":
                    payload["abstract_structure"] = {"abstract_description": structure["abstract_description"],
                                                     "relations": [{key: relation[key] for key in ("role", "relation_type", "channel")} for relation in structure["relations"]]}
                elif method == "reference":
                    payload["reference_examples"] = [entry for entry in reference_examples if entry["exemplar_id"] in structure["source_exemplars"]]
                batch = client.complete("generate", payload, Candidates, repeats_seed * 100 + round_index)
                write_json(batch_path, batch.model_dump())
            previous = list(entries)
            pending = []
            for candidate_index, candidate in enumerate(batch.candidates[:requested]):
                identifier = f"cand-r{completed_round}-01-{candidate_index + 1:03d}"
                evaluated = run_dir / "evaluated" / f"{identifier}.json"
                if evaluated.exists():
                    continue
                errors = validate_candidate(candidate, brief, structure if method == "transfer" else None, taxonomy)
                duplicate = any(similarity(candidate.imagery, entry["candidate"]["imagery"]) >= settings["dedupe_cos"] for entry in previous)
                if duplicate:
                    errors.append("duplicate_imagery")
                record = {"candidate_id": identifier, "candidate": candidate.model_dump(), "round": completed_round,
                          "structure_id": structure["structure_id"], "structure": structure, "validation_errors": errors,
                          "method": method, "source_refs": [item["source_ref"] for item in reference_examples
                                                           if item["exemplar_id"] in structure["source_exemplars"] and method != "direct"]}
                write_json(run_dir / "s3-generate/candidates" / f"{identifier}.json", record)
                previous.append(record)
                pending.append(record)

            def process(record: dict) -> dict:
                identifier = record["candidate_id"]
                candidate = Candidate.model_validate(record["candidate"])
                gate_path = run_dir / "s4-gate" / f"{identifier}.json"
                try:
                    print(f'[{method}][S4] {identifier}: {candidate.imagery}', flush=True)
                    render_dir = run_dir / "s5-render" / identifier
                    rendering = render_candidate(client, candidate, brief, render_dir)
                    decode_image = "preview-48.png" if settings.get("decode_size", 144) == 48 else "preview.png"
                    gates = read_json(gate_path) if gate_path.exists() else evaluate_candidate(client, candidate, brief, structure, mms, repeats_seed * 1000,
                                                                                              render_dir / decode_image, rendering)
                    write_json(gate_path, gates)
                    record.update(gates=gates, render=rendering,
                                  eligible=not record["validation_errors"] and gates["local_passed"] and rendering["passed"] and not rendering["glyph_fallback"])
                except InvalidOutput as error:
                    record.update(eligible=False, error=str(error), gates={"results": {}}, render={"passed": False})
                write_json(run_dir / "evaluated" / f"{identifier}.json", record)
                return record

            results = parallel_map(process, pending, config.section("llm")["concurrency"])
            entries.extend(results)
            memory.extend(record for record in results if not record["eligible"])
            with (run_dir / "memory.jsonl").open("w") as file:
                for record in memory:
                    file.write(json.dumps({"candidate_id": record["candidate_id"], "imagery": record["candidate"]["imagery"],
                                           "validation_errors": record["validation_errors"], "gate_results": record["gates"]}, ensure_ascii=False) + "\n")
            write_json(run_dir / "state.json", {"status": status, "round": completed_round, "method": method,
                                                "model_calls": client.calls, "updated_at": timestamp(), "seed": repeats_seed})
            if sum(record.get("eligible", False) for record in entries) >= settings["target_cards"]:
                break
    except BudgetExceeded:
        status = "budget_exceeded"
        entries = [read_json(file) for file in sorted((run_dir / "evaluated").glob("*.json"))]
    except InvalidOutput as error:
        status = "llm_invalid"
        write_json(run_dir / "generation-error.json", {"error": str(error)})
    eligible = sorted([entry for entry in entries if entry.get("eligible")],
                      key=lambda entry: (-entry["gates"]["results"]["G3"]["recovery"], entry["candidate_id"]))
    write_json(run_dir / "s6-review/ranking.json", {
        "policy": "deterministic blind-recovery ranking; four-persona and Elo review not implemented in pilot",
        "entries": [{"candidate_id": entry["candidate_id"], "rank": index + 1,
                     "recovery": entry["gates"]["results"]["G3"]["recovery"]} for index, entry in enumerate(eligible)]})
    cards = write_cards(run_dir, entries, brief, settings["target_cards"])
    if status == "running":
        status = "done" if cards else "no_result"
    summary = {"status": status, "method": method, "brief_id": brief["brief_id"], "seed": repeats_seed,
               "requested": requested * completed_round, "generated": len(entries), "eligible": sum(record.get("eligible", False) for record in entries),
               "model_calls": client.calls, "cards": cards, "rounds": completed_round,
               "prior_art_verdict": "not_checked", "model": config.section("llm")["model"],
               "evaluation_note": "All parsed candidates are decoded and rendered, including rejected ones, to expose selection effects."}
    write_json(summary_path, summary)
    write_json(run_dir / "state.json", summary)
    return summary


def experiment(config: Config, briefs: list[Path], library: Path, output: Path, repeats: int, count: int) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    matrix_path = output / "experiment-plan.json"
    signature = {"protocol_version": PROTOCOL_VERSION, "briefs": [read_json(path) for path in briefs], "repeats": repeats, "count": count, "config": config.data}
    if matrix_path.exists():
        plan = read_json(matrix_path)
        if read_json(output / "experiment-signature.json") != signature:
            raise ValueError("Existing experiment has different inputs or configuration; choose a new output directory.")
    else:
        plan = [{"brief": str(path.resolve()), "method": method, "repeat": repeat} for path in briefs
                for repeat in range(repeats) for method in config.section("experiment")["methods"]]
        random.Random(config.section("llm")["seed"]).shuffle(plan)
        write_json(matrix_path, plan)
        write_json(output / "experiment-signature.json", signature)
        write_json(output / "config.snapshot.json", config.data)
    conditions = []
    for condition in plan:
        brief = read_json(Path(condition["brief"]))
        directory = output / f'{brief["brief_id"]}-{condition["method"]}-s{condition["repeat"]}'
        try:
            summary = run_pipeline(config, brief, library, directory, condition["method"], condition["repeat"],
                                   count=count, rounds=config.section("experiment")["rounds"], resume=True)
        except PendingInference:
            continue
        conditions.append({"directory": directory.name, **summary})
        write_json(output / "conditions.json", conditions)
        generate_report(output)
    if not conditions:
        write_json(output / "conditions.json", [])
    return generate_report(output)


def wilson(successes: int, total: int) -> list[float]:
    if not total:
        return [0, 1]
    z = 1.96
    proportion = successes / total
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    radius = z * ((proportion * (1 - proportion) + z * z / (4 * total)) / total) ** 0.5 / denominator
    return [max(0, center - radius), min(1, center + radius)]


def write_calibration(output: Path, gallery: list[dict]) -> None:
    columns = ["method", "brief", "candidate_id", "imagery", "layout", "preview", "model_input", "model_primary_hits",
               "model_value_recovery", "model_narrative_recovery", "model_count_hits", "model_object_hits", "process_passed", "local_eligible",
               "human_element", "human_direction", "human_value_relation_ok", "human_narrative_ok", "human_notes"]
    with (output / "calibration.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for entry in gallery:
            results = entry.get("gates", {}).get("results", {})
            blind = results.get("G3", {})
            writer.writerow({"method": entry["method"], "brief": entry["brief"], "candidate_id": entry["candidate_id"],
                             "imagery": entry["candidate"]["imagery"], "layout": entry["candidate"].get("scene", {}).get("layout", ""),
                             "preview": f'{entry["path"]}/s5-render/{entry["candidate_id"]}/preview.png',
                             "model_input": blind.get("input", ""), "model_primary_hits": blind.get("primary_hits", ""),
                             "model_value_recovery": blind.get("recovery", ""), "model_narrative_recovery": blind.get("narrative_recovery", ""),
                             "model_count_hits": blind.get("count_exact_hits", ""), "model_object_hits": blind.get("object_hits", ""),
                             "process_passed": results.get("G5", {}).get("passed", ""), "local_eligible": entry.get("eligible", False)})


def generate_report(output: Path) -> dict:
    conditions = read_json(output / "conditions.json")
    groups: dict[str, list[dict]] = {}
    summaries: dict[str, list[dict]] = {}
    gallery = []
    for condition in conditions:
        method = condition["method"]
        entries = [read_json(file) for file in sorted((output / condition["directory"] / "evaluated").glob("*.json"))]
        brief = read_json(output / condition["directory"] / "s1-brief/brief.json")
        for entry in entries:
            entry["evaluation_metric"] = brief["metric"]
        groups.setdefault(method, []).extend(entries)
        summaries.setdefault(method, []).append(condition)
        for entry in entries:
            gallery.append({"method": method, "brief": condition["brief_id"], "path": condition["directory"], **entry})
    metrics = {}
    for method, entries in groups.items():
        requested = sum(item["requested"] for item in summaries[method])
        decoded = [entry for entry in entries if "G3" in entry.get("gates", {}).get("results", {})]
        accepted = sum(entry.get("eligible", False) for entry in entries)
        primary = sum(entry["gates"]["results"]["G3"]["primary_hits"] >= 1 for entry in decoded)
        samples = [sample for entry in decoded for sample in entry["gates"]["results"]["G3"]["samples"]]
        disagreements = sum(sample["primary_recovered"] != sample.get("lexical_agrees", sample["primary_recovered"]) for sample in samples)
        narrative = [entry["gates"]["results"]["G3"]["narrative_recovery"] for entry in decoded if entry["gates"]["results"]["G3"].get("narrative_recovery") is not None]
        decode_count = sum(len(entry["gates"]["results"]["G3"]["samples"]) for entry in decoded)
        decode_hits = sum(entry["gates"]["results"]["G3"]["primary_hits"] for entry in decoded)
        metric_as_element = sum(normalize(sample["reading"]["element"]) == normalize(entry["evaluation_metric"])
                                for entry in decoded for sample in entry["gates"]["results"]["G3"]["samples"])
        metrics[method] = {"requested": requested, "generated": len(entries), "valid": sum(not entry["validation_errors"] for entry in entries),
                           "decoded": len(decoded), "blind_primary_any_hit": primary,
                           "blind_primary_rate": primary / len(entries) if entries else 0,
                           "blind_primary_wilson95": wilson(primary, len(entries)),
                           "decode_inputs": sorted({entry["gates"]["results"]["G3"].get("input", "text") for entry in decoded}),
                           "primary_lexical_disagreements": disagreements,
                           "count_exact_hits": sum(entry["gates"]["results"]["G3"].get("count_exact_hits", 0) for entry in decoded),
                           "count_trials": sum(entry["gates"]["results"]["G3"].get("count_trials", 0) for entry in decoded),
                           "object_hits": sum(entry["gates"]["results"]["G3"].get("object_hits", 0) for entry in decoded),
                           "object_trials": sum(entry["gates"]["results"]["G3"].get("object_trials", 0) for entry in decoded),
                           "mean_narrative_recovery": sum(narrative) / len(narrative) if narrative else None,
                           "process_pass": sum(bool(entry["gates"]["results"].get("G5", {}).get("passed", False)) for entry in decoded),
                           "layouts": {layout: sum(entry["candidate"].get("scene", {}).get("layout", "none") == layout for entry in entries)
                                       for layout in sorted({entry["candidate"].get("scene", {}).get("layout", "none") for entry in entries})},
                           "decode_attempts": decode_count, "decode_hits": decode_hits,
                           "decode_trial_accuracy": decode_hits / decode_count if decode_count else 0,
                           "decoder_metric_as_element_errors": metric_as_element,
                           "mean_relation_recovery": sum(entry["gates"]["results"]["G3"]["recovery"] for entry in decoded) / len(entries) if entries else 0,
                           "numeric_render_pass": sum(entry.get("render", {}).get("passed", False) for entry in entries),
                           "glyph_fallbacks": sum(entry.get("render", {}).get("glyph_fallback", False) for entry in entries),
                           "accepted": accepted, "accepted_per_requested": accepted / requested if requested else 0,
                           "mean_surface_distance": sum(entry["gates"]["results"]["G2"]["surface_distance"] for entry in decoded) / len(entries) if entries else 0,
                           "model_calls": sum(item["model_calls"] for item in summaries[method])}
    snapshot = read_json(output / "config.snapshot.json") if (output / "config.snapshot.json").exists() else {}
    session_backend = snapshot.get("llm", {}).get("backend") == "session"
    result = {"protocol_version": PROTOCOL_VERSION, "metrics": metrics, "conditions_completed": len(conditions), "all_search_verdicts": "not_checked",
              "requested_model": snapshot.get("llm", {}).get("model"),
              "inference_backend": "session_model_tool" if session_backend else "http",
              "limitations": ["Small single-model pilot; the same requested model generates, decodes and judges in separate contexts.",
                              "Character n-gram distance is a lexical proxy, not a semantic originality score.",
                              "No online image collection, public novelty search or human study in this run; see decode_inputs for whether images were read.",
                              "Carrier match, exact visual counts and concrete object recognition are separate; no participant supplied exact metric values without a legend.",
                              "Relation recovery compares different self-declared mappings and is not a controlled cross-method measure.",
                              "Automatic decoder, judge and lexical guard can disagree; these scores require calibration against human labels.",
                              "Accepted fractions include selection and method-specific structure constraints; they do not prove transfer causes improvement."]}
    if session_backend:
        result["limitations"].append("Session inference is stage-batched; temperature, sampling seed, token usage and API billing are not exposed. model_calls counts consumed logical responses, not billed API calls.")
    write_json(output / "metrics.json", result)
    rows = ["|方法|请求/生成|输入规则有效|盲读输入|载体匹配|逐帧计数全对|物件识别|数值关系还原|叙事关系还原|过程检查|渲染通过|本地全部通过|判定与词面分歧|推理请求|",
            "|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for method, metric in metrics.items():
        narrative = "—" if metric["mean_narrative_recovery"] is None else f'{metric["mean_narrative_recovery"]:.2f}'
        rows.append(f'|{method}|{metric["requested"]}/{metric["generated"]}|{metric["valid"]}|{"/".join(metric["decode_inputs"]) or "—"}|{metric["blind_primary_any_hit"]}/{metric["generated"]}|'
                    f'{metric["count_exact_hits"]}/{metric["count_trials"]}|{metric["object_hits"]}/{metric["object_trials"]}|'
                    f'{metric["mean_relation_recovery"]:.2f}|{narrative}|{metric["process_pass"]}|{metric["numeric_render_pass"]}|{metric["accepted"]}|{metric["primary_lexical_disagreements"]}|{metric["model_calls"]}|')
    (output / "report.md").write_text("# 类比迁移真实模型试验\n\n" + "\n".join(rows) + "\n\n" +
                                      "\n".join("- " + limitation for limitation in result["limitations"]) +
                                      "\n\n所有候选（含失败项）见 [gallery.html](gallery.html)。指标原始数据见 metrics.json；人工校准表见 calibration.csv。\n")
    write_calibration(output, gallery)
    cards = []
    for index, entry in enumerate(gallery):
        candidate = entry["candidate"]
        directory = entry["path"] + "/s5-render/" + entry["candidate_id"]
        preview = directory + "/preview.png"
        detail = json.dumps({"validation": entry["validation_errors"], "gates": entry["gates"], "render": entry.get("render")}, ensure_ascii=False, indent=2)
        levels = read_json(output / entry["path"] / "s1-brief/brief.json")["value_range"]["levels"]
        image = f'<img class="level" src="{directory}/level-{levels // 2}.svg" data-directory="{directory}"><input type="range" min="0" max="{levels}" value="{levels // 2}" oninput="this.previousElementSibling.src=this.previousElementSibling.dataset.directory+\'/level-\'+this.value+\'.svg\'">' if (output / preview).exists() else "<p>未生成图形</p>"
        cards.append(f'<article data-method="{entry["method"]}"><small>{html.escape(entry["brief"])} · {entry["method"]} · {entry["candidate_id"]}</small><h2>{html.escape(candidate["imagery"])}</h2><p>{html.escape(candidate["visual_description"])}</p>{image}<p class="status">本地检查：{"通过" if entry.get("eligible") else "未通过"} · 查新未执行</p><details><summary>查看原始检查记录</summary><pre>{html.escape(detail)}</pre></details></article>')
    markup = '<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>类比迁移实验 · 全部候选</title><style>body{font:16px system-ui;background:#f3f1eb;color:#242424;margin:36px}h1{max-width:900px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:20px}article{padding:24px;background:white;border-radius:14px}small{color:#666}img.level{width:180px;height:180px;display:block;margin:auto}input{width:100%}pre{white-space:pre-wrap;font-size:12px}.status{font-size:14px;color:#92512e}nav{margin:24px 0}button{padding:10px;margin:4px}</style><h1>类比迁移实验：全部生成结果</h1><p>滑动查看指标从小到大的状态。包含失败候选；模型盲读和像素检查不能代替真人评测。展示放大图，实际48px图片与时间过程图保存在各候选目录。</p><nav>'
    markup += ''.join(f'<button onclick="document.querySelectorAll(\'article\').forEach(x=>x.hidden=\'{method}\'!==\'all\'&&x.dataset.method!==\'{method}\')">{method}</button>' for method in ["all", *groups])
    markup += '</nav><main>' + ''.join(cards) + '</main></html>'
    (output / "gallery.html").write_text(markup)
    return result
