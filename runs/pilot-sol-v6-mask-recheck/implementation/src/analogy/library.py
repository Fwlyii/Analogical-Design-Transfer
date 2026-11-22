from __future__ import annotations

from collections import Counter
from pathlib import Path

import jsonschema

from .core import Config, InvalidOutput, ModelClient, PendingInference, ROOT, Taxonomy, lexical_hits, load_vocab, read_json, similarity, write_json
from .models import Abstraction, Extraction, Guesses


def consensus(samples: list[dict], minimum_votes: int, requested: int) -> tuple[list[dict], float]:
    groups: list[dict] = []
    for sample_index, sample in enumerate(samples):
        for relation in sample["relations"]:
            matching = next((group for group in groups
                             if group["representative"]["relation_type"] == relation["relation_type"]
                             and group["representative"]["channel"] == relation["channel"]
                             and similarity(group["representative"]["target_attribute"], relation["target_attribute"]) >= 0.55), None)
            if matching is None:
                matching = {"representative": relation, "votes": set()}
                groups.append(matching)
            matching["votes"].add(sample_index)
    core_groups = {index for index, group in enumerate(groups) if len(group["votes"]) >= minimum_votes}
    if not core_groups:
        return [], 0.0
    scores = []
    for sample_index in range(requested):
        present = {index for index, group in enumerate(groups) if sample_index in group["votes"]}
        scores.append(len(present & core_groups) / len(present | core_groups))
    return [groups[index]["representative"] for index in sorted(core_groups)], sum(scores) / requested


def mask_surface(mms: dict) -> dict:
    terms = sorted(mms["source_surface"], key=len, reverse=True)

    def replace(text: str) -> str:
        for index, term in enumerate(terms):
            if len(term) >= 2:
                text = text.replace(term, f"对象{index + 1}")
        return text

    return {"target": mms["target"], "relations": [
        {**relation, "source_property": replace(relation["source_property"]),
         "target_attribute": replace(relation["target_attribute"])} for relation in mms["relations"]]}


