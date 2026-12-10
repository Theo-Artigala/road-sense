"""Calcule l'EcoIndex des pages du site AstroSort à partir des mesures navigateur.

Le site tourne en local, donc ecoindex.fr (qui exige une URL publique) ne peut
pas l'analyser. On mesure dans le navigateur les trois entrées de l'EcoIndex
(nombre d'éléments du DOM, nombre de requêtes, poids transféré en Ko) puis on
applique le calcul de la bibliothèque officielle `ecoindex-compute`
(GreenIT.fr / cnumr, https://github.com/cnumr/ecoindex_python_fullstack).

Usage : python 05_ecoindex.py mesures.json
  mesures.json = [{"page": ..., "dom": ..., "requests": ..., "size_kb": ...}, ...]
"""
import asyncio
import inspect
import json
import sys

import pandas as pd
from ecoindex.compute import compute_ecoindex

from common import OUT


def ecoindex(dom, requests, size_kb):
    result = compute_ecoindex(dom, size_kb, requests)
    if inspect.iscoroutine(result):
        result = asyncio.run(result)
    return {
        "score": result.score,
        "grade": result.grade.value,
        "ges_g": result.ges,
        "water_cl": result.water,
        "ecoindex_version": result.ecoindex_version,
    }


def main():
    pages = json.loads(open(sys.argv[1], encoding="utf-8").read())
    rows = [{**p, **ecoindex(p["dom"], p["requests"], p["size_kb"])} for p in pages]
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "ecoindex.csv", index=False, encoding="utf-8-sig")
    print(df.drop(columns="page").to_string(index=False))


if __name__ == "__main__":
    main()
