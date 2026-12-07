import importlib.util
import json
import sys
from pathlib import Path

import pytest


def module():
    spec = importlib.util.spec_from_file_location('v21_recovery_test', Path(__file__).resolve().parents[1] / 'scripts/vlm-codegen-v21-recover.py')
    loaded = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = loaded
    spec.loader.exec_module(loaded)
    return loaded


def test_extract_preserves_exact_program_from_broken_schema_wrapper():
    recovery = module()
    code = 'import json\nvalue = "literal \\\\ path"\nprint(json.dumps({"result": value}))\n'
    expected = {'design_analysis': 'design', 'rendering_strategy': 'draw', 'asset_reuse': 'none',
                'code': code, 'limitations': ['one'], 'revision_notes': []}
    text = json.dumps({'properties': {key: {'type': 'string', 'value': value} for key, value in expected.items()}})[:-1]
    result, spans = recovery.extract_schema_values(text)
    assert result == expected
    assert json.loads(text[spans['code']['start']:spans['code']['end']]) == code


def test_recovery_refuses_ambiguous_fields():
    with pytest.raises(ValueError, match='ambiguous_or_missing'):
        module().extract_schema_values('{"design_analysis":{"value":"first"},"design_analysis":{"value":"second"}}')
