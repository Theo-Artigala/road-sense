"""Construit un jeu de test indépendant (750 galaxies + 750 étoiles).

Le dataset d'AstroSort est fait des premiers objets du catalogue triés par
objID croissant (TOP 25 000 candidats par classe). On prend ici les objets
de fin de catalogue (ORDER BY objID DESC) avec exactement les mêmes filtres
(PhotoPrimary, clean = 1, 14 <= r <= 20, même filtre htmID) : ces objets ne
peuvent pas avoir servi à entraîner leurs modèles, et viennent d'autres
zones du ciel (l'objID encode le run et le champ SDSS).

Les images sont récupérées avec la fonction download_image du groupe
(même cutout 128x128, même échelle 0.396"/px, même validation).
"""
import io
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from common import ASTRO_LARGE, OUT, load_astro_module

download = load_astro_module("download_dataset")
download.DATA_DIR = ASTRO_LARGE / "data" / "independent"
PER_CLASS = 750
CLASSES = {"galaxy": 3, "star": 6}


def catalog(object_type):
    query = f"""
    SELECT TOP {PER_CLASS * 2} objID, ra, dec, type, r
    FROM PhotoPrimary
    WHERE type = {object_type}
        AND clean = 1
        AND r BETWEEN 14 AND 20
        AND (htmID * 37 & 0x000000000000FFFF) < 50000
    ORDER BY objID DESC
    """
    response = requests.get(download.SQL_URL,
                            params={"cmd": query, "format": "csv"}, timeout=180)
    response.raise_for_status()
    df = pd.read_csv(io.StringIO(response.text), comment="#", dtype={"objID": "string"})
    return df.dropna(subset=["objID", "ra", "dec"])


def main():
    rows = []
    # Mêmes indices que train_models.py : 0 = galaxy, 1 = star
    for label, (name, object_type) in enumerate(CLASSES.items()):
        cat = catalog(object_type)
        print(name, "candidats :", len(cat))
        ok = []
        with ThreadPoolExecutor(max_workers=16) as pool:
            for record, result in zip(
                    cat.to_dict("records"),
                    pool.map(lambda r: download.download_image(r, name),
                             cat.to_dict("records"))):
                if result["status"] in ("downloaded", "already_exists"):
                    ok.append({"objID": record["objID"], "r": record["r"],
                               "ra": record["ra"], "dec": record["dec"]})
        for item in ok[:PER_CLASS]:
            rows.append({
                "path": str((download.DATA_DIR / name / f"{item['objID']}.jpg").resolve()),
                "label": label, "class": name, **item, "split": "independent"})
        print(name, "images valides :", len(ok))
    df = pd.DataFrame(rows)
    df.to_csv(ASTRO_LARGE / "data" / "independent.csv", index=False)
    df.to_csv(OUT / "independent_test_set.csv", index=False)
    print(df.groupby("class").size())


if __name__ == "__main__":
    main()
