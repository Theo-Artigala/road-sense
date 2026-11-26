"""Prédiction sur une seule image.

Lancement :  python -m src.predict chemin/vers/image.png
Affiche la classe, son nom en français, la confiance et le temps de prédiction.
Les fonctions load_predictor / predict_image sont aussi utilisées par le site web.
"""

import argparse
import time

import torch
from PIL import Image

from src.dataset import eval_transform
from src.model import load_trained_model
from src.utils import get_device, load_class_names, load_config, project_path


class Predictor:
    """Garde en mémoire le modèle, le prétraitement et les noms de classes."""

    def __init__(self, model_file=None):
        cfg = load_config()
        self.device = get_device()
        model_file = model_file or project_path(cfg["paths"]["model_file"])
        self.model, model_cfg = load_trained_model(model_file, self.device)
        self.transform = eval_transform(model_cfg)  # même prétraitement qu'à l'entraînement
        self.class_names = load_class_names()

    def predict(self, image: Image.Image):
        """Renvoie un dictionnaire avec la classe, le nom FR, la confiance et la latence."""
        start = time.perf_counter()
        x = self.transform(image.convert("RGB")).unsqueeze(0).to(self.device)
        with torch.no_grad():
            probs = torch.softmax(self.model(x), dim=1)[0]
        conf, cls = probs.max(0)
        latency_ms = (time.perf_counter() - start) * 1000
        top_conf, top_cls = probs.topk(5)
        return {
            "classe": int(cls),
            "nom": self.class_names[int(cls)],
            "confiance": round(float(conf), 4),
            "latence_ms": round(latency_ms, 2),
            # les 5 classes les plus probables (ajout compatible : les champs ci-dessus ne changent pas)
            "top5": [
                {"classe": int(c), "nom": self.class_names[int(c)], "confiance": round(float(p), 4)}
                for p, c in zip(top_conf, top_cls)
            ],
        }


def main():
    parser = argparse.ArgumentParser(description="Classifie un panneau routier (image recadrée).")
    parser.add_argument("image", help="chemin de l'image (png, jpg, ppm...)")
    args = parser.parse_args()

    predictor = Predictor()
    result = predictor.predict(Image.open(args.image))
    print(f"Classe     : {result['classe']}")
    print(f"Nom        : {result['nom']}")
    print(f"Confiance  : {result['confiance'] * 100:.2f} %")
    print(f"Latence    : {result['latence_ms']:.2f} ms")


if __name__ == "__main__":
    main()
