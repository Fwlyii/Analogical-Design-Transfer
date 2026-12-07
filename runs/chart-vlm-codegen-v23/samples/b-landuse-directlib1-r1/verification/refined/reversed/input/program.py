import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = Path('/input')
OUT = Path('/output')
ASSETS = ROOT / 'assets'
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1024, 1536
FONT = '/fonts/NotoSansCJKsc-Regular.otf'

def save_json(name, obj):
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding='utf-8')

brief = json.loads((ROOT / 'brief.json').read_text(encoding='utf-8'))
if isinstance(brief, dict) and 'labels' not in brief and isinstance(brief.get('brief'), dict):
    brief = brief['brief']
labels = brief.get('labels')
values = brief.get('values')
if not isinstance(labels, list) or not isinstance(values, list) or len(labels) != 6 or len(values) != 6:
    raise ValueError('brief.json 必须提供六项 labels 和 values')
labels = [str(x) for x in labels]
values = [float(x) for x in values]
if any(not math.isfinite(v) or v < 0 for v in values):
    raise ValueError('values 必须是有限非负数')
original = Image.open(ROOT / 'design.png').convert('RGB')
if original.size != (W, H):
    raise ValueError('原稿必须为 1024×1536；禁止通过拉伸纠正坐标')

edit_regions = [
    [(20,309),(332,309),(332,249),(917,249),(1014,767),(20,767)],
    [(31,768),(753,768),(753,743),(972,743),(997,1120),(31,1120)],
    [(43,1114),(362,1114),(362,1390),(43,1390)],
    [(397,1131),(648,1131),(648,1374),(397,1374)],
    [(671,1174),(835,1174),(835,1354),(671,1354)],
    [(850,1189),(982,1189),(982,1335),(850,1335)]
]
plan_permission = Image.new('L', (W,H), 0)
pd = ImageDraw.Draw(plan_permission)
for polygon in edit_regions:
    pd.polygon(polygon, fill=255)
pd.rectangle((0,0,W-1,244), fill=0)
pd.rectangle((0,1393,W-1,H-1), fill=0)
permission_file = ASSETS / 'allowed_edit.png'
if not permission_file.exists():
    raise FileNotFoundError('缺少 allowed_edit.png，不能确认编辑许可')
permission_image = Image.open(permission_file)
if permission_image.size != (W,H):
    raise ValueError('allowed_edit.png 必须与原稿同尺寸')
permission = (np.asarray(permission_image.convert('L')) > 127) & (np.asarray(plan_permission) > 127)

asset_ids = ['land_plot_lamb','land_plot_beef','land_plot_cheese','land_plot_chocolate','land_plot_pork','land_plot_tofu','label_lamb','label_beef','label_cheese','label_chocolate','label_pork','label_tofu','sheep_flock','cow_herd','cheese_food','chocolate_food','pork_food','tofu_food','tree_large_upper','tree_large_lower']
asset_inventory = []
for filename in ['background.png','texture_clean.png'] + [name + suffix for name in asset_ids for suffix in ['.png','-clean.png']]:
    path = ASSETS / filename
    if path.exists():
        try:
            with Image.open(path) as image:
                image.load()
                asset_inventory.append({'file':filename,'size':list(image.size),'mode':image.mode,'composited':False})
        except Exception as exc:
            asset_inventory.append({'file':filename,'error':str(exc),'composited':False})
    else:
        asset_inventory.append({'file':filename,'missing':True,'composited':False})

slots = [
    {'category':[183,327,311,375], 'number':[159,379,312,434], 'category_size':39, 'number_size':52},
    {'category':[185,788,311,831], 'number':[164,838,312,890], 'category_size':38, 'number_size':50},
    {'category':[179,1135,273,1171], 'number':[175,1173,273,1217], 'category_size':29, 'number_size':38},
    {'category':[480,1152,596,1186], 'number':[505,1188,595,1231], 'category_size':27, 'number_size':36},
    {'category':[750,1196,817,1226], 'number':[749,1228,817,1259], 'category_size':25, 'number_size':27},
    {'category':[912,1208,966,1238], 'number':[916,1240,966,1269], 'category_size':23, 'number_size':25}
]

def glyph_mask(image, box):
    x0,y0,x1,y1 = box
    patch = np.asarray(image.crop(box)).astype(np.float32)
    gray = patch[:,:,0] * .299 + patch[:,:,1] * .587 + patch[:,:,2] * .114
    ink = Image.fromarray(np.uint8(gray < 139) * 255).filter(ImageFilter.MaxFilter(3))
    result = Image.new('L', (W,H), 0)
    result.paste(ink, (x0,y0))
    return np.asarray(result) > 0

