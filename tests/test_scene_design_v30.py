import importlib.util
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location('scene_design_v30', Path(__file__).resolve().parents[1] / 'scripts/scene-design-v30.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def test_complete_json_can_be_recovered_without_changing_source():
    answer = '说明\n{"rationale":"好", "python_source":"print(123)", "limitations":[]}\n结束'
    assert MODULE.recover_json(answer, MODULE.BASE.Program)['python_source'] == 'print(123)'


def test_truncated_and_ambiguous_answers_are_not_repaired():
    with pytest.raises(ValueError):
        MODULE.recover_json('{"rationale":"好", "python_source":"print(123)', MODULE.BASE.Program)
    with pytest.raises(ValueError):
        MODULE.recover_json('{"rationale":"a", "python_source":"one", "limitations":[]} '
                            '{"rationale":"b", "python_source":"two", "limitations":[]}', MODULE.BASE.Program)


def test_thousands_numbers_are_validated_not_blindly_stripped():
    assert MODULE.numeric('5,605.2') == 5605.2
    for text in ['5,60.2', '1,2,3', 'NaN', 'Infinity']:
        with pytest.raises(ValueError):
            MODULE.numeric(text)


def test_fractional_design_score_and_formatted_number():
    observation = dict(MODULE.BASE.OBS_EXAMPLE)
    observation.update(composition=4.25, texture_quality=4.1, integration=4.2, visual_appeal=4.3, scene_expression=4.4)
    observation['rows'] = [dict(observation['rows'][0], printed_value='5,605.2')]
    validated = MODULE.Observation.model_validate(observation)
    assert validated.composition == 4.25
    assert validated.rows[0].printed_value == 5605.2
