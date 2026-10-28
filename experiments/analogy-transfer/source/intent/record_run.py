"""Record local code/input provenance without inspecting authentication files."""
import hashlib,json,platform
from datetime import datetime,timezone
from pathlib import Path
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1];OUT=ROOT/'build/intent_transfer'
def main():
 OUT.mkdir(parents=True,exist_ok=True)
 files=list(HERE.glob('*.py'))+[HERE/'bundle.json',HERE/'research.json',HERE.parent/'codex_batch.py',HERE.parent/'run-intent-background.sh']
 record=dict(recorded_at=datetime.now(timezone.utc).isoformat(),python=platform.python_version(),files={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},scope='Code and declared input hashes; model settings and per-job usage are recorded by the worker. No credentials read.')
 (OUT/'run_manifest.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
 with (OUT/'launches.jsonl').open('a',encoding='utf-8') as f:f.write(json.dumps(record)+'\n')
if __name__=='__main__':main()