def build_library(config: Config, output: Path, source: Path | None = None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    client = ModelClient(config, output)
    vocab, taxonomy = load_vocab(), Taxonomy()
    files = sorted((source or ROOT / "data/exemplars").glob("*.json"))
    files += sorted((ROOT / "data/exemplars-auto/accepted").glob("*.json"))
    exemplars = [read_json(path) for path in files]
    identifiers = [item["exemplar_id"] for item in exemplars]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Duplicate exemplar identifiers")
    write_json(output / "exemplars.json", exemplars)
    settings = config.section("library")
    errors = []
    for exemplar in exemplars:
        identifier = exemplar["exemplar_id"]
        print(f"[L2] {identifier}", flush=True)
        mms_path = output / "mms" / f"{identifier}.json"
        if mms_path.exists():
            mms = read_json(mms_path)
        else:
            samples = []
            pending_samples = 0
            for sample_index in range(settings["samples"]):
                path = output / "mms-samples" / identifier / f"{sample_index}.json"
                try:
                    if path.exists():
                        sample = Extraction.model_validate(read_json(path)).model_dump()
                    else:
                        sample = client.complete("extract", {"exemplar": exemplar, "relation_types": list(vocab.values()),
                                                 "domains": taxonomy.allowed([])}, Extraction, sample_index).model_dump()
                        write_json(path, sample)
                    if sample["source_domain"] not in taxonomy.subdomains:
                        raise ValueError("Invalid source domain")
                    if sample["target"] in vocab:
                        raise ValueError("Target must be a concept, not a relation type")
                    samples.append(sample)
                except PendingInference:
                    pending_samples += 1
                    continue
                except (InvalidOutput, ValueError) as error:
                    errors.append({"exemplar": identifier, "stage": "L2", "error": str(error)})
            if pending_samples:
                continue
            relations, agreement = consensus(samples, settings["consensus_min_votes"], settings["samples"])
            if agreement < settings["consistency_min"] or not relations:
                write_json(output / "needs-review" / f"{identifier}.json", {"samples": samples, "consistency": agreement})
                continue
            mms = {**samples[0], "target": Counter(item["target"] for item in samples).most_common(1)[0][0],
                   "source_domain": Counter(item["source_domain"] for item in samples).most_common(1)[0][0],
                   "source_surface": sorted({word for sample in samples for word in sample["source_surface"]}),
                   "exemplar_id": identifier, "source_ref": exemplar["source_ref"], "relations": relations,
                   "extraction_consistency": agreement}
            jsonschema.validate(mms, read_json(ROOT / "schemas/metaphor-mapping.schema.json"))
            write_json(mms_path, mms)
            (output / "needs-review" / f"{identifier}.json").unlink(missing_ok=True)
        completion_path = output / "abstract-state" / f"{identifier}.json"
        if completion_path.exists():
            continue
        print(f"[L3] {identifier}", flush=True)
        feedback = ""
        forbidden = mms["source_surface"]
        attempts = []
        for attempt in range(settings["abstract_attempts"]):
            try:
                draft = client.complete("abstract", {"mms": mask_surface(mms), "feedback": feedback,
                                                      "rule": "对象编号只是占位符，请使用单元、整体、位置等抽象名词概括。"}, Abstraction, attempt).model_dump()
                original_types = Counter((relation["relation_type"], relation["channel"]) for relation in mms["relations"])
                draft_types = Counter((relation["relation_type"], relation["channel"]) for relation in draft["relations"])
                hits = lexical_hits(draft["abstract_description"] + " ".join(item["role"] for item in draft["relations"]), forbidden)
                if hits or original_types != draft_types:
                    feedback = f"禁用词残留：{hits}；关系类型和通道必须与原结构保持一致。"
                    attempts.append({"draft": draft, "feedback": feedback})
                    continue
                guesses = client.complete("guess", {"abstract_description": draft["abstract_description"]}, Guesses, attempt).guesses
                reverse_hits = lexical_hits(" ".join(guesses), forbidden)
                structure = {"structure_id": "structure-" + draft.pop("structure_name"), **draft,
                             "source_exemplars": [identifier], "excluded_domains": [mms["source_domain"].split(".")[0]],
                             "leak_check": {"lexical_hits": [], "reverse_guesses": guesses, "passed": True}}
                jsonschema.validate(structure, read_json(ROOT / "schemas/relation-structure.schema.json"))
                structure["reverse_guess_warning"] = reverse_hits
                existing = sorted((output / "structures").glob("*.json"))
                match = next((path for path in existing if Counter((item["relation_type"], item["channel"]) for item in read_json(path)["relations"]) == draft_types
                              and similarity(read_json(path)["abstract_description"], structure["abstract_description"]) >= 0.85), None)
                if match:
                    old = read_json(match)
                    old["source_exemplars"] = sorted(set(old["source_exemplars"] + [identifier]))
                    old["excluded_domains"] = sorted(set(old["excluded_domains"] + structure["excluded_domains"]))
                    write_json(match, old)
                    structure_id = old["structure_id"]
                else:
                    structure_id = structure["structure_id"]
                    if (output / "structures" / f"{structure_id}.json").exists():
                        structure_id += "-" + identifier.removeprefix("ex-")
                        structure["structure_id"] = structure_id
                    write_json(output / "structures" / f"{structure_id}.json", structure)
                write_json(completion_path, {"structure_id": structure_id})
                break
            except PendingInference:
                break
            except (InvalidOutput, ValueError) as error:
                feedback = str(error)
                attempts.append({"feedback": feedback})
        else:
            write_json(output / "rejected-structures" / f"{identifier}.json", {"attempts": attempts})
    structures = [read_json(path) for path in sorted((output / "structures").glob("*.json"))]
    summary = {"exemplars": len(exemplars), "mms": len(list((output / "mms").glob("*.json"))),
               "structures": len(structures), "model_calls": client.calls, "errors": errors,
               "reverse_guess_policy": "warning_only: guessing the source does not establish copying",
               "embedding": "local character n-gram cosine, not semantic embedding"}
    write_json(output / "index.json", {"structures": structures, "summary": summary})
    (output / "build-log.md").write_text("# 建库记录\n\n```json\n" + __import__("json").dumps(summary, ensure_ascii=False, indent=2) + "\n```\n")
    return summary
