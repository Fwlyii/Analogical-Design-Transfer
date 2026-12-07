import copy
import importlib.util
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('scene_v29', ROOT / 'scripts/scene-data-v29.py')
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


def fixture():
    task = {'labels': ['甲', '乙'], 'values': [100, 50], 'title': '实验', 'display_source': '来源', 'scale_max': 100}
    observation = copy.deepcopy(MODULE.OBS_EXAMPLE)
    observation['rows'] = [dict(label='甲', start=[100, 800], end=[100, 400], printed_value=100, identifiable=True, evidence='可见'), dict(label='乙', start=[300, 800], end=[300, 600], printed_value=50, identifiable=True, evidence='可见')]
    observation['readable_text'] = ['实验', '来源']
    return task, observation


def test_good_observation():
    task, observation = fixture()
    assert MODULE.score(observation, task)['joint_pass']


@pytest.mark.parametrize('fault', ['stale_number', 'wrong_shape', 'duplicate', 'unknown', 'occlusion', 'bad_design', 'out_of_bounds', 'nan', 'missing_title'])
def test_rejects_false_success(fault):
    task, observation = fixture()
    if fault == 'stale_number':
        observation['rows'][1]['printed_value'] = 49
    elif fault == 'wrong_shape':
        observation['rows'][1]['end'] = [300, 410]
    elif fault == 'duplicate':
        observation['rows'][1]['label'] = '甲'
    elif fault == 'unknown':
        observation['rows'][1]['start'] = None
    elif fault == 'occlusion':
        observation['severe_occlusion_or_missing'] = True
    elif fault == 'bad_design':
        observation['severe_visual_damage'] = True
    elif fault == 'out_of_bounds':
        observation['rows'][1]['end'] = [300, -10]
    elif fault == 'nan':
        observation['rows'][1]['end'] = [300, float('nan')]
    else:
        observation['readable_text'] = ['来源']
    assert not MODULE.score(observation, task)['joint_pass']


def test_variants_keep_scale_and_input():
    task, _ = fixture()
    task['values'] = [100, 50, 25]
    original = copy.deepcopy(task)
    variants = MODULE.variants(task)
    assert task == original
    assert variants['half_max']['values'] == [50, 50, 25]
    assert variants['rotate']['values'] == [25, 100, 50]
    assert all(item['scale_max'] == 100 for item in variants.values())


def test_scene_record_is_not_pixel_truth(tmp_path):
    task, _ = fixture()
    scene = {'items': [{'label': label, 'value': value, 'value_text': str(value), 'start': [100 + index*200, 800], 'end': [100 + index*200, 800-value*4], 'text_box': [50 + index*200, 850, 180 + index*200, 900]} for index, (label, value) in enumerate(zip(task['labels'], task['values']))], 'asset_uses': [{'asset': 'asset0.png'}], 'relations': []}
    (tmp_path / 'scene.json').write_text(json.dumps(scene))
    result = MODULE.audit_scene(tmp_path, task)
    assert result['pass']
    assert result['evidence'] == 'model_self_report_not_final_pixel_truth'
    scene['items'][1]['value_text'] = '10'
    (tmp_path / 'scene.json').write_text(json.dumps(scene))
    assert not MODULE.audit_scene(tmp_path, task)['pass']
