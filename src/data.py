"""Dataset sınıfı, ön işleme ve veri artırma (augmentation) dönüşümleri."""
import json

import pandas as pd
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset
from torchvision import transforms as T

from src.config import ARTIFACTS, IMAGENET_MEAN, IMAGENET_STD, IMG_ROOT, IMG_SIZE


def train_transform(size: int = IMG_SIZE):
    # Veri artırma: yaprak her yönde çekilebilir (flip/rotation), ışık koşulları değişebilir (color jitter),
    # yaprak kadrajda farklı büyüklükte olabilir (random resized crop).
    return T.Compose([
        T.RandomResizedCrop(size, scale=(0.7, 1.0)),
        T.RandomHorizontalFlip(),
        T.RandomVerticalFlip(),
        T.RandomRotation(20),
        T.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2, hue=0.02),
        T.ToTensor(),                                  # 0-255 -> 0-1
        T.Normalize(IMAGENET_MEAN, IMAGENET_STD),      # ImageNet istatistikleriyle standardizasyon
    ])


def eval_transform(size: int = IMG_SIZE):
    return T.Compose([
        T.Resize((size, size)),                        # 256x256 -> 224x224
        T.ToTensor(),
        T.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])


def denormalize(x: torch.Tensor) -> torch.Tensor:
    mean = torch.tensor(IMAGENET_MEAN, device=x.device).view(-1, 1, 1)
    std = torch.tensor(IMAGENET_STD, device=x.device).view(-1, 1, 1)
    return (x * std + mean).clamp(0, 1)


class LeafDataset(Dataset):
    def __init__(self, df: pd.DataFrame, transform, root=IMG_ROOT):
        self.paths = df.path.tolist()
        self.y = df.y.tolist()
        self.transform = transform
        self.root = root

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, i):
        img = Image.open(self.root / self.paths[i]).convert("RGB")
        return self.transform(img), self.y[i]


def load_metadata():
    df = pd.read_csv(ARTIFACTS / "metadata.csv")
    classes = json.loads((ARTIFACTS / "classes.json").read_text(encoding="utf-8"))
    return df, classes


def make_loaders(batch_size=64, workers=4, size=IMG_SIZE):
    """Windows'ta her worker torch'u yeniden yükler (yüksek bellek); bu yüzden worker sayısı düşük tutulur."""
    df, classes = load_metadata()
    ev_workers = max(1, workers // 2)

    def kw(w):
        return dict(batch_size=batch_size, num_workers=w, pin_memory=True, persistent_workers=w > 0)

    loaders = {
        "train": DataLoader(LeafDataset(df[df.split == "train"], train_transform(size)), shuffle=True,
                            drop_last=True, **kw(workers)),
        "val": DataLoader(LeafDataset(df[df.split == "val"], eval_transform(size)), shuffle=False, **kw(ev_workers)),
        # test yalnızca değerlendirmede kullanılır: kalıcı worker açmasın
        "test": DataLoader(LeafDataset(df[df.split == "test"], eval_transform(size)), shuffle=False,
                           batch_size=batch_size, num_workers=ev_workers, pin_memory=True),
    }
    return loaders, classes, df
