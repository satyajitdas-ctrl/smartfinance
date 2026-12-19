from datetime import date
import pytest
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.core.exceptions import ResourceNotFoundError
from app.core.init_db import seed_initial_data
from app.core.security import get_password_hash
from app.models.user import User
from app.models.transaction import Transaction
from app.models.budget import Budget
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.budget_repository import BudgetRepository
from app.services.transaction_service import TransactionService
from app.services.ml_service import MLService
from app.schemas.transaction import TransactionCreate
from app.schemas.ml import CorrectionCreate
from app.ml.categorizer import ExpenseCategorizer
from app.ml.anomaly_detector import AnomalyDetector
from app.ml.forecaster import ExpenseForecaster


# ==============================================================================
# 1. UNIT TESTS — DBMS CONSTRAINTS & REPOSITORY ISOLATION
# ==============================================================================

def _create_user(db_session, email: str = "unit@finwise.ai") -> User:
    user = User(
        name="Unit User",
        email=email,
        hashed_password=get_password_hash("UnitPass123!"),
        currency="INR",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_dbms_check_constraints_reject_invalid_rows(db_session):
    user = _create_user(db_session, "constraints@finwise.ai")

    # Negative transaction amount must violate CheckConstraint ck_tx_positive_amount
    bad_tx = Transaction(
        user_id=user.id,
        description="Invalid Negative",
        amount=-50.0,
        transaction_type="expense",
        category="Food",
        transaction_date=date.today(),
    )
    db_session.add(bad_tx)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Invalid month (13) must violate CheckConstraint ck_budget_valid_month
    bad_budget = Budget(
        user_id=user.id,
        category="Food",
        monthly_limit=5000.0,
        month=13,
        year=2026,
    )
    db_session.add(bad_budget)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_repository_tenant_isolation(db_session):
    user_a = _create_user(db_session, "repo_a@finwise.ai")
    user_b = _create_user(db_session, "repo_b@finwise.ai")
    tx_repo = TransactionRepository(db_session)

    tx_a = tx_repo.create(
        Transaction(
            user_id=user_a.id,
            description="User A Coffee",
            amount=250.0,
            transaction_type="expense",
            category="Food",
            transaction_date=date.today(),
        )
    )

    assert tx_repo.get_by_id_for_user(tx_a.id, user_a.id) is not None
    assert tx_repo.get_by_id_for_user(tx_a.id, user_b.id) is None
    assert tx_repo.count_for_user(user_b.id) == 0


# ==============================================================================
# 2. UNIT TESTS — SERVICE LAYER & EXCEPTION HANDLING
# ==============================================================================

def test_transaction_service_guardrails_and_not_found(db_session):
    user = _create_user(db_session, "service@finwise.ai")
    svc = TransactionService(db_session)

    # High food expense (> ₹6,000) should automatically be flagged as anomaly
    created = svc.create_transaction(
        user.id,
        TransactionCreate(
            description="Luxury Banquet Dinner",
            amount=8500.0,
            transaction_type="expense",
            category="Food",
            transaction_date=date.today(),
        ),
    )
    assert created.is_flagged_anomaly is True
    assert created.review_status == "unreviewed"
    assert created.anomaly_score is not None

    # Fetching missing ID must raise typed ResourceNotFoundError
    with pytest.raises(ResourceNotFoundError):
        svc.get_by_id(user.id, 999999)


def test_ml_service_active_learning_memory_override(db_session):
    user = _create_user(db_session, "activelearn@finwise.ai")
    ml_svc = MLService(db_session)

    ml_svc.record_correction(
        user.id,
        CorrectionCreate(
            description="Blue Tokai Specialty Brew",
            original_category="Shopping",
            corrected_category="Food",
        ),
    )

    pred = ml_svc.predict_category("Blue Tokai Specialty Brew", user_id=user.id)
    assert pred["predicted_category"] == "Food"
    assert pred["confidence"] == 0.97
    assert pred["prediction_source"] == "active_learning_memory"


# ==============================================================================
# 3. UNIT TESTS — AI/ML ALGORITHMS (CATEGORIZER, ANOMALY, FORECASTER)
# ==============================================================================

def test_categorizer_top_k_and_empty_fallback():
    cat = ExpenseCategorizer.get_instance()

    empty_pred = cat.predict("   ")
    assert empty_pred["predicted_category"] == "Other"
    assert empty_pred["prediction_source"] == "fallback_default"

    swiggy_pred = cat.predict("Swiggy biryani dinner")
    assert swiggy_pred["predicted_category"] == "Food"
    assert swiggy_pred["prediction_source"] == "tfidf_logreg"
    assert len(swiggy_pred["top_candidates"]) == 3


def test_anomaly_detector_ensemble_and_small_sample():
    detector = AnomalyDetector()

    # Small sample (< 5 transactions) fallback
    small_sample = [
        {"id": 1, "description": "Lunch", "amount": 200, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-12-01"},
        {"id": 2, "description": "Dinner", "amount": 250, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-12-02"},
        {"id": 3, "description": "Catering Party", "amount": 12000, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-12-03"},
    ]
    small_flags = detector.detect_anomalies(small_sample)
    assert any(a["transaction_id"] == 3 for a in small_flags)

    # Full ensemble sample (>= 5 transactions)
    ensemble_sample = [
        {"id": i, "description": f"Meal {i}", "amount": 300 + i * 20, "category": "Food", "transaction_type": "expense", "transaction_date": f"2026-12-0{i}"}
        for i in range(1, 8)
    ] + [
        {"id": 99, "description": "VIP Fine Dining", "amount": 18000, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-12-09"},
    ]
    ensemble_flags = detector.detect_anomalies(ensemble_sample)
    assert any(a["transaction_id"] == 99 for a in ensemble_flags)
    flagged_99 = next(a for a in ensemble_flags if a["transaction_id"] == 99)
    assert 0.65 <= flagged_99["anomaly_score"] <= 0.98
    assert "Modified Z-score" in flagged_99["anomaly_reason"]


def test_forecaster_ewma_and_december_rollover():
    forecaster = ExpenseForecaster()
    txs = [
        {"amount": 4000, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-09-10"},
        {"amount": 4500, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-10-10"},
        {"amount": 5200, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-11-10"},
        {"amount": 6000, "category": "Food", "transaction_type": "expense", "transaction_date": "2026-12-10"},
    ]
    budgets = [{"category": "Food", "monthly_limit": 5000}]

    res = forecaster.forecast(txs, budgets, reference_date=date(2026, 12, 11))
    assert res["forecast_month"] == "January 2027"
    assert res["total_predicted_expense"] > 0
    food_fc = next(c for c in res["categories"] if c["category"] == "Food")
    assert food_fc["trend"] == "increasing"


# ==============================================================================
# 4. FUNCTIONAL TESTS — MIDDLEWARE HEADERS & STRUCTURED DOMAIN ERRORS
# ==============================================================================

def test_middleware_headers_and_structured_not_found(client, auth_headers):
    health_res = client.get("/health")
    assert health_res.status_code == 200
    assert "x-request-id" in health_res.headers
    assert "x-process-time-ms" in health_res.headers
    assert float(health_res.headers["x-process-time-ms"]) >= 0.0

    # Non-existent transaction returns unified AppException JSON payload
    not_found_res = client.get("/api/v1/transactions/999999", headers=auth_headers)
    assert not_found_res.status_code == 404
    err_data = not_found_res.json()
    assert err_data["error_code"] == "RESOURCE_NOT_FOUND"
    assert "request_id" in err_data


def test_render_first_boot_seed_and_config_normalizers(db_session):
    # First-boot seed must succeed cleanly on a brand-new empty DB (e.g., fresh Render Postgres)
    seed_initial_data(db_session)
    demo_user = db_session.query(User).filter(User.email == "satyajit@example.com").first()
    assert demo_user is not None
    assert demo_user.name == "Satyajit Das"

    # Settings must normalize Render's postgres:// URL and bare CORS hostnames
    s = Settings(
        DATABASE_URL="postgres://user:pass@dpg-host:5432/finwise",
        CORS_ORIGINS="finwise-frontend.onrender.com,http://localhost:5173",
    )
    assert s.DATABASE_URL.startswith("postgresql+psycopg://")
    assert "https://finwise-frontend.onrender.com" in s.CORS_ORIGINS
    assert "http://localhost:5173" in s.CORS_ORIGINS

