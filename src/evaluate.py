"""Test kümesi değerlendirmesi: metrikler, karşılaştırma tablosu, eğitim eğrileri, confusion matrix.

Kullanım:  python -m src.evaluate
"""
import json
import time

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix,
                             precision_recall_fscore_support)

from src.config import ARTIFACTS, CHECKPOINTS, FIGURES, short_name
from src.data import make_loaders
from src.models import build_model, count_params
from src.train import predict

plt.rcParams.update({"figure.dpi": 150, "savefig.bbox": "tight", "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})
MODELS = {"simple_cnn": "Basit CNN (sıfırdan)", "efficientnet_b0": "EfficientNet-B0 (transfer)"}
COLORS = {"simple_cnn": "#ef6c00", "efficientnet_b0": "#1565c0"}


def plot_curves():
    fig, axes = plt.subplots(1, 3, figsize=(11, 3))
    for m, name in MODELS.items():
        h = pd.DataFrame(json.loads((ARTIFACTS / f"history_{m}.json").read_text(encoding="utf-8"))["history"])
        c = COLORS[m]
        axes[0].plot(h.epoch, h.train_loss, "--", color=c, label=f"{name} – train")
        axes[0].plot(h.epoch, h.val_loss, "-", color=c, label=f"{name} – val")
        axes[1].plot(h.epoch, h.train_acc, "--", color=c)
        axes[1].plot(h.epoch, h.val_acc, "-", color=c)
        axes[2].plot(h.epoch, h.val_f1, "-o", ms=3, color=c, label=name)
    axes[0].set_title("Loss (label smoothing 0.1)")
    axes[1].set_title("Accuracy")
    axes[2].set_title("Validation macro-F1")
    for ax in axes:
        ax.set_xlabel("Epoch")
        ax.grid(alpha=0.3)
    axes[0].legend(fontsize=6.5)
    axes[2].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIGURES / "06_egitim_egrileri.png")
    plt.close(fig)


@torch.no_grad()
def throughput(model, device="cuda", n=512):
    x = torch.randn(64, 3, 224, 224, device=device).to(memory_format=torch.channels_last)
    model.eval()
    with torch.autocast("cuda", dtype=torch.bfloat16):
        for _ in range(3):
            model(x)
        torch.cuda.synchronize()
        t = time.time()
        for _ in range(n // 64):
            model(x)
        torch.cuda.synchronize()
    return n / (time.time() - t)


def plot_confusion(cm, classes, fname):
    cmn = cm / cm.sum(1, keepdims=True)
    fig, ax = plt.subplots(figsize=(9, 8))
    off = cmn.copy()
    np.fill_diagonal(off, np.nan)
    im = ax.imshow(cmn, cmap="Blues", vmin=0, vmax=1)
    # Hatalı hücreleri ayrıca kırmızıyla vurgula (köşegen dışında %1 üzeri)
    for i, j in zip(*np.where(np.nan_to_num(off) >= 0.01)):
        ax.add_patch(plt.Rectangle((j - .5, i - .5), 1, 1, fill=False, ec="#c62828", lw=1))
        ax.text(j, i, f"{cmn[i, j] * 100:.0f}", ha="center", va="center", fontsize=5, color="#c62828")
    names = [short_name(c) for c in classes]
    ax.set_xticks(range(len(classes)), names, rotation=90, fontsize=6)
    ax.set_yticks(range(len(classes)), names, fontsize=6)
    ax.set_xlabel("Tahmin edilen sınıf")
    ax.set_ylabel("Gerçek sınıf")
    ax.set_title("Normalize confusion matrix (satır = gerçek sınıf; kırmızı kutu: ≥%1 karışma, değer %)", fontsize=9)
    fig.colorbar(im, fraction=0.03)
    fig.savefig(FIGURES / fname)
    plt.close(fig)


def main():
    loaders, classes, df = make_loaders(batch_size=128, workers=4)
    plot_curves()
    rows, per_class = [], {}
    for m, name in MODELS.items():
        model = build_model(m, len(classes)).cuda().to(memory_format=torch.channels_last)
        model.load_state_dict(torch.load(CHECKPOINTS / f"{m}.pt", map_location="cuda"))
        logits, y = predict(model, loaders["test"], "cuda")
        prob = logits.softmax(1).numpy()
        pred = prob.argmax(1)
        y = y.numpy()
        np.savez_compressed(ARTIFACTS / f"test_preds_{m}.npz", prob=prob, y=y)

        p, r, f, _ = precision_recall_fscore_support(y, pred, average="macro", zero_division=0)
        pw, rw, fw, _ = precision_recall_fscore_support(y, pred, average="weighted", zero_division=0)
        meta = json.loads((ARTIFACTS / f"history_{m}.json").read_text(encoding="utf-8"))["meta"]
        rows.append({"Model": name, "Parametre (M)": count_params(model)[0] / 1e6,
                     "Accuracy": accuracy_score(y, pred), "Precision (macro)": p, "Recall (macro)": r,
                     "F1 (macro)": f, "F1 (weighted)": fw, "Hatalı tahmin": int((pred != y).sum()),
                     "Epoch": meta["epochs_run"], "Eğitim süresi (dk)": meta["train_minutes"],
                     "Çıkarım (görüntü/sn)": throughput(model)})
        rep = classification_report(y, pred, target_names=classes, output_dict=True, zero_division=0)
        per_class[m] = pd.DataFrame(rep).T.iloc[:len(classes)]
        per_class[m].to_csv(ARTIFACTS / f"class_report_{m}.csv")
        cm = confusion_matrix(y, pred, labels=range(len(classes)))
        np.save(ARTIFACTS / f"confusion_{m}.npy", cm)
        if m == "efficientnet_b0":
            plot_confusion(cm, classes, "07_confusion_matrix_efficientnet.png")
        else:
            plot_confusion(cm, classes, "07b_confusion_matrix_simplecnn.png")
        del model
        torch.cuda.empty_cache()

    table = pd.DataFrame(rows)
    table.to_csv(ARTIFACTS / "model_comparison.csv", index=False)
    print(table.round(4).to_string(index=False))

    # Sınıf bazında F1 karşılaştırması (baseline'a göre sıralı)
    f1 = pd.DataFrame({m: per_class[m]["f1-score"] for m in MODELS}).sort_values("simple_cnn")
    sup = per_class["simple_cnn"]["support"].reindex(f1.index)
    fig, ax = plt.subplots(figsize=(7, 7.5))
    yy = np.arange(len(f1))
    for k, (m, name) in enumerate(MODELS.items()):
        ax.barh(yy + (k - 0.5) * 0.4, f1[m], height=0.4, color=COLORS[m], label=name)
    ax.set_yticks(yy, [f"{short_name(c)} (n={int(s)})" for c, s in zip(f1.index, sup)], fontsize=6.5)
    lo = max(0.0, min(0.9, float(f1.values.min()) - 0.05))
    ax.set_xlim(lo, 1.0)
    ax.set_xlabel("Test F1 skoru")
    ax.set_title("Sınıf bazında test F1 (n = test örnek sayısı)", fontsize=9)
    ax.legend(loc="lower right", fontsize=7)
    ax.grid(axis="x", alpha=0.3)
    fig.savefig(FIGURES / "08_sinif_bazinda_f1.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
