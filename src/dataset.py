"""Chargement de GTSRB et prétraitement des images."""

import torch
from torch.utils.data import DataLoader, Subset
from torchvision import datasets, transforms

from src.utils import project_path


def eval_transform(cfg):
    """Prétraitement sans augmentation : validation, test et prédiction."""
    size = cfg["data"]["image_size"]
    return transforms.Compose([
        transforms.Resize((size, size)),
        transforms.ToTensor(),
        transforms.Normalize(cfg["data"]["mean"], cfg["data"]["std"]),
    ])


def train_transform(cfg):
    """Prétraitement + augmentation légère pour l'entraînement.

    Pas de RandomHorizontalFlip : un panneau « tourner à gauche » retourné
    deviendrait « tourner à droite », ce qui fausserait les étiquettes.
    """
    size = cfg["data"]["image_size"]
    aug = cfg["augmentation"]
    return transforms.Compose([
        transforms.Resize((size, size)),
        transforms.RandomRotation(aug["rotation_deg"]),
        transforms.ColorJitter(brightness=aug["brightness"], contrast=aug["contrast"]),
        transforms.ToTensor(),
        transforms.Normalize(cfg["data"]["mean"], cfg["data"]["std"]),
    ])


def get_datasets(cfg):
    """Renvoie (train, validation, test).

    Le jeu de validation est une partie du train officiel. On crée deux objets
    GTSRB sur les mêmes fichiers : un avec augmentation (train), un sans (validation).
    """
    root = project_path(cfg["data"]["root"])
    train_full = datasets.GTSRB(root, split="train", transform=train_transform(cfg), download=True)
    val_full = datasets.GTSRB(root, split="train", transform=eval_transform(cfg), download=True)
    test = datasets.GTSRB(root, split="test", transform=eval_transform(cfg), download=True)

    # Découpage aléatoire mais reproductible (graine fixée)
    n = len(train_full)
    n_val = int(n * cfg["data"]["val_split"])
    generator = torch.Generator().manual_seed(cfg["seed"])
    perm = torch.randperm(n, generator=generator).tolist()
    val_idx, train_idx = perm[:n_val], perm[n_val:]

    return Subset(train_full, train_idx), Subset(val_full, val_idx), test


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
