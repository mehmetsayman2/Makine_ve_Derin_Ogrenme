"""Veri keşfi (EDA) grafikleri. Kullanım:  python -m src.eda"""
import json

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

from src.config import ARTIFACTS, FIGURES, IMG_ROOT, SEED, short_name


def load_metadata():
    # (torch gerektirmeyen hafif sürüm)
    return (pd.read_csv(ARTIFACTS / "metadata.csv"),
            json.loads((ARTIFACTS / "classes.json").read_text(encoding="utf-8")))


plt.rcParams.update({"figure.dpi": 150, "savefig.bbox": "tight", "font.size": 9,
                     "axes.spines.top": False, "axes.spines.right": False})
HEALTHY, DISEASED = "#2e7d32", "#c62828"


def class_distribution(df):
    counts = df.groupby("label").size().sort_values()
    colors = [HEALTHY if c.endswith("healthy") else DISEASED for c in counts.index]
    fig, ax = plt.subplots(figsize=(7, 7.5))
    ax.barh([short_name(c) for c in counts.index], counts.values, color=colors)
    for i, v in enumerate(counts.values):
        ax.text(v + 40, i, f"{v:,}", va="center", fontsize=7)
    ax.set_xlabel("Görüntü sayısı")
    ax.set_title(f"Sınıf dağılımı (38 sınıf, {len(df):,} görüntü) — en büyük/en küçük oran ≈ "
                 f"{counts.max() / counts.min():.0f}x", fontsize=9)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=HEALTHY), plt.Rectangle((0, 0), 1, 1, color=DISEASED)],
              labels=["Sağlıklı", "Hastalıklı"], loc="lower right")
    ax.tick_params(axis="y", labelsize=7)
    fig.savefig(FIGURES / "01_sinif_dagilimi.png")
    plt.close(fig)
    return counts


def crop_breakdown(df):
    t = df.groupby(["crop", "healthy"]).size().unstack(fill_value=0).rename(columns={True: "Sağlıklı", False: "Hastalıklı"})
    t["n_cls"] = df.groupby("crop").label.nunique()
    t = t.sort_values("Hastalıklı")
    labels = [short_name(c + "___x").split(":")[0] + f" ({n})" for c, n in zip(t.index, t.n_cls)]
    fig, ax = plt.subplots(figsize=(6.5, 4))
    ax.barh(labels, t["Sağlıklı"], color=HEALTHY, label="Sağlıklı")
    ax.barh(labels, t["Hastalıklı"], left=t["Sağlıklı"], color=DISEASED, label="Hastalıklı")
    ax.set_xlabel("Görüntü sayısı")
    ax.set_title("Bitki türüne göre sağlıklı / hastalıklı görüntüler (parantez: sınıf sayısı)", fontsize=9)
    ax.legend(loc="lower right")
    fig.savefig(FIGURES / "02_bitki_turu.png")
    plt.close(fig)
    return t


def sample_grid(df):
    # Görsel olarak birbirine benzeyen domates hastalıkları + farklı bitkilerden örnekler
    picks = ["Tomato___Early_blight", "Tomato___Target_Spot", "Tomato___Septoria_leaf_spot",
             "Tomato___Bacterial_spot", "Tomato___healthy", "Potato___Early_blight",
             "Corn_(maize)___Common_rust_", "Corn_(maize)___Northern_Leaf_Blight",
             "Apple___Cedar_apple_rust", "Grape___Black_rot", "Orange___Haunglongbing_(Citrus_greening)",
             "Squash___Powdery_mildew"]
    fig, axes = plt.subplots(2, 6, figsize=(10, 4.9))
    for ax, cls in zip(axes.flat, picks):
        p = df[df.label == cls].sample(1, random_state=SEED).path.iloc[0]
        ax.imshow(Image.open(IMG_ROOT / p))
        ax.set_title(short_name(cls).replace(": ", ":\n"), fontsize=7.5)
        ax.axis("off")
    fig.suptitle("Örnek görüntüler (256×256 RGB, kontrollü laboratuvar arka planı)", fontsize=9)
    fig.tight_layout()
    fig.savefig(FIGURES / "03_ornek_goruntuler.png")
    plt.close(fig)


