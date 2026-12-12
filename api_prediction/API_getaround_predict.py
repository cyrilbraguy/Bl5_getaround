# API de prédiction du prix de location Getaround
# Lancer : uvicorn API_getaround_predict:app --port 8000

import os
from typing import List, Union

import mlflow
import pandas as pd
from dotenv import load_dotenv
from fastapi import Body, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

load_dotenv()

# Variables d'environnement à définir dans un fichier .env :
# MLFLOW_TRACKING_URI="..."
MLFLOW_TRACKING_URI = os.environ["MLFLOW_TRACKING_URI"]
REGISTERED_MODEL_NAME = "getaround"
MODEL_ALIAS = "production"

# Ordre des colonnes attendu dans chaque voiture de "input"
COLONNES = [
    "model_key", "mileage", "engine_power", "fuel", "paint_color", "car_type",
    "private_parking_available", "has_gps", "has_air_conditioning",
    "automatic_car", "has_getaround_connect", "has_speed_regulator", "winter_tires",
]

EXEMPLES_VOITURES = [
    ["Citroën", 97097, 160, "diesel", "silver", "convertible",
     True, True, False, False, False, True, True],
    ["Renault", 109839, 135, "diesel", "black", "sedan",
     True, True, False, False, True, False, True],
    ["Peugeot", 80000, 110, "petrol", "white", "hatchback",
     False, True, True, False, False, True, False],
]

mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
MODEL = mlflow.pyfunc.load_model(f"models:/{REGISTERED_MODEL_NAME}@{MODEL_ALIAS}")


class PredictionRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"input": EXEMPLES_VOITURES[:1]}]
        }
    )

    input: List[List[Union[bool, str, int, float]]] = Field(
        ..., description=f"Une liste de valeurs par voiture, dans cet ordre : {', '.join(COLONNES)}"
    )


class PredictionResponse(BaseModel):
    predictions: List[float]


app = FastAPI(
    title="Getaround — Prédiction du prix de location",
    description=(
        "<small>by cyril Braguy bootcamp Jedha Data Science full stack dsfs-ft-41 2026</small>"
        "\n\nPrédit le prix de location journalier (€/jour) d'une ou plusieurs voitures."
    ),
    version="0.2",
)


@app.get("/")
def accueil():
    return {"message": "API de prédiction du prix de location Getaround", "docs": "/docs"}


@app.post("/predict", response_model=PredictionResponse)
def predict(request: PredictionRequest = Body(openapi_examples={
    "une_voiture": {
        "summary": "Une voiture",
        "value": {"input": EXEMPLES_VOITURES[:1]},
    },
    "trois_voitures": {
        "summary": "Trois voitures",
        "value": {"input": EXEMPLES_VOITURES},
    },
})):
    """predict pour une ou plusieurs voitures

    Args:
        request (PredictionRequest): Requête contenant les informations des voitures à prédire.

    Returns:
        dict: Dictionnaire contenant les prédictions sous la clé "predictions".
        de type 
        {
        "predictions":[6,6]
        }
    """
    lignes = request.input
    if not lignes:
        raise HTTPException(status_code=422, detail="'input' ne peut pas être vide")

    for i, ligne in enumerate(lignes):
        if len(ligne) != len(COLONNES):
            raise HTTPException(
                status_code=422,
                detail=f"La voiture {i} a {len(ligne)} valeurs, {len(COLONNES)} attendues : {COLONNES}",
            )

    exemples = pd.DataFrame(lignes, columns=COLONNES)
    try:
        predictions = MODEL.predict(exemples)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur de prédiction : {e}")

    return {"predictions": [round(float(p), 2) for p in predictions]}