ink_to_remove = np.zeros((H,W), dtype=bool)
for slot in slots:
    ink_to_remove |= glyph_mask(original, slot['category'])
    ink_to_remove |= glyph_mask(original, slot['number'])
ink_to_remove &= permission
working = np.asarray(original).copy()
repair_method = 'opencv_telea'
try:
    import cv2
    working = cv2.inpaint(working, np.uint8(ink_to_remove) * 255, 5, cv2.INPAINT_TELEA)
except ImportError:
    repair_method = 'local_iterative_paper_interpolation'
    from PIL import ImageFilter
    known = ~ink_to_remove
    work = working.astype(np.float32)
    pending = ink_to_remove.copy()
    for iteration in range(120):
        if not pending.any():
            break
        sums = np.zeros_like(work)
        counts = np.zeros((H,W), dtype=np.float32)
        for dy,dx in [(-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)]:
            shifted_known = np.roll(known, (dy,dx), axis=(0,1))
            shifted_work = np.roll(work, (dy,dx), axis=(0,1))
            if dy < 0:
                shifted_known[dy:,:] = False
            elif dy > 0:
                shifted_known[:dy,:] = False
            if dx < 0:
                shifted_known[:,dx:] = False
            elif dx > 0:
                shifted_known[:,:dx] = False
            sums += shifted_work * shifted_known[:,:,None]
            counts += shifted_known
        ready = pending & (counts > 0)
        work[ready] = sums[ready] / counts[ready,None]
        known[ready] = True
        pending[ready] = False
    if pending.any():
        raise RuntimeError('局部牌面修复未完成')
    working = np.uint8(np.clip(work,0,255))

canvas = Image.fromarray(working, 'RGB')
text_layer = Image.new('RGBA', (W,H), (0,0,0,0))
td = ImageDraw.Draw(text_layer)

def draw_fit(text, box, preferred_size):
    x0,y0,x1,y1 = box
    for size in range(preferred_size, 5, -1):
        font = ImageFont.truetype(FONT, size)
        bounds = td.textbbox((0,0), text, font=font)
        width,height = bounds[2]-bounds[0], bounds[3]-bounds[1]
        if width <= x1-x0-2 and height <= y1-y0-2:
            break
    else:
        raise ValueError('动态文字无法放入原牌面')
    x = x0 + (x1-x0-width)//2 - bounds[0]
    y = y0 + (y1-y0-height)//2 - bounds[1]
    td.text((x,y), text, font=font, fill=(35,25,14,255))
    return [x+bounds[0],y+bounds[1],x+bounds[2],y+bounds[3]]

text_items = []
for label,value,slot in zip(labels,values,slots):
    draw_fit(label, slot['category'], slot['category_size'])
    value_text = format(value, '.1f')
    actual_box = draw_fit(value_text, slot['number'], slot['number_size'])
    text_items.append({'label':label,'value_text':value_text,'box':actual_box})
alpha = np.asarray(text_layer.getchannel('A'))
if np.any((alpha > 0) & ~permission):
    raise ValueError('动态文字越出许可范围，停止而不裁断文字')
canvas = Image.alpha_composite(canvas.convert('RGBA'), text_layer).convert('RGB')
final_array = np.asarray(canvas).copy()
source_array = np.asarray(original)
final_array[~permission] = source_array[~permission]
Image.fromarray(final_array,'RGB').save(OUT / 'render.png')

