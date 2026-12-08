"""Tarayıcıda deneme arayüzü: yaprak fotoğrafı yükle → ilk 5 tahmin + Grad-CAM.

Kullanım:  python -m src.demo [--port 7860]
           (PLANT_DATA_DIR ve PLANTDOC_DIR ortam değişkenleri ile veri/checkpoint yolları verilir)

Ek bağımlılık gerektirmez: Python'un yerleşik http.server modülü kullanılır.
"""
import argparse
import base64
import io
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import torch
from matplotlib import colormaps
from PIL import Image

from src.config import IMG_ROOT, ROOT, SEED, short_name
from src.data import eval_transform, load_metadata
from src.error_analysis import PLANTDOC_DIR, PLANTDOC_MAP, GradCAM, load
from src.models import gradcam_target_layer

MODEL_NAMES = {"efficientnet_b0": "EfficientNet-B0 (transfer learning)", "simple_cnn": "Basit CNN (sıfırdan)"}
LOCK = threading.Lock()
STATE = {}


def setup():
    df, classes = load_metadata()
    STATE["classes"] = classes
    STATE["models"] = {}
    for m in MODEL_NAMES:
        model = load(m, len(classes))
        STATE["models"][m] = (model, GradCAM(model, gradcam_target_layer(m, model)))
    STATE["tf"] = eval_transform()

    # Örnek görüntüler: PlantVillage test kümesinden farklı sınıflar + PlantDoc tarla görüntüleri
    rng = np.random.default_rng(SEED)
    test = df[df.split == "test"]
    picks = ["Tomato___Early_blight", "Tomato___Target_Spot", "Apple___Cedar_apple_rust", "Corn_(maize)___Common_rust_",
             "Grape___Black_rot", "Potato___Late_blight", "Pepper,_bell___Bacterial_spot", "Strawberry___healthy"]
    ex = []
    for c in picks:
        p = test[test.label == c].path.iloc[int(rng.integers(0, (test.label == c).sum()))]
        ex.append(dict(src="lab", path=str(IMG_ROOT / p), label=c))
    if PLANTDOC_DIR.exists():
        for folder in ["Tomato leaf late blight", "Corn rust leaf", "Apple Scab Leaf", "grape leaf", "Potato leaf early blight",
                       "Squash Powdery mildew leaf"]:
            files = sorted((PLANTDOC_DIR / folder).glob("*"))
            if files:
                ex.append(dict(src="field", path=str(files[int(rng.integers(0, len(files)))]), label=PLANTDOC_MAP[folder]))
    for i, e in enumerate(ex):
        e["id"], e["name"] = i, short_name(e["label"])
    STATE["examples"] = ex


def label_tr(cls):
    s = short_name(cls)
    return s.replace("healthy", "Sağlıklı")


def predict(img: Image.Image, model_key: str):
    model, cam = STATE["models"][model_key]
    x = STATE["tf"](img.convert("RGB")).unsqueeze(0).cuda()
    with LOCK:
        heat, prob = cam(x)
    prob = prob[0].numpy()
    top = np.argsort(-prob)[:5]
    classes = STATE["classes"]

    base = np.asarray(img.convert("RGB").resize((224, 224)), dtype=np.float32) / 255
    color = colormaps["jet"](heat[0])[..., :3]
    overlay = (0.55 * base + 0.45 * color).clip(0, 1)
    buf = io.BytesIO()
    Image.fromarray((overlay * 255).astype(np.uint8)).save(buf, format="PNG")
    return {
        "model": MODEL_NAMES[model_key],
        "top": [{"cls": classes[i], "name": label_tr(classes[i]), "prob": float(prob[i])} for i in top],
        "confident": bool(prob[top[0]] >= 0.7),
        "gradcam": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(),
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="application/json"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
            ctype = "application/json; charset=utf-8"
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._send(200, (ROOT / "demo" / "index.html").read_bytes(), "text/html; charset=utf-8")
        if path == "/api/examples":
            return self._send(200, [{k: e[k] for k in ("id", "name", "src", "label")} for e in STATE["examples"]])
        if path.startswith("/api/example/"):
            try:
                e = STATE["examples"][int(path.rsplit("/", 1)[1])]
            except (ValueError, IndexError):
                return self._send(404, {"error": "örnek yok"})
            img = Image.open(e["path"]).convert("RGB")
            img.thumbnail((512, 512))
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=90)
            return self._send(200, buf.getvalue(), "image/jpeg")
        self._send(404, {"error": "bulunamadı"})

    def do_POST(self):
        if not self.path.startswith("/api/predict"):
            return self._send(404, {"error": "bulunamadı"})
        model_key = "simple_cnn" if "model=simple_cnn" in self.path else "efficientnet_b0"
        n = int(self.headers.get("Content-Length", 0))
        if n <= 0 or n > 15_000_000:
            return self._send(400, {"error": "Geçersiz dosya boyutu (en fazla 15 MB)."})
        try:
            img = Image.open(io.BytesIO(self.rfile.read(n)))
            img.load()
        except Exception:
            return self._send(400, {"error": "Dosya bir görüntü olarak açılamadı."})
        self._send(200, predict(img, model_key))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=7860)
    args = ap.parse_args()
    print("modeller yükleniyor...", flush=True)
    setup()
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"hazır: http://localhost:{args.port}", flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
