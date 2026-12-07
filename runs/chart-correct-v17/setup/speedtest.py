import json, os, time, sys
os.environ["CUDA_VISIBLE_DEVICES"] = ""
from pathlib import Path
import numpy as np, torch, onnxruntime as ort
from PIL import Image
from transformers import Sam2Model, Sam2Processor

ROOT = Path(__file__).resolve().parents[3]
SAM = ROOT / "runtime/models/sam2/sam2.1-hiera-small"
LAMA = ROOT / "runtime/models/lama/LaMa-ONNX/lama_fp32.onnx"
OUT = Path(__file__).parent / "speedtest"
OUT.mkdir(exist_ok=True)
IMAGES = ["b-food-directlib1-r1", "b-co2pc-directlib1-r1", "b-renew-directlib1-r1",
          "b-plastic-directlib1-r1", "b-poverty-directlib1-r1"]

t0 = time.perf_counter()
processor = Sam2Processor.from_pretrained(SAM)
model = Sam2Model.from_pretrained(SAM).eval()
lama = ort.InferenceSession(str(LAMA), providers=["CPUExecutionProvider"])
load = time.perf_counter() - t0
rows = []
for name in IMAGES:
    image = Image.open(ROOT / f"runs/chart-design-v14/images/{name}/raw.png").convert("RGB")
    w, h = image.size
    box = [int(w * .30), int(h * .40), int(w * .50), int(h * .80)]
    t1 = time.perf_counter()
    inputs = processor(images=image, input_boxes=[[box]], return_tensors="pt")
    with torch.inference_mode():
        out = model(**inputs, multimask_output=False)
    mask = processor.post_process_masks(out.pred_masks, inputs["original_sizes"])[0][0, 0].numpy() > 0
    t_sam = time.perf_counter() - t1
    t2 = time.perf_counter()
    ys, xs = np.where(mask) if mask.any() else (np.array([h // 2]), np.array([w // 2]))
    cy, cx = int(ys.mean()), int(xs.mean())
    x0, y0 = min(max(cx - 256, 0), w - 512), min(max(cy - 256, 0), h - 512)
    crop = np.asarray(image)[y0:y0 + 512, x0:x0 + 512].astype(np.float32) / 255
    hole = mask[y0:y0 + 512, x0:x0 + 512].astype(np.float32)
    res = lama.run(None, {"image": crop.transpose(2, 0, 1)[None], "mask": hole[None, None]})[0][0]
    res = res.transpose(1, 2, 0)
    res = res if res.max() > 1.5 else res * 255
    t_lama = time.perf_counter() - t2
    filled = np.asarray(image).copy()
    filled[y0:y0 + 512, x0:x0 + 512] = np.clip(res, 0, 255).astype(np.uint8)
    over = np.asarray(image).copy(); over[mask] = (0.5 * over[mask] + [127, 0, 0]).astype(np.uint8)
    Image.fromarray(np.hstack([over, filled])).resize((w, h // 2)).save(OUT / f"{name}.jpg", quality=80)
    rows.append({"image": name, "sam_s": round(t_sam, 2), "lama_s": round(t_lama, 2), "mask_frac": round(float(mask.mean()), 3)})
    print(rows[-1], flush=True)
summary = {"torch": torch.__version__, "threads": torch.get_num_threads(), "load_s": round(load, 1), "rows": rows}
(OUT / "speed.json").write_text(json.dumps(summary, indent=2))
print(summary)
