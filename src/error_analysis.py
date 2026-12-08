"""Hata analizi: en çok karışan sınıf çiftleri, yanlış tahmin galerisi, güven (confidence) analizi,
Grad-CAM ısı haritaları ve gerçek tarla görüntülerinde (PlantDoc) dayanıklılık testi.

Kullanım:  python -m src.error_analysis
"""
import json
import os
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn.functional as F
from PIL import Image

from src.config import ARTIFACTS, CHECKPOINTS, DATA_DIR, FIGURES, IMG_ROOT, SEED, short_name
from src.data import LeafDataset, denormalize, eval_transform, load_metadata
from src.models import build_model, gradcam_target_layer

plt.rcParams.update({"figure.dpi": 150, "savefig.bbox": "tight", "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})
MODELS = {"simple_cnn": "Basit CNN", "efficientnet_b0": "EfficientNet-B0"}
PLANTDOC_DIR = Path(os.environ.get("PLANTDOC_DIR", DATA_DIR.parent / "plantdoc_test"))

# PlantDoc klasör adı -> PlantVillage sınıfı (27 sınıfın tamamı eşleşiyor)
PLANTDOC_MAP = {
    "Apple Scab Leaf": "Apple___Apple_scab", "Apple leaf": "Apple___healthy",
    "Apple rust leaf": "Apple___Cedar_apple_rust", "Bell_pepper leaf spot": "Pepper,_bell___Bacterial_spot",
    "Bell_pepper leaf": "Pepper,_bell___healthy", "Blueberry leaf": "Blueberry___healthy",
    "Cherry leaf": "Cherry_(including_sour)___healthy",
    "Corn Gray leaf spot": "Corn_(maize)___Cercospora_leaf_spot Gray_leaf_spot",
    "Corn leaf blight": "Corn_(maize)___Northern_Leaf_Blight", "Corn rust leaf": "Corn_(maize)___Common_rust_",
    "Peach leaf": "Peach___healthy", "Potato leaf early blight": "Potato___Early_blight",
    "Potato leaf late blight": "Potato___Late_blight", "Raspberry leaf": "Raspberry___healthy",
    "Soyabean leaf": "Soybean___healthy", "Squash Powdery mildew leaf": "Squash___Powdery_mildew",
    "Strawberry leaf": "Strawberry___healthy", "Tomato Early blight leaf": "Tomato___Early_blight",
    "Tomato Septoria leaf spot": "Tomato___Septoria_leaf_spot", "Tomato leaf bacterial spot": "Tomato___Bacterial_spot",
    "Tomato leaf late blight": "Tomato___Late_blight", "Tomato leaf mosaic virus": "Tomato___Tomato_mosaic_virus",
    "Tomato leaf yellow virus": "Tomato___Tomato_Yellow_Leaf_Curl_Virus", "Tomato leaf": "Tomato___healthy",
    "Tomato mold leaf": "Tomato___Leaf_Mold", "grape leaf black rot": "Grape___Black_rot", "grape leaf": "Grape___healthy",
}


def load(m, n_classes):
    model = build_model(m, n_classes).cuda().eval()
    model.load_state_dict(torch.load(CHECKPOINTS / f"{m}.pt", map_location="cuda"))
    return model


class GradCAM:
    def __init__(self, model, layer):
        self.model, self.acts, self.grads = model, None, None
        layer.register_forward_hook(self._save)

    def _save(self, _m, _i, out):
        # Gradyanı doğrudan aktivasyon tensörüne bağlanan hook ile al (inplace ReLU ile uyumlu)
        self.acts = out
        out.register_hook(lambda g: setattr(self, "grads", g))

    def __call__(self, x, cls=None):
        x = x.clone().requires_grad_(True)
        out = self.model(x)
        cls = out.argmax(1) if cls is None else cls
        self.model.zero_grad()
        out.gather(1, cls.view(-1, 1)).sum().backward()
        w = self.grads.mean((2, 3), keepdim=True)
        cam = F.relu((w * self.acts).sum(1, keepdim=True))
        cam = F.interpolate(cam, size=x.shape[-2:], mode="bilinear", align_corners=False)
        cam = cam / (cam.amax((2, 3), keepdim=True) + 1e-8)
        return cam[:, 0].detach().cpu().numpy(), out.softmax(1).detach().cpu()


def confused_pairs(classes, m="efficientnet_b0", k=10):
    cm = np.load(ARTIFACTS / f"confusion_{m}.npy")
    off = cm.copy()
    np.fill_diagonal(off, 0)
    idx = np.dstack(np.unravel_index(np.argsort(-off.ravel()), off.shape))[0][:k]
    rows = [dict(gercek=short_name(classes[i]), tahmin=short_name(classes[j]), adet=int(off[i, j]),
                 gercek_sinif_orani=float(off[i, j] / cm[i].sum())) for i, j in idx if off[i, j] > 0]
    df = pd.DataFrame(rows)
    df.to_csv(ARTIFACTS / f"confused_pairs_{m}.csv", index=False)
    print(f"\nEn çok karışan çiftler ({m}):\n", df.to_string(index=False))
    return df


def error_gallery(test, classes, m="efficientnet_b0", n=6):
    d = np.load(ARTIFACTS / f"test_preds_{m}.npz")
    prob, y = d["prob"], d["y"]
    pred, conf = prob.argmax(1), prob.max(1)
    wrong = np.where(pred != y)[0]
    wrong = wrong[np.argsort(-conf[wrong])][:n]
    rows = (len(wrong) + 5) // 6
    fig, axes = plt.subplots(rows, 6, figsize=(11, 2.8 * rows + 0.2), squeeze=False)
    for ax, i in zip(axes.flat, wrong):
        ax.imshow(Image.open(IMG_ROOT / test.path.iloc[i]))
        ax.set_title(f"G: {short_name(classes[y[i]])}\nT: {short_name(classes[pred[i]])}\n(güven %{conf[i] * 100:.0f})",
                     fontsize=6.3, color="#b71c1c")
        ax.axis("off")
    for ax in axes.flat[len(wrong):]:
        ax.axis("off")
    fig.suptitle(f"{MODELS[m]}: en yüksek güvenle yapılan yanlış tahminler (G = gerçek, T = tahmin)", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGURES / "09_hatali_tahminler.png")
    plt.close(fig)


def confidence_plot():
    fig, ax = plt.subplots(figsize=(5.5, 3))
    out = {}
    for m, name in MODELS.items():
        d = np.load(ARTIFACTS / f"test_preds_{m}.npz")
        conf, ok = d["prob"].max(1), d["prob"].argmax(1) == d["y"]
        out[m] = dict(mean_conf_correct=float(conf[ok].mean()), mean_conf_wrong=float(conf[~ok].mean()),
                      **{f"thr_{t}": dict(coverage=float((conf >= t).mean()),
                                          acc_above=float(ok[conf >= t].mean()),
                                          errors_caught=float((~ok & (conf < t)).sum() / max(1, (~ok).sum())))
                         for t in (0.5, 0.7, 0.9)})
        if m == "efficientnet_b0":
            bins = np.linspace(0, 1, 26)
            ax.hist(conf[ok], bins=bins, color="#2e7d32", alpha=0.7, label=f"Doğru (n={ok.sum():,})", log=True)
            ax.hist(conf[~ok], bins=bins, color="#c62828", alpha=0.8, label=f"Yanlış (n={(~ok).sum()})", log=True)
    ax.set_xlabel("Modelin en yüksek sınıf olasılığı (güven)")
    ax.set_ylabel("Görüntü sayısı (log)")
    ax.set_title("EfficientNet-B0: doğru ve yanlış tahminlerde güven dağılımı", fontsize=9)
    ax.legend()
    fig.savefig(FIGURES / "10_guven_dagilimi.png")
    plt.close(fig)
    return out


def gradcam_figure(test, classes):
    """Aynı test görüntüleri üzerinde iki modelin Grad-CAM haritaları."""
    d = np.load(ARTIFACTS / "test_preds_efficientnet_b0.npz")
    pred = d["prob"].argmax(1)
    rng = np.random.default_rng(SEED)
    wanted = ["Tomato___Early_blight", "Tomato___Target_Spot", "Corn_(maize)___Common_rust_",
              "Apple___Cedar_apple_rust", "Grape___Black_rot"]
    idx = [int(rng.choice(np.where((test.label == c).values & (pred == d["y"]))[0])) for c in wanted]
    wrong = np.where(pred != d["y"])[0]
    idx.append(int(wrong[np.argmax(d["prob"][wrong].max(1))]))      # en emin olunan hata

    tf = eval_transform()
    x = torch.stack([tf(Image.open(IMG_ROOT / test.path.iloc[i]).convert("RGB")) for i in idx]).cuda()
    cams = {}
    for m in MODELS:
        model = load(m, len(classes))
        cams[m], probs = GradCAM(model, gradcam_target_layer(m, model))(x)
        cams[m + "_pred"] = probs.argmax(1).numpy()
        del model
    imgs = denormalize(x).permute(0, 2, 3, 1).cpu().numpy()
    fig, axes = plt.subplots(3, len(idx), figsize=(11, 5.8))
    for j, i in enumerate(idx):
        axes[0, j].imshow(imgs[j])
        axes[0, j].set_title(f"Gerçek:\n{short_name(classes[d['y'][i]])}", fontsize=6.5)
        for r, m in enumerate(MODELS, start=1):
            axes[r, j].imshow(imgs[j])
            axes[r, j].imshow(cams[m][j], cmap="jet", alpha=0.45)
            p = cams[m + "_pred"][j]
            ok = p == d["y"][i]
            axes[r, j].set_title(f"{MODELS[m]} → {short_name(classes[p]).split(': ')[1]}", fontsize=6,
                                 color="#1b5e20" if ok else "#b71c1c")
    for ax in axes.flat:
        ax.axis("off")
    fig.suptitle("Grad-CAM: modelin karar verirken odaklandığı bölgeler (kırmızı = yüksek etki). "
                 "Son sütun: EfficientNet'in en emin olduğu hata", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIGURES / "11_gradcam.png")
    plt.close(fig)


def plantdoc_test(classes):
    """Laboratuvar dışı (tarla / internet) görüntülerinde dayanıklılık testi."""
    if not PLANTDOC_DIR.exists():
        print("PlantDoc klasörü yok, atlanıyor")
        return None
    cidx = {c: i for i, c in enumerate(classes)}
    rows = [dict(path=str(p), label=PLANTDOC_MAP[p.parent.name]) for p in PLANTDOC_DIR.glob("*/*")
            if p.parent.name in PLANTDOC_MAP and p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    df = pd.DataFrame(rows)
    df["y"] = df.label.map(cidx)
    ok_rows = []
    for p in df.path:
        try:
            Image.open(p).convert("RGB")
            ok_rows.append(True)
        except Exception:
            ok_rows.append(False)
    df = df[ok_rows].reset_index(drop=True)
    ds = LeafDataset(df, eval_transform(), root=Path("/"))
    ds.paths = df.path.tolist()
    from torch.utils.data import DataLoader
    from src.train import predict
    loader = DataLoader(ds, batch_size=64, num_workers=0)

    crop_of = np.array([c.split("___")[0] for c in classes])
    healthy_of = np.array([c.endswith("healthy") for c in classes])
    res, preds = {}, {}
    for m, name in MODELS.items():
        model = load(m, len(classes)).to(memory_format=torch.channels_last)
        logits, y = predict(model, loader, "cuda")
        p = logits.argmax(1).numpy()
        y = y.numpy()
        preds[m] = (p, logits.softmax(1).max(1).values.numpy())
        res[name] = {"Tam sınıf doğruluğu": float((p == y).mean()),
                     "Bitki türü doğruluğu": float((crop_of[p] == crop_of[y]).mean()),
                     "Sağlıklı/hastalıklı doğruluğu": float((healthy_of[p] == healthy_of[y]).mean()),
                     "Ortalama güven": float(preds[m][1].mean())}
        del model
    # Referans: her zaman çoğunluk cevabını veren "model"
    yh = healthy_of[df.y.values]
    res["Referans (çoğunluk)"] = {
        "Tam sınıf doğruluğu": float(df.y.value_counts(normalize=True).iloc[0]),
        "Bitki türü doğruluğu": float(pd.Series(crop_of[df.y.values]).value_counts(normalize=True).iloc[0]),
        "Sağlıklı/hastalıklı doğruluğu": float(max(yh.mean(), 1 - yh.mean()))}
    res["n_images"] = len(df)
    res["n_classes"] = int(df.label.nunique())
    (ARTIFACTS / "plantdoc_results.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\nPlantDoc (tarla görüntüleri):", json.dumps(res, indent=1, ensure_ascii=False))

    # Örnek görseller
    rng = np.random.default_rng(SEED)
    sel = rng.choice(len(df), 6, replace=False)
    p, conf = preds["efficientnet_b0"]
    fig, axes = plt.subplots(1, 6, figsize=(11, 2.6))
    for ax, i in zip(axes, sel):
        ax.imshow(Image.open(df.path[i]).convert("RGB").resize((224, 224)))
        ok = p[i] == df.y[i]
        ax.set_title(f"G: {short_name(df.label[i])}\nT: {short_name(classes[p[i]])} (%{conf[i] * 100:.0f})",
                     fontsize=6, color="#1b5e20" if ok else "#b71c1c")
        ax.axis("off")
    fig.suptitle("PlantDoc tarla görüntülerinde EfficientNet-B0 tahminleri (karmaşık arka plan, çoklu yaprak)",
                 fontsize=8.5)
    fig.tight_layout()
    fig.savefig(FIGURES / "12_plantdoc_ornekler.png")
    plt.close(fig)
    return res


def main():
    df, classes = load_metadata()
    test = df[df.split == "test"].reset_index(drop=True)
    torch.manual_seed(SEED)
    pairs = confused_pairs(classes)
    confused_pairs(classes, "simple_cnn")
    error_gallery(test, classes)
    conf = confidence_plot()
    gradcam_figure(test, classes)
    pdoc = plantdoc_test(classes)
    (ARTIFACTS / "error_summary.json").write_text(json.dumps(dict(confidence=conf, plantdoc=pdoc,
                                                                 top_pairs=pairs.to_dict("records")),
                                                            indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(conf, indent=1))


if __name__ == "__main__":
    main()
