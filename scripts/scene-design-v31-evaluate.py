from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('v31', ROOT / 'scripts/scene-design-v31.py')
RUN = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUN)
BASE, PREVIOUS, OUT, OLD = RUN.BASE, RUN.PREVIOUS, RUN.OUT, RUN.OLD
SELECTED = {'water': 'r03', 'wind': 'r04'}


class StructureObservation(PREVIOUS.Observation):
    target_structure_confirmed: bool
    structure_evidence: str


def image_path(task, method, variant):
    if method == 'direct':
        return OLD / task / 'concept/preview.jpg'
    if method == 'v30_c':
        return OLD / task / 'c/first/output/preview.jpg'
    return OUT / task / SELECTED[task] / variant / 'output/preview.jpg'


def freeze():
    files = [ROOT / 'docs/73-scene-design-v31-development.md', Path(__file__), ROOT / 'scripts/scene-design-v31.py']
    files.extend(sorted((ROOT / 'scripts/scene-design-v31').glob('*.py')))
    files.extend(sorted((OUT / 'resources').iterdir()))
    for task, candidate in SELECTED.items():
        files.extend(sorted((OUT / task / candidate / 'original/input').iterdir()))
        files.extend([image_path(task, method, 'original') for method in ['direct', 'v30_c', 'v31']])
        RUN.save(OUT / task / 'selection.json', {'selected': candidate, 'selection_basis': 'local visual review plus one development critique of r02; selected before final scoring', 'authorship': 'Codex authored and revised code using v30 generated assets'})
    hashes = {str(path.relative_to(ROOT)): BASE.sha(path) for path in files}
    path = OUT / 'final-freeze.json'
    if path.exists():
        if BASE.read(path)['hashes'] != hashes:
            raise ValueError('Final inputs changed after freeze')
    else:
        RUN.save(path, {'selected': SELECTED, 'hashes': hashes, 'extra_remote_image_calls': 0, 'development_vlm_calls': 2, 'final_vlm_plan': 10})


def evaluate():
    freeze()
    order = [('wind', 'v30_c', 'original'), ('water', 'direct', 'original'), ('wind', 'v31', 'original'), ('water', 'v30_c', 'original'), ('wind', 'direct', 'original'), ('water', 'v31', 'original'), ('water', 'v31', 'half_max'), ('wind', 'v31', 'rotate'), ('wind', 'v31', 'half_max'), ('water', 'v31', 'rotate')]
    RUN.save(OUT / 'evaluation/order.json', [{'name': f'sample-{index + 1:02d}', 'task': task, 'method': method, 'variant': variant, 'image_sha256': BASE.sha(image_path(task, method, variant))} for index, (task, method, variant) in enumerate(order)])
    results = []
    for index, (task, method, variant) in enumerate(order):
        brief = BASE.read(OLD / task / 'c/first/input/brief.json')
        if variant != 'original':
            brief = BASE.variants(brief)[variant]
        folder = OUT / 'evaluation'
        (folder / 'calls').mkdir(exist_ok=True)
        (folder / 'offline-recovery').mkdir(exist_ok=True)
        prompt = f'''独立观察这张信息设计。只看画面，不推测它的制作方法，也不与没有看到的图片比较。
类别顺序：{json.dumps(brief['labels'], ensure_ascii=False)}。目标场景：{brief['scene']}。目标风格：{brief['style']}。
先逐项定位可见零点和定量上边界，再转录数字。绝不可根据印刷数字反推出端点。坐标统一0到1000，左上(0,0)，右下(1000,1000)。start是共同零点，end是液面/台面，玻璃盖、反光、风机和阴影不能算高度。看不清写null并identifiable=false，正确转录小数与千分位。每个类别须有一行。
额外结构规则：用水图应为等尺寸容器、水体可见且与内壁贴合，曲面液面以中央后缘为顶点，内底中央为零点；极小值不能消失或人为放大。风电图必须每个年份的数据点处确有可见的水平踏面，相邻台面有级差或圆滑连接，普通斜坡折线不符合。年份应按真实时间间距。请在target_structure_confirmed单独判断这些条件并给出具体structure_evidence；不要因配色漂亮而忽略缺失的台阶。
完整转录标题、单位、来源、类别和值等readable_text。评价遮挡、主体畸变、廉价拼贴和主题表达；composition/texture_quality/integration/visual_appeal/scene_expression取1到5，可有小数。不要因为数据整齐就给美观满分。明确defects和uncertainty，不提修改建议。这是一张图的检查，没有要求任何方法胜出。'''
        example = dict(BASE.OBS_EXAMPLE, target_structure_confirmed=True, structure_evidence='具体可见形状证据')
        observation = PREVIOUS.complete(folder, f'sample-{index + 1:02d}', prompt, StructureObservation, example, [image_path(task, method, variant)], tokens=5500)
        score = BASE.score(observation, brief)
        score['target_structure_confirmed'] = observation['target_structure_confirmed']
        if not observation['target_structure_confirmed']:
            score['errors'].append('target_structure_not_confirmed')
            score['data_pass'] = False
            score['joint_pass'] = False
        record = {'sample': f'sample-{index + 1:02d}', 'task': task, 'method': method, 'variant': variant, 'score': score}
        results.append(record)
        RUN.save(OUT / 'evaluation/results.json', results)
        print(json.dumps(record, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    evaluate()
