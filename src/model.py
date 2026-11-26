"""Architecture du CNN RoadSense (volontairement légère)."""

import torch
from torch import nn


def conv_block(in_ch, out_ch):
    """Un bloc = convolution 3x3 + BatchNorm + ReLU + MaxPool (divise la taille par 2)."""
    return nn.Sequential(
        nn.Conv2d(in_ch, out_ch, kernel_size=3, padding=1),
        nn.BatchNorm2d(out_ch),
        nn.ReLU(inplace=True),
        nn.MaxPool2d(2),
    )


class RoadSenseCNN(nn.Module):
    """CNN à 3 blocs convolutifs pour des images 3x32x32 et 43 classes.

    32x32 -> bloc1 -> 16x16 -> bloc2 -> 8x8 -> bloc3 -> 4x4
    puis aplatissement, dropout, une couche dense cachée et la couche de sortie.
    """

    def __init__(self, channels=(32, 64, 128), hidden=256, dropout=0.5, num_classes=43, image_size=32):
        super().__init__()
        c1, c2, c3 = channels
        self.features = nn.Sequential(
            conv_block(3, c1),
            conv_block(c1, c2),
            conv_block(c2, c3),
        )
        side = image_size // 8  # trois MaxPool de facteur 2
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Dropout(dropout),
            nn.Linear(c3 * side * side, hidden),
            nn.ReLU(inplace=True),
            nn.Dropout(dropout),
            nn.Linear(hidden, num_classes),
        )

    def forward(self, x):
        return self.classifier(self.features(x))


def build_model(cfg):
    """Construit le modèle à partir de la section « model » du config.yaml."""
    m = cfg["model"]
    return RoadSenseCNN(
        channels=tuple(m["channels"]),
        hidden=m["hidden"],
        dropout=m["dropout"],
        num_classes=m["num_classes"],
        image_size=cfg["data"]["image_size"],
    )


def count_parameters(model):
    """Nombre de paramètres entraînables."""
    return sum(p.numel() for p in model.parameters() if p.requires_grad)


def load_trained_model(model_file, device):
    """Recharge un modèle sauvegardé (state_dict + config) et le passe en mode évaluation."""
    checkpoint = torch.load(model_file, map_location=device, weights_only=False)
    cfg = checkpoint["config"]
    model = build_model(cfg)
    model.load_state_dict(checkpoint["state_dict"])
    model.to(device).eval()
    return model, cfg
