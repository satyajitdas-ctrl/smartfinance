from datetime import date
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from app.models.transaction import Transaction
from app.repositories.base import BaseRepository


class TransactionRepository(BaseRepository[Transaction]):
    """Data-access repository for user-isolated financial ledger transactions."""

    def __init__(self, db: Session):
        super().__init__(Transaction, db)

    def list_filtered(
        self,
        user_id: int,
        search: Optional[str] = None,
        category: Optional[str] = None,
        transaction_type: Optional[str] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Transaction]:
        query = self.db.query(Transaction).filter(Transaction.user_id == user_id)

        if search:
            query = query.filter(Transaction.description.ilike(f"%{search.strip()}%"))
        if category and category.lower() != "all":
            query = query.filter(Transaction.category.ilike(category.strip()))
        if transaction_type and transaction_type.lower() != "all":
            query = query.filter(Transaction.transaction_type == transaction_type.lower())
        if start_date:
            query = query.filter(Transaction.transaction_date >= start_date)
        if end_date:
            query = query.filter(Transaction.transaction_date <= end_date)

        return (
            query.order_by(Transaction.transaction_date.desc(), Transaction.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )

    def list_all_for_user(
        self,
        user_id: int,
        transaction_type: Optional[str] = None,
    ) -> List[Transaction]:
        query = self.db.query(Transaction).filter(Transaction.user_id == user_id)
        if transaction_type:
            query = query.filter(Transaction.transaction_type == transaction_type)
        return query.order_by(Transaction.transaction_date.desc()).all()

    def get_summary_aggregates(self, user_id: int, month_start: date) -> Dict[str, float | int]:
        income_sum = (
            self.db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(Transaction.user_id == user_id, Transaction.transaction_type == "income")
            .scalar()
        )
        expense_sum = (
            self.db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(Transaction.user_id == user_id, Transaction.transaction_type == "expense")
            .scalar()
        )
        monthly_expense = (
            self.db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(
                Transaction.user_id == user_id,
                Transaction.transaction_type == "expense",
                Transaction.transaction_date >= month_start,
            )
            .scalar()
        )
        total_count = self.count_for_user(user_id)
        return {
            "income_sum": float(income_sum),
            "expense_sum": float(expense_sum),
            "monthly_expense": float(monthly_expense),
            "total_count": int(total_count),
        }

    def get_monthly_expense_by_category(self, user_id: int, month: int, year: int) -> Dict[str, float]:
        rows = (
            self.db.query(
                Transaction.category,
                func.coalesce(func.sum(Transaction.amount), 0.0).label("total_spent"),
            )
            .filter(
                Transaction.user_id == user_id,
                Transaction.transaction_type == "expense",
                extract("month", Transaction.transaction_date) == month,
                extract("year", Transaction.transaction_date) == year,
            )
            .group_by(Transaction.category)
            .all()
        )
        return {row.category: float(row.total_spent) for row in rows}

    def list_flagged_anomalies(self, user_id: int) -> List[Transaction]:
        return (
            self.db.query(Transaction)
            .filter(
                Transaction.user_id == user_id,
                Transaction.is_flagged_anomaly == True,
            )
            .order_by(Transaction.transaction_date.desc())
            .all()
        )
