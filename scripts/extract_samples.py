"""Copie quelques images du jeu de test GTSRB dans le site (web/static/img/exemples/).

Lancement : python -m scripts.extract_samples
Les images sont redimensionnées en 64x64 et enregistrées en PNG optimisé.
"""
from torchvision import datasets
from src.utils import load_config, project_path

# Classes choisies pour la démo (une image par classe)
CLASSES = [1, 13, 14, 17, 25, 28, 33, 40]


def main():
    cfg = load_config()
    test = datasets.GTSRB(project_path(cfg["data"]["root"]), split="test", download=True)
    out = project_path("web/static/img/exemples")
    out.mkdir(parents=True, exist_ok=True)
    found = {}
    # _samples = liste de (chemin, classe) ; on prend la première image assez grande de chaque classe
    for path, label in test._samples:
        if label in CLASSES and label not in found:
            from PIL import Image
            img = Image.open(path).convert("RGB")
            if min(img.size) >= 40:
                found[label] = img.resize((64, 64), Image.LANCZOS)
    for label, img in found.items():
        img.save(out / f"classe_{label:02d}.png", optimize=True)
        print("écrit", out / f"classe_{label:02d}.png")


if __name__ == "__main__":
    main()
