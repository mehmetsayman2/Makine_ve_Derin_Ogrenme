"""Model tanımları: sıfırdan basit CNN (baseline) ve ImageNet ön-eğitimli EfficientNet-B0 (transfer learning)."""
import torch.nn as nn
from torchvision import models


def conv_block(c_in, c_out):
    # Conv3x3 -> BatchNorm -> ReLU, iki kez; ardından 2x2 MaxPool ile uzamsal boyut yarıya iner.
    return nn.Sequential(
        nn.Conv2d(c_in, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
        nn.Conv2d(c_out, c_out, 3, padding=1, bias=False), nn.BatchNorm2d(c_out), nn.ReLU(inplace=True),
        nn.MaxPool2d(2),
    )


class SimpleCNN(nn.Module):
    """Baseline: 4 konvolüsyon bloğu (32-64-128-256 filtre) + Global Average Pooling + Dropout + Dense(38).

    224x224 girdi -> 112 -> 56 -> 28 -> 14 uzamsal boyut. GAP, tam bağlı katmana göre çok daha az
    parametre kullanır ve aşırı öğrenmeyi (overfitting) azaltır.
    """

    def __init__(self, n_classes: int):
        super().__init__()
        self.features = nn.Sequential(conv_block(3, 32), conv_block(32, 64),
                                      conv_block(64, 128), conv_block(128, 256))
        self.pool = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Sequential(nn.Flatten(), nn.Dropout(0.3), nn.Linear(256, n_classes))

    def forward(self, x):
        return self.classifier(self.pool(self.features(x)))


def efficientnet_b0(n_classes: int, pretrained: bool = True):
    """ImageNet üzerinde ön-eğitilmiş EfficientNet-B0; son sınıflandırma katmanı 38 sınıfa göre değiştirilir."""
    w = models.EfficientNet_B0_Weights.IMAGENET1K_V1 if pretrained else None
    m = models.efficientnet_b0(weights=w)
    m.classifier = nn.Sequential(nn.Dropout(0.3), nn.Linear(m.classifier[1].in_features, n_classes))
    return m


def build_model(name: str, n_classes: int):
    if name == "simple_cnn":
        return SimpleCNN(n_classes)
    if name == "efficientnet_b0":
        return efficientnet_b0(n_classes)
    raise ValueError(name)


def gradcam_target_layer(name: str, model):
    """Grad-CAM için son konvolüsyon katmanı."""
    if name == "simple_cnn":
        return model.features[-1][-3]      # son bloğun son ReLU'su (MaxPool öncesi)
    return model.features[-1]               # EfficientNet son Conv-BN-SiLU bloğu


def count_params(model):
    return sum(p.numel() for p in model.parameters()), sum(p.numel() for p in model.parameters() if p.requires_grad)
