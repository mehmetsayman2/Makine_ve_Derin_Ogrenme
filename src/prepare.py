"""Metadata tablosunu oluşturur: her görüntü için yol, sınıf, bitki, hastalık, leaf_id ve split.

- Test kümesi: veri setinin resmi (yaprak bazlı) test bölmesi.
- Validation: resmi train kümesinden, her sınıfta yaprakların %12.5'i seçilerek ayrılır.
  Aynı fiziksel yaprağın tüm fotoğrafları aynı kümede kalır -> veri sızıntısı (leakage) yok.

Kullanım:  python -m src.prepare
"""
import json

import numpy as np
import pandas as pd
from PIL import Image

from src.config import ARTIFACTS, IMG_ROOT, LEAF_MAP, SEED, SPLIT_DIR, VAL_FRACTION


def leaf_id_for(file_rel_path: str, class_name: str, leaf_map: dict) -> str:
    """Veri setinin resmi yükleyicisindeki (plant_village.py) leaf_id mantığının birebir karşılığı."""
    file_name = file_rel_path.split("/")[-1]
    ident = file_name.replace("_final_masked", "")
    if "___" in ident:
        ident = ident.split("___")[-1]
    ident = ident.split("copy")[0]
    for ext in (".jpg", ".JPG", ".png", ".PNG"):
        ident = ident.replace(ext, "")
    ident = ident.strip()
    key = ident.lower().strip()
    if key in leaf_map:
        sugg = leaf_map[key]
        if len(sugg) == 1:
            return sugg[0]
        for s in sugg:
            if class_name in s:
                return s
    return f"fallback_{ident}"


def main():
    leaf_map = json.loads(LEAF_MAP.read_text(encoding="utf-8"))
    rows = []
    for split in ("train", "test"):
        for line in (SPLIT_DIR / f"color_{split}.txt").read_text(encoding="utf-8").splitlines():
            p = line.strip()
            if not p:
                continue
            cls = p.split("/")[2]
            crop, _, disease = cls.partition("___")
            rows.append(dict(path=p, label=cls, crop=crop, disease=disease,
                             healthy=disease == "healthy",
                             leaf_id=leaf_id_for(p, cls, leaf_map), split=split))
    df = pd.DataFrame(rows)

    # Resmi bölmede bazı yapraklar (leaf-map'te bulunmayan, aynı orijinal dosya adına sahip kopyalar)
    # hem train hem test'te yer alıyor. Sızıntıyı önlemek için bu yaprakların test görüntüleri train'e alınır.
    both = df.groupby("leaf_id").split.nunique()
    both = both[both > 1].index
    moved = int(((df.split == "test") & df.leaf_id.isin(both)).sum())
    df.loc[df.leaf_id.isin(both), "split"] = "train"
    print(f"train/test arasında bölünmüş yaprak: {len(both)} -> {moved} test görüntüsü train'e taşındı")

    # Validation: resmi train içinden, sınıf başına yaprak grupları seçilerek
    rng = np.random.default_rng(SEED)
    tr = df[df.split == "train"]
    val_leaves = set()
    for _, g in tr.groupby("label"):
        leaves = np.array(sorted(g.leaf_id.unique()), dtype=object)
        rng.shuffle(leaves)
        val_leaves.update(leaves[: max(1, round(len(leaves) * VAL_FRACTION))])
    df.loc[(df.split == "train") & df.leaf_id.isin(val_leaves), "split"] = "val"

    classes = sorted(df.label.unique())
    df["y"] = df.label.map({c: i for i, c in enumerate(classes)})

    missing = [p for p in df.path if not (IMG_ROOT / p).exists()]
    print(f"eksik dosya: {len(missing)}")
    df = df[~df.path.isin(missing)].reset_index(drop=True)

    # Görüntü boyutları (örneklem) – ön işleme kararı için
    sample = df.sample(500, random_state=SEED)
    sizes = pd.Series([Image.open(IMG_ROOT / p).size for p in sample.path]).value_counts()
    print("örneklem görüntü boyutları:\n", sizes.head())

    # Sızıntı kontrolü: hiçbir leaf_id iki farklı kümede olmamalı
    leak = df.groupby("leaf_id").split.nunique().gt(1).sum()
    print(f"birden fazla kümeye düşen yaprak sayısı: {leak}")

    (ARTIFACTS / "prepare_log.json").write_text(json.dumps(dict(
        leaves_split_across_official=len(both), test_images_moved_to_train=moved,
        split_sizes=df.split.value_counts().to_dict(), n_leaves=int(df.leaf_id.nunique()),
        cross_split_leaves_after=int(leak)), indent=1), encoding="utf-8")
    df.to_csv(ARTIFACTS / "metadata.csv", index=False)
    (ARTIFACTS / "classes.json").write_text(json.dumps(classes, indent=1), encoding="utf-8")
    print(df.split.value_counts())
    print(f"sınıf: {len(classes)}  toplam: {len(df)}  benzersiz yaprak: {df.leaf_id.nunique()}")


if __name__ == "__main__":
    main()
