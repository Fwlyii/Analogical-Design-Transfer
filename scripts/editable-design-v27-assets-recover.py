import importlib.util
from pathlib import Path
import subprocess
import sys

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('editable_v27', ROOT / 'scripts/editable-design-v27.py')
runner = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = runner
spec.loader.exec_module(runner)
runner.prepare()
plan = runner.read(runner.OUT / 'plan.json')
runner.save_record(runner.OUT / 'asset-recovery.json', {
    'reason': 'author_matting_CLI_requires_input_flag_not_positional_argument',
    'frozen_implementation_unchanged': True,
    'existing_successful_requests_reused': True,
    'new_image_calls_allowed': 'only_the_original_unexecuted_wind_slot',
})
for name in ['solar', 'wind']:
    prompt = plan['shared_style'] + '\n' + plan[name + '_prompt'] + '\nOne isolated complete subject only. Flat solid #00FF00 background. No green subject parts, text, numbers, cast shadow or additional icons.'
    folder = runner.OUT / 'assets' / name
    runner.image_call('v27-' + name, prompt, folder)
    asset = folder / 'transparent.png'
    if not asset.exists():
        subprocess.run([str(runner.PYTHON), str(runner.UPSTREAM / 'scripts/remove-chroma-key.py'), '--input', str(folder / 'raw.png'), '--out', str(asset), '--key-color', '#00ff00', '--despill'], check=True)
    with Image.open(asset) as image:
        bounds = image.getbbox()
        if bounds is None:
            raise ValueError('empty_asset')
        image.crop(bounds).save(folder / 'cropped.png')
    runner.save_record(folder / 'preparation.json', {'method': 'unmodified_author_chroma_key_script_then_alpha_bbox_crop', 'crop': list(bounds), 'input_sha256': runner.sha(folder / 'raw.png')})
    runner.preview(folder / 'cropped.png', folder / 'asset.preview.jpg')
