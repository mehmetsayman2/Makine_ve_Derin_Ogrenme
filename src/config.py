"""Proje genelinde kullanılan yollar ve sabitler."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# Veri klasörü büyük olduğu için repo dışında tutulabilir: PLANT_DATA_DIR ortam değişkeni ile verilir.
DATA_DIR = Path(os.environ.get("PLANT_DATA_DIR", ROOT / "data"))
IMG_ROOT = DATA_DIR                      # split dosyalarındaki yollar "raw/color/..." ile başlar
SPLIT_DIR = DATA_DIR / "splits"
LEAF_MAP = DATA_DIR / "leaf_grouping" / "leaf-map.json"

# Repo içinde kalan çıktılar
ARTIFACTS = ROOT / "artifacts"           # metadata, metrikler, eğitim geçmişleri
FIGURES = ROOT / "figures"               # rapora girecek grafikler
CHECKPOINTS = Path(os.environ.get("PLANT_CKPT_DIR", DATA_DIR / "checkpoints"))  # model ağırlıkları (git dışı)

SEED = 42
IMG_SIZE = 224
VAL_FRACTION = 0.125                     # train kümesindeki yaprakların %12.5'i validation'a (≈ 70/10/20)

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

for d in (ARTIFACTS, FIGURES):
    d.mkdir(parents=True, exist_ok=True)


def short_name(cls: str) -> str:
    """'Tomato___Late_blight' -> 'Tomato: Late blight' (grafiklerde okunabilir etiket)."""
    crop, _, disease = cls.partition("___")
    crop = (crop.replace("_(including_sour)", "").replace("_(maize)", "")
                .replace(",_bell", " (bell)").replace("_", " "))
    disease = disease.replace("_", " ").strip()
    disease = {"Cercospora leaf spot Gray leaf spot": "Gray leaf spot",
               "Spider mites Two-spotted spider mite": "Spider mites",
               "Haunglongbing (Citrus greening)": "Citrus greening",
               "Leaf blight (Isariopsis Leaf Spot)": "Leaf blight",
               "Esca (Black Measles)": "Esca",
               "Tomato Yellow Leaf Curl Virus": "Yellow leaf curl virus",
               "Tomato mosaic virus": "Mosaic virus"}.get(disease, disease)
    return f"{crop}: {disease}"
