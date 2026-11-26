"""Site web RoadSense : backend FastAPI.

Lancement (depuis la racine du projet) :  python -m web.app
Puis ouvrir http://127.0.0.1:8000

- Le modèle est chargé UNE SEULE FOIS au démarrage (pas à chaque requête).
- Les pages HTML/CSS/JS sont servies telles quelles depuis web/static/.
- L'API POST /api/predict reçoit une image et renvoie la prédiction en JSON.
"""

import io
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, UnidentifiedImageError

from src.predict import Predictor

STATIC_DIR = Path(__file__).resolve().parent / "static"
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 Mo maximum par image

# Le prédicteur est stocké ici une fois chargé
state = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Exécuté au démarrage du serveur : on charge le modèle une seule fois."""
    state["predictor"] = Predictor()
    print(f"Modèle chargé sur {state['predictor'].device}")
    yield
    state.clear()


app = FastAPI(title="RoadSense", lifespan=lifespan)


@app.get("/")
def page_accueil():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/demo")
def page_demo():
    return FileResponse(STATIC_DIR / "demo.html")


@app.get("/api/health")
def health():
    """Petit point de contrôle : le serveur répond et le modèle est chargé."""
    return {"status": "ok", "modele_charge": "predictor" in state}


@app.post("/api/predict")
async def predict(image: UploadFile = File(...)):
    """Reçoit une image (formulaire multipart) et renvoie classe, nom FR, confiance, latence."""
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
