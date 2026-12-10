"""Retélécharge le dataset SDSS avec le script d'AstroSort.

Seul changement : 20 connexions simultanées au lieu de 100, pour ne pas
saturer le serveur public SkyServer. La requête SQL, le filtrage et la taille
des images sont ceux du groupe.
"""
from common import load_astro_module

download = load_astro_module("download_dataset")
download.MAX_WORKERS = 20

if __name__ == "__main__":
    download.main()
