"""Chargement de GTSRB et prétraitement des images."""

import torch
from PIL import ImageOps
from torch.utils.data import DataLoader, Dataset, Subset
from torchvision import datasets, transforms

from src.utils import project_path

# --- Extension du jeu d'entraînement par miroir horizontal ---------------------------
# On ne retourne PAS les images au hasard (un « tourner à gauche » retourné deviendrait
# « tourner à droite » avec la mauvaise étiquette). On crée des images en plus, seulement
# pour les classes où l'on connaît la classe du panneau retourné :

# Panneaux symétriques : retournés, ils restent dans la même classe.
# 11 priorité intersection, 12 route prioritaire, 13 cédez le passage, 15 circulation
# interdite, 17 sens interdit, 18 danger, 22 chaussée déformée, 26 feux tricolores,
# 30 neige/verglas, 35 tout droit obligatoire.
CLASSES_SYMETRIQUES = [11, 12, 13, 15, 17, 18, 22, 26, 30, 35]

# Panneaux qui deviennent une AUTRE classe une fois retournés (gauche <-> droite).
# 19/20 virage gauche/droite, 33/34 tourner droite/gauche,
# 36/37 tout droit ou droite/gauche, 38/39 contournement droite/gauche.
CLASSES_ECHANGEES = {19: 20, 20: 19, 33: 34, 34: 33, 36: 37, 37: 36, 38: 39, 39: 38}


class GTSRBEtendu(Dataset):
    """Jeu d'entraînement = images d'origine + images retournées dont la classe est connue.

    Chaque élément est (index dans GTSRB, étiquette, retourner ou non).
    """

    def __init__(self, gtsrb, indices, transform):
        self.gtsrb = gtsrb          # GTSRB sans transform : renvoie des images PIL
        self.transform = transform
        self.elements = []
        for i in indices:
            label = gtsrb._samples[i][1]
            self.elements.append((i, label, False))          # image d'origine
            if label in CLASSES_SYMETRIQUES:
                self.elements.append((i, label, True))       # miroir, même classe
            elif label in CLASSES_ECHANGEES:
                self.elements.append((i, CLASSES_ECHANGEES[label], True))  # miroir, autre classe

    def __len__(self):
        return len(self.elements)

    def __getitem__(self, k):
        i, label, retourner = self.elements[k]
        image, _ = self.gtsrb[i]
        if retourner:
            image = ImageOps.mirror(image)
        return self.transform(image), label


def eval_transform(cfg):
    """Prétraitement sans augmentation : validation, test et prédiction."""
    size = cfg["data"]["image_size"]
    return transforms.Compose([
        transforms.Resize((size, size)),
        transforms.ToTensor(),
        transforms.Normalize(cfg["data"]["mean"], cfg["data"]["std"]),
    ])


def train_transform(cfg):
    """Prétraitement + augmentation aléatoire pour l'entraînement.

    - géométrie : rotation, petit décalage et zoom (imite un recadrage imparfait du détecteur)
    - perspective légère (panneau vu de biais)
    - luminosité / contraste, et un léger flou de temps en temps (bougé, mise au point)
    Pas de retournement aléatoire (voir GTSRBEtendu pour les miroirs contrôlés).
    """
    size = cfg["data"]["image_size"]
    aug = cfg["augmentation"]
    return transforms.Compose([
        transforms.Resize((size, size)),
        transforms.RandomAffine(degrees=aug["rotation_deg"],
                                translate=(aug["translate"], aug["translate"]),
                                scale=(1 - aug["scale"], 1 + aug["scale"])),
        transforms.RandomPerspective(distortion_scale=aug["perspective"], p=aug["perspective_p"]),
        transforms.ColorJitter(brightness=aug["brightness"], contrast=aug["contrast"]),
        transforms.RandomApply([transforms.GaussianBlur(3, sigma=(0.1, 1.0))], p=aug["blur_p"]),
        transforms.ToTensor(),
        transforms.Normalize(cfg["data"]["mean"], cfg["data"]["std"]),
    ])


def get_datasets(cfg):
    """Renvoie (train, validation, test).

    Le jeu de validation est une partie du train officiel (images d'origine, sans
    augmentation). Le train reçoit l'augmentation et, si activée, l'extension par miroir.
    """
    root = project_path(cfg["data"]["root"])
    train_brut = datasets.GTSRB(root, split="train", download=True)  # images PIL
    val_full = datasets.GTSRB(root, split="train", transform=eval_transform(cfg), download=True)
    test = datasets.GTSRB(root, split="test", transform=eval_transform(cfg), download=True)

    # Découpage aléatoire mais reproductible (graine fixée)
    n = len(train_brut)
    n_val = int(n * cfg["data"]["val_split"])
    generator = torch.Generator().manual_seed(cfg["seed"])
    perm = torch.randperm(n, generator=generator).tolist()
    val_idx, train_idx = perm[:n_val], perm[n_val:]

    if cfg["augmentation"]["flip_extension"]:
        train_set = GTSRBEtendu(train_brut, train_idx, train_transform(cfg))
    else:
        train_brut.transform = train_transform(cfg)
        train_set = Subset(train_brut, train_idx)
    return train_set, Subset(val_full, val_idx), test


def get_loaders(cfg):
    """Crée les DataLoader PyTorch à partir des trois jeux de données."""
    train_set, val_set, test_set = get_datasets(cfg)
    bs = cfg["training"]["batch_size"]
    nw = cfg["data"]["num_workers"]
    generator = torch.Generator().manual_seed(cfg["seed"])
    train_loader = DataLoader(train_set, batch_size=bs, shuffle=True, num_workers=nw, generator=generator)
    val_loader = DataLoader(val_set, batch_size=bs, shuffle=False, num_workers=nw)
    test_loader = DataLoader(test_set, batch_size=cfg["inference"]["batch_size"], shuffle=False, num_workers=nw)
    return train_loader, val_loader, test_loader
