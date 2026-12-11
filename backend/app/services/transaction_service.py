from datetime import date
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from app.core.exceptions import ResourceNotFoundError
from app.models.transaction import Transaction
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.transaction import TransactionCreate, TransactionUpdate, TransactionSummary


class TransactionService:
    """Business logic service for user transactions, anomaly guardrails, and ledger KPIs."""

    def __init__(self, db: Session):
        self.repo = TransactionRepository(db)

    def list_transactions(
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
        return self.repo.list_filtered(
            user_id=user_id,
            search=search,
            category=category,
            transaction_type=transaction_type,
            start_date=start_date,
            end_date=end_date,
            skip=skip,
            limit=limit,
        )

    def create_transaction(self, user_id: int, tx_in: TransactionCreate) -> Transaction:
        is_anomaly = False
        anomaly_reason = None
        anomaly_score = None

        if tx_in.transaction_type == "expense":
            if tx_in.category.lower() == "food" and tx_in.amount > 6000:
                is_anomaly = True
                anomaly_reason = (
                    f"High food expenditure (₹{tx_in.amount:,.2f}) significantly exceeds typical dining threshold."
                )
                anomaly_score = round(min(0.95, tx_in.amount / 10000), 2)
            elif tx_in.amount > 40000 and tx_in.category.lower() not in ["rent", "investments", "education"]:
                is_anomaly = True
                anomaly_reason = f"Unusually large discretionary expenditure of ₹{tx_in.amount:,.2f} recorded."
                anomaly_score = 0.85

        db_tx = Transaction(
            user_id=user_id,
            description=tx_in.description.strip(),
            amount=round(float(tx_in.amount), 2),
            transaction_type=tx_in.transaction_type.lower(),
            category=tx_in.category.strip(),
            transaction_date=tx_in.transaction_date,
            is_flagged_anomaly=is_anomaly,
            anomaly_reason=anomaly_reason,
            anomaly_score=anomaly_score,
            review_status="unreviewed" if is_anomaly else "confirmed_ok",
        )
        return self.repo.create(db_tx)

    def get_summary(self, user_id: int) -> TransactionSummary:
        today = date.today()
        start_of_month = date(today.year, today.month, 1)
        agg = self.repo.get_summary_aggregates(user_id=user_id, month_start=start_of_month)

        income_sum = float(agg["income_sum"])
        expense_sum = float(agg["expense_sum"])
        monthly_expense = float(agg["monthly_expense"])
        count = int(agg["total_count"])

        balance = round(income_sum - expense_sum, 2)
        savings = round(balance if balance > 0 else 0.0, 2)
        savings_rate = round((savings / income_sum * 100), 1) if income_sum > 0 else 0.0

        return TransactionSummary(
            total_income=round(income_sum, 2),
            total_expenses=round(expense_sum, 2),
            current_balance=balance,
            total_savings=savings,
            savings_rate_percentage=savings_rate,
            monthly_spending=round(monthly_expense, 2),
            transactions_count=count,
        )

    def get_by_id(self, user_id: int, tx_id: int) -> Transaction:
        tx = self.repo.get_by_id_for_user(tx_id, user_id)
        if not tx:
            raise ResourceNotFoundError("Transaction", tx_id)
        return tx

    def update_transaction(self, user_id: int, tx_id: int, tx_update: TransactionUpdate) -> Transaction:
        tx = self.get_by_id(user_id, tx_id)
        if tx_update.description is not None:
            tx.description = tx_update.description.strip()
        if tx_update.amount is not None:
            tx.amount = round(float(tx_update.amount), 2)
        if tx_update.transaction_type is not None:
            tx.transaction_type = tx_update.transaction_type.lower()
        if tx_update.category is not None:
            tx.category = tx_update.category.strip()
        if tx_update.transaction_date is not None:
            tx.transaction_date = tx_update.transaction_date
        if tx_update.review_status is not None:
            tx.review_status = tx_update.review_status

        return self.repo.save(tx)

    def delete_transaction(self, user_id: int, tx_id: int) -> Dict[str, object]:
        tx = self.get_by_id(user_id, tx_id)
        self.repo.delete(tx)
        return {"message": "Transaction deleted successfully", "id": tx_id}

    def seed_sample_transactions(self, user_id: int) -> List[Transaction]:
        if self.repo.count_for_user(user_id) > 0:
            return self.repo.list_all_for_user(user_id)

        today = date.today()

        def d_curr(day_num: int) -> date:
            return today.replace(day=max(1, min(day_num, today.day)))

        sample_data = [
            ("Monthly Tech Company Salary", 125000.0, "income", "Salary", d_curr(1), False, None),
            ("BHK Apartment Rent Transfer", 18000.0, "expense", "Rent", d_curr(2), False, None),
            ("Swiggy Gourmet Biryani Feast", 850.0, "expense", "Food", d_curr(3), False, None),
            ("Uber City Office Commute", 320.0, "expense", "Transportation", d_curr(4), False, None),
            ("Amazon Electronics Keyboard Upgrade", 4200.0, "expense", "Shopping", d_curr(5), False, None),
            ("Reliance Jio Fiber Broadband", 999.0, "expense", "Bills", d_curr(5), False, None),
            ("Zomato Dinner with Friends", 1450.0, "expense", "Food", d_curr(6), False, None),
            ("Metro Smart Card Recharge", 500.0, "expense", "Transportation", d_curr(6), False, None),
            ("Apollo Pharmacy Medicines", 620.0, "expense", "Healthcare", d_curr(7), False, None),
            ("Blinkit Quick Grocery Order", 1120.0, "expense", "Food", d_curr(7), False, None),
            (
                "Annual Tech Conference Registration",
                14500.0,
                "expense",
                "Education",
                d_curr(7),
                True,
                "Expense is 4.5x above standard education threshold.",
            ),
        ]

        instances = [
            Transaction(
                user_id=user_id,
                description=desc,
                amount=amt,
                transaction_type=t_type,
                category=cat,
                transaction_date=d,
                is_flagged_anomaly=anom,
                anomaly_reason=anom_reason,
                anomaly_score=0.82 if anom else None,
                review_status="unreviewed" if anom else "confirmed_ok",
            )
            for desc, amt, t_type, cat, d, anom, anom_reason in sample_data
        ]
        return self.repo.create_many(instances)
