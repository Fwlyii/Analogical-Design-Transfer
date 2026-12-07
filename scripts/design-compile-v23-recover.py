from __future__ import annotations

import importlib.util
import json
import math
import shutil
from pathlib import Path
from typing import Literal

from PIL import Image, ImageDraw, ImageFont
from pydantic import Field

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('compile_v23', ROOT / 'scripts/design-compile-v23.py')
pilot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pilot)
from chartmeta.design_compile import AssetSpec, CompilePlan, prepare_assets
from chartmeta.image_api import save_record


class RecoveredAsset(AssetSpec):
    role: Literal['object', 'texture', 'label_plate', 'data_carrier', 'label']


class RecoveredPlan(CompilePlan):
    assets: list[RecoveredAsset] = Field(min_length=1, max_length=32)


def main():
    pilot.prepare()
    job = 'b-landuse-directlib1-r1'
    folder = pilot.OUT / 'samples' / job
    recovery = pilot.OUT / 'recovery/land-plan-count'
    recovery.mkdir(parents=True, exist_ok=True)
    call_path = pilot.OUT / 'calls/plan' / (job + '-plan-first.json')
    record = pilot.read(call_path)
    answer = json.loads(record['answer'])
    recovered = RecoveredPlan.model_validate(answer)
    assert len(recovered.assets) == 29
    assert recovered.model_dump() == answer
    shutil.copy2(call_path, recovery / 'original-call.json')
    shutil.copy2(folder / 'failure.json', recovery / 'original-failure.json')
    save_record(recovery / 'recovery.json', {
        'reason': '29 assets exceeded hidden cap24 and descriptive roles data_carrier/label were outside hidden enum; example prompt did not expose these constraints',
        'recovery': 'accept unchanged complete plan with local cap32 and two metadata roles; use original reserved review/code calls',
        'answer_content_unchanged': True, 'initial_request_repeated': False,
        'original_source_coordinates_not_adjusted': True,
        'usage_and_returned_model': 'not recorded by client after validation failure; not invented'})
    first = folder / 'plan/first'
    first.mkdir(parents=True, exist_ok=True)
    save_record(first / 'response.json', answer)
    segmenter = pilot.SamSegmenter(pilot.SOURCE / 'runtime/models/sam2/sam2.1-hiera-small')
    inpainter = pilot.LamaInpainter(pilot.SOURCE / 'runtime/models/lama/LaMa-ONNX/lama_fp32.onnx')
    asset_dir = folder / 'assets/first'
    print('RECOVER ASSETS', job, flush=True)
    manifest = prepare_assets(folder / 'A/render.png', recovered, asset_dir, segmenter, inpainter, pilot.FONT)
    sheet = Image.new('RGB', (1200, max(1100, math.ceil(len(manifest['assets']) / 4) * 180)), '#ededed')
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype(str(pilot.FONT), 15)
    for index, filename in enumerate(['background.png', 'texture_clean.png']):
        image = Image.open(asset_dir / filename).convert('RGB')
        image.thumbnail((370, 505))
        draw.text((5, index * 550 + 5), filename, fill='black', font=font)
        sheet.paste(image, (5, index * 550 + 30))
    for index, asset in enumerate(manifest['assets']):
        left, top = 385 + (index % 4) * 200, (index // 4) * 180
        draw.text((left, top), asset['id'], fill='black', font=font)
        image = Image.open(asset_dir / asset['path']).convert('RGBA')
        image.thumbnail((190, 150))
        tile = Image.new('RGBA', image.size, '#777777')
        tile.alpha_composite(image)
        sheet.paste(tile.convert('RGB'), (left, top + 25))
    sheet.thumbnail((1200, 1200))
    sheet.save(asset_dir / 'sheet.png')
    target = folder / 'plan/revised'
    target.mkdir(parents=True, exist_ok=True)
    if (target / 'response.json').exists():
        revised = pilot.read(target / 'response.json')
    else:
        prompt = pilot.plan_revision_prompt(folder, answer, asset_dir)
        prompt += '\n接口说明补充：assets最多24项，erasures最多24项；asset.role只允许object、texture、label_plate。所有box和polygon为完整1024×1536原图像素，不能使用缩略附件坐标。之前回答保留不改，请在本次预留的修订中核对坐标与实际素材。不得人工修图。'
        (target / 'prompt.txt').write_text(prompt)
        print('RECOVER PLAN REVIEW', job, flush=True)
        revised = pilot.client(pilot.OUT / 'calls/plan').complete(job + '-plan-revised', prompt, CompilePlan,
            images=[folder / 'A/vision.png', asset_dir / 'sheet.png'], max_tokens=12000, example=pilot.PLAN_EXAMPLE)
        save_record(target / 'response.json', revised)
    pilot.build_assets(job, 'revised', revised, segmenter, inpainter)
    if revised['ready_for_codegen']:
        assets = pilot.read(folder / 'assets/revised/manifest.json')
        status = pilot.generate_code(job, 'first', revised, assets)
        if status.get('render_success'):
            pilot.counterfactual(job, 'first')
        pilot.generate_code(job, 'refined', revised, assets)
    else:
        save_record(folder / 'skipped.json', {'reason': 'asset_plan_not_ready', 'issues': revised['asset_issues']})
    pilot.report()


if __name__ == '__main__':
    main()
