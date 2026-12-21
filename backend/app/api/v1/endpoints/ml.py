import re
from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.user import User
from app.schemas.ml import (
    CategoryPredictRequest,
    CategoryPredictResponse,
    SmsParseRequest,
    SmsParseResponse,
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


@router.post("/parse-sms", response_model=SmsParseResponse, summary="Parse UPI / Bank SMS Alert")
def parse_upi_sms(
    payload: SmsParseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Extracts amount, type, date, merchant, and ML-predicted category from bank/UPI SMS text."""
    text = payload.raw_text.strip()
    lower = text.lower()

    # 1. Extract INR/Rs/₹ amount
    amt_match = re.search(
        r"(?:rs\.?|inr|₹)\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)",
        text,
        re.IGNORECASE,
    ) or re.search(r"\b([0-9]{1,3}(?:,[0-9]{2,3})+(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)\b", text)
    amount = float(amt_match.group(1).replace(",", "")) if amt_match else 0.0

    # 2. Infer income vs expense
    is_income = any(kw in lower for kw in ["credited", "received", "salary", "refund", "cashback", "deposited"]) and not any(
        kw in lower for kw in ["debited", "spent", "paid", "withdrawn", "sent to"]
    )
    tx_type = "income" if is_income else "expense"

    # 3. Extract date if present (DD-MM-YYYY, DD/MM/YYYY, YYYY-MM-DD)
    parsed_date = date.today()
    iso_m = re.search(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", text)
    dmy_m = re.search(r"\b(\d{1,2})[-/](\d{1,2})[-/](20\d{2}|\d{2})\b", text)
    if iso_m:
        try:
            parsed_date = date(int(iso_m.group(1)), int(iso_m.group(2)), int(iso_m.group(3)))
        except ValueError:
            pass
    elif dmy_m:
        try:
            yr = int(dmy_m.group(3))
            if yr < 100:
                yr += 2000
            parsed_date = date(yr, int(dmy_m.group(2)), int(dmy_m.group(1)))
        except ValueError:
            pass

    # 4. Extract merchant / payee after at/to/from/info
    merch_m = re.search(
        r"(?:\bat\b|\bto\b|\bfrom\b|\bmerchant\b|\binfo[:\-]?\s*)\s*([A-Za-z0-9 &.'_-]{2,45}?)(?:\s+(?:via|on|ref|upi|avl|bal|$)|[.,;]|$)",
        text,
        re.IGNORECASE,
    )
    if merch_m:
        merchant = re.sub(r"\s+", " ", merch_m.group(1)).strip(" .-_")
    else:
        cleaned = re.sub(r"(?:rs\.?|inr|₹)\s*[0-9,.]+", "", text, flags=re.IGNORECASE)
        merchant = re.sub(r"\s+", " ", cleaned).strip()[:60] or "UPI Transaction"

    if tx_type == "income":
        cat_pred = {"predicted_category": "Salary", "confidence": 0.9}
    else:
        cat_pred = MLService(db).predict_category(merchant, user_id=current_user.id)

    return SmsParseResponse(
        description=merchant,
        amount=round(max(0.0, amount), 2),
        transaction_type=tx_type,
        category=str(cat_pred["predicted_category"]),
        confidence=float(cat_pred.get("confidence", 0.85)),
        transaction_date=parsed_date.isoformat(),
    )
