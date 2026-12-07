"""Retrospective audit of fixed v18 pairs, without relaxing their acceptance rules."""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from chartmeta.preservation_gate import decide_repair

SOURCE = ROOT / 'runs/chart-code-value-v18'
OUT = ROOT / 'runs/chart-preserve-v24'


def read(path):
    return json.loads(path.read_text())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    old_summary = OUT / 'summary.json'
    if old_summary.exists() and read(old_summary).get('accepted_repairs', 0):
        archive = OUT / 'superseded'
        archive.mkdir(exist_ok=True)
        shutil.copy2(old_summary, archive / 'invalid-average-error-gate.json')
    old_contact = OUT / 'accepted-repairs.jpg'
    if old_contact.exists():
        old_contact.rename(OUT / 'unverified-candidates.jpg')
    rows = []
    for sample in read(SOURCE / 'manifest.json')['samples']:
        job = sample['job_id']
        original = SOURCE / 'samples' / job / 'A/raw.png'
        brief = SOURCE / 'samples' / job / 'brief.json'
        if digest(original) != sample['image_sha256'] or digest(brief) != sample['brief_sha256']:
            raise ValueError('source_hash_changed:' + job)
        record = read(SOURCE / 'code' / job / 'result.json')
        candidate = SOURCE / 'code' / job / 'corrected.png'
        folder = OUT / 'samples' / job
        for arm in ['A', 'C']:
            (folder / arm).mkdir(parents=True, exist_ok=True)
            shutil.copy2(original, folder / arm / 'raw.png')
        shutil.copy2(brief, folder / 'brief.json')
        if candidate.exists():
            (folder / 'candidate').mkdir(exist_ok=True)
            shutil.copy2(candidate, folder / 'candidate/raw.png')
        decision = decide_repair(record)
        assert not decision.accepted
        rows.append({'job_id': job, 'original_status': record['status'],
                     'candidate_available': candidate.exists(), 'accepted': False,
                     'output': 'original', 'decision': decision.mode, 'reasons': list(decision.reasons),
                     'source_self_measurement_only': {name: record.get(name) for name in
                         ['error_before', 'error_after', 'changed_share', 'outside_identical', 'self_check']},
                     'original_sha256': digest(original), 'output_sha256': digest(folder / 'C/raw.png'),
                     'candidate_sha256': digest(candidate) if candidate.exists() else None})
    old_results = read(SOURCE / 'summary.json')
    summary = {'kind': 'retrospective_audit_not_new_repair_experiment', 'sample_count': len(rows),
               'candidate_count': sum(row['candidate_available'] for row in rows), 'accepted_repairs': 0,
               'independent_repair_review': 'not_run', 'remote_calls_added': 0,
               'original_status_counts': dict(Counter(row['original_status'] for row in rows)),
               'historical_v18_results_not_new_evidence': old_results['summary'], 'rows': rows}
    (OUT / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({name: summary[name] for name in ['kind', 'sample_count', 'candidate_count', 'accepted_repairs']}))


if __name__ == '__main__':
    main()
