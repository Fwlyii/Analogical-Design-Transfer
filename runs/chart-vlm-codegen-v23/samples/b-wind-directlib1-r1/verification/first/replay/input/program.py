import json
from pathlib import Path
from decimal import Decimal
import numpy as np
from PIL import Image, ImageDraw

INPUT = Path('/input')
ASSETS = INPUT / 'assets'
OUTPUT = Path('/output')
OUTPUT.mkdir(parents=True, exist_ok=True)
SIZE = (1199, 1312)

def write_json(name, obj):
    (OUTPUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')

def load_image(path, mode):
    with Image.open(path) as im:
        if im.size != SIZE:
            raise ValueError(str(path) + '尺寸不是1199×1312')
        return im.convert(mode)

def number_text(value):
    text = format(Decimal(str(value)), 'f')
    if '.' in text:
        text = text.rstrip('0').rstrip('.')
    return text if text else '0'

brief = json.loads((INPUT / 'brief.json').read_text(encoding='utf-8'))
if 'labels' not in brief and isinstance(brief.get('data'), dict):
    brief = brief['data']
labels = [str(item) for item in brief['labels']]
values = [float(item) for item in brief['values']]
if not labels or len(labels) != len(values):
    raise ValueError('labels与values必须非空且长度一致')
if not np.all(np.isfinite(values)) or min(values) < 0:
    raise ValueError('values必须为有限非负数')
original = load_image(INPUT / 'design.png', 'RGB')
background = load_image(ASSETS / 'background.png', 'RGB')
texture = load_image(ASSETS / 'texture_clean.png', 'RGBA')
permission_image = load_image(ASSETS / 'allowed_edit.png', 'L')
permission = np.asarray(permission_image) == 255

protected = Image.new('L', SIZE, 0)
painter = ImageDraw.Draw(protected)
for box in [(0, 0, 870, 620), (0, 620, 620, 780), (0, 780, 360, 852), (0, 1203, 1199, 1227), (0, 1280, 1199, 1312), (775, 1203, 1199, 1279)]:
    left, top, right, bottom = box
    painter.rectangle((left, top, right - 1, bottom - 1), fill=255)
permission &= np.asarray(protected) == 0

required_cleanup = Image.new('L', SIZE, 0)
painter = ImageDraw.Draw(required_cleanup)
painter.polygon([(0, 1058), (120, 1027), (216, 1000), (319, 969), (438, 928), (572, 866), (730, 760), (823, 666), (918, 571), (986, 469), (1053, 422), (1127, 403), (1198, 395), (1198, 1111), (1080, 1143), (930, 1166), (740, 1182), (570, 1189), (380, 1173), (210, 1156), (0, 1138)], fill=255)
for box in [(48, 1051, 113, 1139), (136, 1035, 205, 1131), (239, 1014, 309, 1120), (350, 980, 423, 1095), (470, 938, 558, 1072), (591, 875, 726, 1035), (760, 798, 915, 994), (956, 747, 1179, 978), (39, 1235, 765, 1272)]:
    painter.rectangle(box, fill=255)
source_array = np.asarray(original)
background_array = np.asarray(background)
changed_by_background = np.any(source_array != background_array, axis=2)
blocked_cleanup = (np.asarray(required_cleanup) > 0) & (~permission) & changed_by_background
blocked_count = int(np.count_nonzero(blocked_cleanup))

limitations = [
    '当前资产计划明确未通过代码重组验收，不能将其自动升级为ready_for_codegen=true。',
    '固定线性绘图区与保护区域在values逆序运行时冲突；不能移动、遮掉或裁短高值后仍声称比例成立。',
    '现有草地遮挡与固定零基线的连续可见性尚未同时成立。',
    '2024风机资产边界被裁切，缺少可自由移动的完整主体。',
    '本输出未绘制新数据载体，也未通过比例误差检查；空遮罩和零measure准确表示没有实际可见载体。',
    'text.json没有标签记录，因为本输出未实际绘制动态数值；运行时数据仅记录在notes.json。'
]
if blocked_count:
    render = original.copy()
    limitations.append('旧标注或载体清除区中有' + str(blocked_count) + '个需要修改的像素位于许可之外，无法同时清除旧内容并保留保护区；本次保留原稿，旧图数字不得视作当前数据。')
    render_state = 'original_retained_due_to_cleanup_permission_conflict'
else:
    result = source_array.copy()
    result[permission] = background_array[permission]
    render = Image.fromarray(result, 'RGB')
    render_state = 'minimal_background_cleanup_without_data_carrier'
render.save(OUTPUT / 'render.png')

raster_items = []
geometry_items = []
for index, (label, value) in enumerate(zip(labels, values)):
    name = 'carrier-' + str(index) + '.png'
    Image.new('L', SIZE, 0).save(OUTPUT / name)
    raster_items.append({'label': label, 'encoding': 'height', 'mask': name})
    geometry_items.append({'label': label, 'value': value, 'encoding': 'height', 'measure': 0, 'description': '未绘制；全画布mask为空，没有可测量的数据载体。0是实际可见高度，不是该数据值的比例编码。'})
write_json('raster.json', {'items': raster_items})
write_json('geometry.json', {'items': geometry_items})
write_json('text.json', {'items': []})

asset_ids = ['carrier_texture', 'foreground_grass'] + ['turbine_' + label for label in labels]
asset_inventory = []
for asset_id in asset_ids:
    choices = [ASSETS / (asset_id + '-clean.png'), ASSETS / (asset_id + '.png')]
    existing = [str(path.relative_to(INPUT)) for path in choices if path.exists()]
    asset_inventory.append({'id': asset_id, 'existing_files': existing, 'used_for_composition': False})
output_array = np.asarray(render)
protected_unchanged = bool(np.array_equal(output_array[~permission], source_array[~permission]))
write_json('notes.json', {
    'status': 'blocked',
    'render_state': render_state,
    'ready_for_codegen': False,
    'data_encoding_complete': False,
    'proportional_error_check_passed': False,
    'canvas': list(SIZE),
    'protected_pixels_unchanged': protected_unchanged,
    'blocked_cleanup_pixels': blocked_count,
    'runtime_data': [{'label': label, 'value': value, 'formatted_value': number_text(value)} for label, value in zip(labels, values)],
    'unit': brief.get('unit', ''),
    'texture_clean_size': list(texture.size),
    'assets': asset_inventory,
    'limitations': limitations,
    'required_resolution': [
        '提供与三组运行数据均兼容的绘图许可，或允许在同一许可区域内重新确定所有年份共用的绘图区。',
        '提供已验收的载体纹理、草地透明遮挡层和背景修复结果。',
        '明确允许省略裁切大风机，或提供完整源资产。',
        '允许为统一可见零基线局部调整草地遮挡关系。'
    ]
})