interiors = [
    [(97,351),(872,347),(991,733),(42,738)],
    [(101,814),(899,812),(970,1086),(54,1088)],
    [(99,1219),(339,1216),(327,1358),(67,1356)],
    [(430,1247),(618,1249),(625,1344),(425,1351)],
    [(716,1276),(800,1277),(813,1330),(711,1334)],
    [(893,1287),(941,1287),(947,1314),(892,1317)]
]
occlusions = [
    [[(74,315),(323,315),(323,447),(297,447),(293,484),(277,484),(278,447),(119,447),(113,484),(99,484),(103,447),(74,447)],[(335,440),(815,440),(815,710),(335,710)],[(671,361),(685,319),(718,295),(749,264),(786,258),(818,268),(845,292),(883,313),(901,346),(904,379),(884,399),(841,403),(814,404),(803,426),(806,446),(786,449),(781,426),(776,403),(738,399),(700,389)]],
    [[(77,777),(323,777),(323,903),(297,903),(294,934),(279,934),(280,903),(121,903),(115,934),(100,934),(104,903),(77,903)],[(323,842),(765,842),(765,1055),(323,1055)],[(768,841),(783,805),(811,776),(842,756),(875,754),(912,772),(941,799),(958,836),(948,862),(923,875),(887,878),(875,897),(878,918),(860,923),(851,902),(849,879),(818,877),(784,864)]],
    [[(86,1125),(282,1125),(282,1223),(259,1223),(257,1251),(243,1251),(244,1223),(124,1223),(117,1251),(103,1251),(107,1223),(86,1223)],[(171,1276),(197,1244),(226,1244),(277,1265),(283,1327),(266,1338),(172,1338),(167,1326)]],
    [[(407,1142),(603,1142),(603,1237),(580,1237),(579,1265),(565,1265),(566,1237),(442,1237),(439,1265),(425,1265),(426,1237),(407,1237)],[(445,1284),(469,1264),(504,1263),(525,1255),(600,1269),(605,1294),(590,1314),(607,1325),(589,1340),(480,1342),(447,1324)]],
    [[(680,1186),(824,1186),(824,1266),(806,1266),(803,1291),(790,1291),(791,1266),(715,1266),(711,1291),(698,1291),(700,1266),(680,1266)],[(719,1300),(741,1284),(778,1280),(799,1291),(803,1315),(788,1324),(721,1323),(716,1315)]],
    [[(860,1200),(971,1200),(971,1274),(956,1274),(953,1297),(941,1297),(942,1274),(891,1274),(890,1297),(878,1297),(879,1274),(860,1274)],[(901,1295),(920,1287),(937,1293),(937,1312),(921,1317),(901,1311)]]
]
raster_items = []
geometry_items = []
measures = []
for i,(label,value,polygon,excluded) in enumerate(zip(labels,values,interiors,occlusions)):
    mask = Image.new('L', (W,H), 0)
    md = ImageDraw.Draw(mask)
    md.polygon(polygon, fill=255)
    for exclusion in excluded:
        md.polygon(exclusion, fill=0)
    filename = 'carrier-' + str(i) + '.png'
    mask.save(OUT / filename)
    measure = int(np.count_nonzero(np.asarray(mask)))
    measures.append(measure)
    raster_items.append({'label':label,'encoding':'area','mask':filename})
    geometry_items.append({'label':label,'value':value,'encoding':'area','measure':measure,'description':'原稿围栏内保守可见土地像素；排除标签及主体保守区域。未重新编码，群体裁框会额外排除部分草地，不是通过验收的精确面积轮廓。'})
save_json('raster.json', {'items':raster_items})
save_json('geometry.json', {'items':geometry_items})
save_json('text.json', {'items':text_items})
value_total = sum(values)
measure_total = sum(measures)
share_errors = []
for label,value,measure in zip(labels,values,measures):
    target_share = value/value_total if value_total else 0.0
    actual_share = measure/measure_total if measure_total else 0.0
    share_errors.append({'label':label,'value':value,'measured_pixels':measure,'difference_percentage_points':100*abs(actual_share-target_share)})
save_json('notes.json', {
    'status':'blocked_minimal_edit',
    'render_written':True,
    'data_area_encoding_passed':False,
    'carrier_masks_certified':False,
    'text_values_from_runtime_brief':True,
    'geometry_updated':False,
    'protected_pixels_unchanged':bool(np.array_equal(final_array[~permission],source_array[~permission])),
    'repair_method':repair_method,
    'area_share_diagnostics':share_errors,
    'assets':asset_inventory,
    'limitations':[
        '资产计划 ready_for_codegen=false，未提供已验收的干净土地载体、空白牌面和精确主体遮罩。',
        '采用最小编辑降级，保留原稿土地几何；原最大值减半及数值逆序时仅更新文字与真实数据记录，不声称面积随数据更新。',
        'carrier mask 是保守可见土地区域，群体矩形带入的草地被一并排除，尚不能满足精确实际可见轮廓要求。',
        '面积比例误差未通过，不能将本结果作为完成的数据视觉编码海报验收。',
        '牌面采用局部墨迹修复，没有重新叠加未经验收的 clean 标签；细小文字边缘修复仍需原生像素复核。',
        '必须补齐经过验收的清洁载体、完整主体遮罩，以及允许数值逆序时容纳各类面积的局部布局方案，才能完成比例面积编译。'
    ]
})
