import json
from pathlib import Path
import re
import subprocess
import hashlib

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/editable-design-v28'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    records = []
    for selection in sorted(OUT.glob('*/selection.json')):
        folder = selection.parent
        selected = json.loads(selection.read_text())['selected']
        original = folder / selected / 'output/index.html'
        if (original.parent / 'editor.html').exists() or not original.exists():
            continue
        before = sha(original)
        adapted = folder / 'editor-adapter'
        adapted.mkdir(exist_ok=True)
        html = re.sub(r"(\bdata-(?:canvas-width|canvas-height|layer-id))='([^']*)'", lambda match: match[1] + '="' + match[2].replace('"', '&quot;') + '"', original.read_text())
        if (adapted / 'index.html').exists() and (adapted / 'index.html').read_text() != html:
            raise ValueError('editor_adapter_input_changed')
        (adapted / 'index.html').write_text(html)
        if not (adapted / 'render.png').exists():
            subprocess.run(['/tmp/pwenv/bin/python', str(ROOT / 'scripts/editable-design-v28-browser.py'), str(adapted / 'index.html'), str(folder / 'brief.json')], check=True, timeout=90, capture_output=True)
        identical = sha(adapted / 'render.png') == sha(original.parent / 'render.png')
        replay_identical = sha(adapted / 'render.png') == sha(folder / 'replay/output/render.png')
        same_audit = json.loads((adapted / 'browser-audit.json').read_text()) == json.loads((original.parent / 'browser-audit.json').read_text())
        if not same_audit or not (identical or replay_identical):
            raise ValueError('editor_attribute_adapter_changed_pixels: ' + folder.name)
        result = subprocess.run(['/tmp/eleme-tools/node-v22.16.0-linux-x64/bin/node', str(ROOT / 'runs/editable-design-v27/upstream/skills/editable-design/scripts/wire-editor.mjs'), str(adapted / 'index.html')], check=False, timeout=60, capture_output=True, text=True)
        records.append({'task': folder.name, 'reason': 'author_regex_requires_double_quoted_canvas_and_layer_attributes', 'operation': 'normalize_only_canvas_width_height_and_layer_id_attribute_quotes_in_separate_copy', 'source_unchanged': before == sha(original), 'render_png_byte_identical_to_first': identical, 'render_png_byte_identical_to_existing_replay': replay_identical, 'browser_audit_identical': same_audit, 'initial_adapter_check': 'first-render byte equality rejected; existing original-source replay comparison then added as an explicit diagnostic, without changing experimental metrics', 'editor_wired': result.returncode == 0, 'stdout': result.stdout, 'stderr': result.stderr, 'additional_api_calls': 0})
    (OUT / 'editor-recovery.json').write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(json.dumps(records, ensure_ascii=False))


if __name__ == '__main__':
    main()
