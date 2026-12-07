from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import pandas as pd
import joblib
import os

# ============================================================
# AI ROAD ACCIDENT RISK PREDICTION API
# ============================================================

app = FastAPI(
    title="AI Road Accident Risk Prediction API",
    description="API for predicting road accident risk in Hyderabad",
    version="1.0.0"
)

# ------------------------------------------------------------
# Load trained model
# ------------------------------------------------------------

MODEL_PATH = "models/accident_risk_model.pkl"
FEATURE_PATH = "models/model_features.pkl"

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(
        f"Model not found: {MODEL_PATH}"
    )

if not os.path.exists(FEATURE_PATH):
    raise FileNotFoundError(
        f"Feature file not found: {FEATURE_PATH}"
    )

model = joblib.load(MODEL_PATH)
features = joblib.load(FEATURE_PATH)

# ------------------------------------------------------------
# Request format
# ------------------------------------------------------------

class RiskRequest(BaseModel):

    accidents_2023: float
    accidents_2024: float
    fatalities_2023: float
    fatalities_2024: float


# ------------------------------------------------------------
# Root endpoint
# ------------------------------------------------------------

@app.get("/")
def home():

    return {
        "message": "AI Road Accident Risk Prediction API",
        "status": "running"
    }


# ------------------------------------------------------------
# Health check
# ------------------------------------------------------------

@app.get("/health")
def health():

    return {
        "status": "healthy",
        "model_loaded": True,
        "model": "Gradient Boosting"
    }


# ------------------------------------------------------------
# Risk prediction
# ------------------------------------------------------------

@app.post("/predict")
def predict_risk(request: RiskRequest):

    try:

        input_data = pd.DataFrame(
            [[
                request.accidents_2023,
                request.accidents_2024,
                request.fatalities_2023,
                request.fatalities_2024
            ]],
            columns=features
        )

        # ML prediction
        predicted_accidents = model.predict(
            input_data
        )[0]

        # Prevent negative prediction
        predicted_accidents = max(
            0,
            predicted_accidents
        )

        # ----------------------------------------------------
        # Convert prediction to risk score
        # ----------------------------------------------------

        # Current model's maximum expected prediction
        # is approximately 6.88 for the training dataset.
        max_reference = 6.88

        risk_score = (
            predicted_accidents /
            max_reference
        ) * 100

        risk_score = min(
            100,
            max(0, risk_score)
        )

        # ----------------------------------------------------
        # Risk category
        # ----------------------------------------------------

        if risk_score >= 60:

            risk_level = "HIGH"

        elif risk_score >= 30:

            risk_level = "MEDIUM"

        else:

            risk_level = "LOW"

        return {

            "predicted_accidents": round(
                predicted_accidents,
                2
            ),

            "risk_score": round(
                risk_score,
                2
            ),

            "risk_level": risk_level

        }

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail=str(e)
        )