def leaf_grouping(df):
    per_leaf = df.groupby("leaf_id").size()
    fig, ax = plt.subplots(figsize=(5, 3))
    vc = per_leaf.clip(upper=6).value_counts().sort_index()
    ax.bar([str(i) if i < 6 else "6+" for i in vc.index], vc.values, color="#455a64")
    for i, v in enumerate(vc.values):
        ax.text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=7)
    ax.set_xlabel("Bir fiziksel yaprağa ait fotoğraf sayısı")
    ax.set_ylabel("Yaprak sayısı")
    multi = (df.leaf_id.map(per_leaf) > 1).mean()
    ax.set_title(f"Aynı yaprağın birden çok fotoğrafı var (görüntülerin %{multi * 100:.0f}'i)\n"
                 "→ bölme yaprak bazlı yapılmalı", fontsize=9)
    fig.savefig(FIGURES / "04_yaprak_gruplama.png")
    plt.close(fig)
    return per_leaf, multi


def color_stats(df):
    # Sağlıklı ve hastalıklı yaprakların renk tonu (HSV hue) dağılımı: hastalık lekeleri sarı/kahverengiye kayar
    from matplotlib.colors import rgb_to_hsv
    out = {}
    for name, sub in (("Sağlıklı", df[df.healthy]), ("Hastalıklı", df[~df.healthy])):
        hues = []
        for p in sub.sample(400, random_state=SEED).path:
            rgb = np.asarray(Image.open(IMG_ROOT / p).convert("RGB").resize((64, 64)), dtype=np.float32) / 255
            hsv = rgb_to_hsv(rgb).reshape(-1, 3)
            hues.append(hsv[(hsv[:, 1] > 0.25) & (hsv[:, 2] > 0.15), 0] * 360)  # arka plan (düşük doygunluk) dışarıda
        out[name] = np.concatenate(hues)
    fig, ax = plt.subplots(figsize=(5, 3))
    for name, c in (("Sağlıklı", HEALTHY), ("Hastalıklı", DISEASED)):
        ax.hist(out[name], bins=60, range=(0, 180), density=True, alpha=0.55, color=c, label=name)
    ax.set_xlabel("Renk tonu (hue, derece) — 30°≈turuncu, 60°≈sarı, 120°≈yeşil")
    ax.set_ylabel("Yoğunluk")
    ax.set_title("Yaprak piksellerinin renk tonu dağılımı (400'er görüntü)", fontsize=9)
    ax.legend()
    fig.savefig(FIGURES / "05_renk_tonu.png")
    plt.close(fig)
    return {k: float(np.mean((v > 15) & (v < 70))) for k, v in out.items()}


def main():
    df, classes = load_metadata()
    counts = class_distribution(df)
    crop = crop_breakdown(df)
    sample_grid(df)
    per_leaf, multi = leaf_grouping(df)
    yellow = color_stats(df)

    split = df.pivot_table(index="label", columns="split", values="path", aggfunc="count")[["train", "val", "test"]]
    summary = dict(
        n_images=len(df), n_classes=len(classes), n_crops=int(df.crop.nunique()),
        n_leaves=int(df.leaf_id.nunique()), frac_images_multi_photo_leaf=float(multi),
        max_photos_per_leaf=int(per_leaf.max()),
        split_sizes=df.split.value_counts().to_dict(),
        largest_class=[counts.index[-1], int(counts.iloc[-1])], smallest_class=[counts.index[0], int(counts.iloc[0])],
        imbalance_ratio=float(counts.max() / counts.min()), healthy_frac=float(df.healthy.mean()),
        yellow_brown_hue_frac=yellow,
        tomato_share=float((df.crop == "Tomato").mean()),
    )
    split.to_csv(ARTIFACTS / "split_by_class.csv")
    (ARTIFACTS / "eda_summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False))
    print(crop)


if __name__ == "__main__":
    main()
