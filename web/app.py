"""Site web RoadSense : backend FastAPI.

Lancement (depuis la racine du projet) :  python -m web.app
Puis ouvrir http://127.0.0.1:8000

- Le modèle est chargé UNE SEULE FOIS au démarrage (pas à chaque requête).
- Les pages HTML/CSS/JS sont servies telles quelles depuis web/static/.
- L'API POST /api/predict reçoit une image et renvoie la prédiction en JSON.
- L'API POST /api/inscription crée une clé API de test (stockée dans web/inscriptions.json).
"""

import hashlib
import io
import json
import re
import secrets
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import uvicorn
from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError
from pydantic import BaseModel, Field

from src.predict import Predictor

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"
INSCRIPTIONS_FILE = WEB_DIR / "inscriptions.json"  # ignoré par git : données personnelles
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 Mo maximum par image
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")

# Le prédicteur est stocké ici une fois chargé
state = {}
verrou_inscriptions = threading.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Exécuté au démarrage du serveur : on charge le modèle une seule fois."""
    state["predictor"] = Predictor()
    print(f"Modèle chargé sur {state['predictor'].device}")
    yield
    state.clear()


app = FastAPI(title="RoadSense", lifespan=lifespan)


# --- Pages -----------------------------------------------------------------

PAGES = {
    "/": "index.html",
    "/fonctionnement": "fonctionnement.html",
    "/impact": "impact.html",
    "/demo": "demo.html",
    "/inscription": "inscription.html",
}


def _page(fichier):
    return lambda: FileResponse(STATIC_DIR / fichier)


for route, fichier in PAGES.items():
    app.add_api_route(route, _page(fichier), methods=["GET"], include_in_schema=False)


# --- Clés API ----------------------------------------------------------------

def _hacher(cle: str) -> str:
    return hashlib.sha256(cle.encode("utf-8")).hexdigest()


def _lire_inscriptions():
    if not INSCRIPTIONS_FILE.exists():
        return []
    with open(INSCRIPTIONS_FILE, encoding="utf-8") as f:
        return json.load(f)


def _ecrire_inscriptions(inscriptions):
    with open(INSCRIPTIONS_FILE, "w", encoding="utf-8") as f:
        json.dump(inscriptions, f, ensure_ascii=False, indent=2)


def _inscription_pour_cle(cle: str):
    empreinte = _hacher(cle)
    return next((i for i in _lire_inscriptions() if i["cle_sha256"] == empreinte), None)


class Inscription(BaseModel):
    nom: str = Field(min_length=2, max_length=80)
    entreprise: str = Field(min_length=2, max_length=120)
    email: str = Field(max_length=160)
    profil: Literal["constructeur", "equipementier", "startup", "navettes", "autre"]
    offre: Literal["licence", "api", "fine-tuning"]
    consentement: bool


@app.post("/api/inscription", status_code=201)
def inscription(donnees: Inscription):
    """Crée une clé API de test. La clé n'est renvoyée qu'une fois : seule son empreinte est stockée."""
    email = donnees.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=422, detail="Adresse e-mail invalide.")
    if not donnees.consentement:
        raise HTTPException(status_code=422, detail="Le consentement est nécessaire pour créer la clé.")

    cle = "rs_test_" + secrets.token_urlsafe(24)
    with verrou_inscriptions:
        inscriptions = _lire_inscriptions()
        if any(i["email"] == email for i in inscriptions):
            raise HTTPException(status_code=409, detail="Une clé existe déjà pour cette adresse e-mail.")
        inscriptions.append({
            "nom": donnees.nom.strip(),
            "entreprise": donnees.entreprise.strip(),
            "email": email,
            "profil": donnees.profil,
            "offre": donnees.offre,
            "cle_prefixe": cle[:12],
            "cle_sha256": _hacher(cle),
            "cree_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        })
        _ecrire_inscriptions(inscriptions)
    return {"cle": cle, "entreprise": donnees.entreprise.strip(), "offre": donnees.offre}


@app.get("/api/cle")
def verifier_cle(x_api_key: str = Header(...)):
    """Vérifie une clé API (en-tête X-API-Key)."""
    inscrit = _inscription_pour_cle(x_api_key)
    if not inscrit:
        raise HTTPException(status_code=401, detail="Clé API inconnue.")
    return {"valide": True, "entreprise": inscrit["entreprise"], "offre": inscrit["offre"]}


# --- Prédiction --------------------------------------------------------------

@app.get("/api/health")
def health():
    """Petit point de contrôle : le serveur répond et le modèle est chargé."""
    return {"status": "ok", "modele_charge": "predictor" in state}


@app.post("/api/predict")
async def predict(image: UploadFile = File(...), x_api_key: str | None = Header(default=None)):
    """Reçoit une image (formulaire multipart) et renvoie classe, nom FR, confiance, latence.

    L'en-tête X-API-Key est facultatif (la démo s'en passe) ; s'il est fourni, il doit être valide.
    """
    if x_api_key is not None and not _inscription_pour_cle(x_api_key):
        raise HTTPException(status_code=401, detail="Clé API inconnue.")
    data = await image.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image trop lourde (5 Mo maximum).")
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=400, detail="Fichier non reconnu comme une image.")
    return state["predictor"].predict(img)


# Fichiers statiques (CSS, JS, images) servis sous /static
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
