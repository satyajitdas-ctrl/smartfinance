from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from app.core.exceptions import ResourceNotFoundError
from app.ml.categorizer import categorizer
from app.ml.anomaly_detector import anomaly_detector
from app.ml.forecaster import expense_forecaster
from app.models.category_correction import CategoryCorrection
from app.repositories.ml_repository import MLRepository
from app.repositories.transaction_repository import TransactionRepository
from app.repositories.budget_repository import BudgetRepository
from app.schemas.ml import AnomalyItem, CorrectionCreate


class MLService:
    """Service layer coordinating ML categorization, active learning, anomaly scanning, and forecasting."""

    def __init__(self, db: Session):
        self.db = db
        self.ml_repo = MLRepository(db)
        self.tx_repo = TransactionRepository(db)
        self.budget_repo = BudgetRepository(db)

    def predict_category(self, description: str, user_id: Optional[int] = None) -> Dict[str, Any]:
        corrections = None
        if user_id is not None:
            rows = self.ml_repo.list_user_corrections(user_id=user_id, limit=200)
            corrections = [(c.description, c.corrected_category) for c in rows]
        return categorizer.predict(description, user_corrections=corrections)

    def record_correction(self, user_id: int, correction: CorrectionCreate) -> Dict[str, Any]:
        db_correction = CategoryCorrection(
            user_id=user_id,
            description=correction.description.strip(),
            original_category=correction.original_category.strip(),
            corrected_category=correction.corrected_category.strip(),
        )
        saved = self.ml_repo.create(db_correction)
        return {
            "message": "Category correction logged successfully for future model retraining.",
            "correction_id": saved.id,
            "description": saved.description,
            "corrected_category": saved.corrected_category,
        }

    def get_flagged_anomalies(self, user_id: int) -> List[AnomalyItem]:
        flagged = self.tx_repo.list_flagged_anomalies(user_id)
        if not flagged:
            self.scan_and_update_anomalies(user_id)
            flagged = self.tx_repo.list_flagged_anomalies(user_id)

        return [
            AnomalyItem(
                transaction_id=t.id,
                description=t.description,
                amount=t.amount,
                category=t.category,
                transaction_date=t.transaction_date.isoformat(),
                anomaly_reason=t.anomaly_reason or "Statistically unusual expenditure detected",
                anomaly_score=t.anomaly_score or 0.85,
                review_status=t.review_status or "unreviewed",
            )
            for t in flagged
        ]

    def scan_and_update_anomalies(self, user_id: int) -> List[dict]:
        transactions = self.tx_repo.list_all_for_user(user_id=user_id, transaction_type="expense")
        if not transactions:
            return []

        tx_dicts = [
            {
                "id": t.id,
                "description": t.description,
                "amount": t.amount,
                "category": t.category,
                "transaction_date": t.transaction_date.isoformat(),
                "transaction_type": t.transaction_type,
                "review_status": t.review_status,
            }
            for t in transactions
        ]

        detected = anomaly_detector.detect_anomalies(tx_dicts)
        detected_ids = {d["transaction_id"]: d for d in detected}

        for t in transactions:
            if t.id in detected_ids:
                anom_info = detected_ids[t.id]
                t.is_flagged_anomaly = True
                t.anomaly_reason = anom_info["anomaly_reason"]
                t.anomaly_score = anom_info["anomaly_score"]
                if not t.review_status:
                    t.review_status = "unreviewed"
            else:
                if t.review_status != "confirmed_ok":
                    t.is_flagged_anomaly = False
                    t.anomaly_reason = None
                    t.anomaly_score = None

        self.db.commit()
        return detected

    def review_anomaly(self, user_id: int, transaction_id: int, status_choice: str = "confirmed_ok") -> Dict[str, Any]:
        tx = self.tx_repo.get_by_id_for_user(transaction_id, user_id)
        if not tx:
            raise ResourceNotFoundError("Transaction", transaction_id)
        tx.review_status = status_choice
        saved = self.tx_repo.save(tx)
        return {
            "message": f"Transaction {transaction_id} marked as {status_choice}.",
            "transaction_id": saved.id,
            "review_status": saved.review_status,
        }

    def get_forecast(self, user_id: int) -> Dict[str, Any]:
        transactions = self.tx_repo.list_all_for_user(user_id=user_id)
        tx_dicts = [
            {
                "amount": t.amount,
                "category": t.category,
                "transaction_type": t.transaction_type,
                "transaction_date": t.transaction_date.isoformat(),
            }
            for t in transactions
        ]

        budgets = self.budget_repo.list_for_period(user_id=user_id)
        b_dicts = [
            {
                "category": b.category,
                "monthly_limit": b.monthly_limit,
            }
            for b in budgets
        ]
        return expense_forecaster.forecast(tx_dicts, b_dicts)
