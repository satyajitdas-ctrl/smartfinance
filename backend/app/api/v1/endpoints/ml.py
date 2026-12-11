from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.ml import (
    CategoryPredictRequest,
    CategoryPredictResponse,
    CorrectionCreate,
    AnomalyItem,
    ForecastResponse,
)
from app.ml.categorizer import categorizer
from app.services.ml_service import MLService
from app.api.deps import get_current_user, get_optional_user_id

router = APIRouter()


@router.post("/predict-category", response_model=CategoryPredictResponse, summary="Predict Expense Category with ML")
def predict_category(
    payload: CategoryPredictRequest,
    db: Session = Depends(get_db),
    user_id: Optional[int] = Depends(get_optional_user_id),
):
    """Predicts expense category using active-learning user memory + TF-IDF Logistic Regression."""
    result = MLService(db).predict_category(payload.description, user_id=user_id)
    return CategoryPredictResponse(**result)


@router.post("/correct-category", summary="Submit Category Correction for Active Learning")
def correct_category(
    correction: CorrectionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Stores user corrections to improve personalized future ML predictions."""
    return MLService(db).record_correction(current_user.id, correction)


@router.get("/model-info", summary="Get Categorizer Model Telemetry")
def get_model_info():
    """Returns metadata regarding active Scikit-learn & Ensemble ML pipelines."""
    return {
        "model_name": "FinWise Expense Categorizer",
        "algorithm": "Active-Learning Memory + TF-IDF Vectorizer + Multinomial Logistic Regression",
        "anomaly_engine": "Ensemble Isolation Forest (150 trees) + Robust MAD Z-Score + Tukey IQR",
        "forecaster_engine": "EWMA + Linear Trend Regression + Dampened Burn-Rate Velocity",
        "version": categorizer.version,
        "categories_supported": categorizer.classes,
        "status": "active",
    }


@router.get("/anomalies", response_model=List[AnomalyItem], summary="Get Flagged Transaction Anomalies")
def get_anomalies(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Returns unusual transactions flagged by the Ensemble Isolation Forest + MAD engine."""
    return MLService(db).get_flagged_anomalies(current_user.id)


@router.post("/anomalies/detect", summary="Run Ensemble Isolation Forest Anomaly Scan")
def trigger_anomaly_detection(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Runs Ensemble Isolation Forest + MAD Z-score anomaly detector across user expenses."""
    flagged_list = MLService(db).scan_and_update_anomalies(current_user.id)
    return {
        "message": f"Anomaly detection completed. Flagged {len(flagged_list)} unusual transactions for review.",
        "anomalies_detected": len(flagged_list),
        "anomalies": flagged_list,
    }


@router.post("/anomalies/{transaction_id}/review", summary="Review Flagged Anomaly")
def review_anomaly(
    transaction_id: int,
    status_choice: str = "confirmed_ok",
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Marks a flagged transaction as reviewed (e.g. 'confirmed_ok' or 'reviewed')."""
    return MLService(db).review_anomaly(current_user.id, transaction_id, status_choice)


@router.get("/forecast", response_model=ForecastResponse, summary="Predict Monthly Expenses with ML")
def get_expense_forecast(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Calculates adaptive EWMA + linear trend regression spending forecasts per category."""
    forecast_data = MLService(db).get_forecast(current_user.id)
    return ForecastResponse(**forecast_data)
