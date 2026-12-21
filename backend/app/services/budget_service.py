from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from app.core.exceptions import ResourceNotFoundError
from app.core.seed_data import DEFAULT_BUDGETS
from app.models.budget import Budget
from app.repositories.budget_repository import BudgetRepository
from app.repositories.transaction_repository import TransactionRepository
from app.schemas.budget import BudgetCreate, BudgetUpdate


class BudgetService:
    """Business logic service for monthly budget allocation and utilization telemetry."""

    def __init__(self, db: Session):
        self.repo = BudgetRepository(db)
        self.tx_repo = TransactionRepository(db)

    def list_budgets(
        self,
        user_id: int,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> List[Budget]:
        return self.repo.list_for_period(user_id=user_id, month=month, year=year)

    def get_budget_status(
        self,
        user_id: int,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> Dict[str, Any]:
        now = datetime.now(timezone.utc)
        target_month = month if month is not None else now.month
        target_year = year if year is not None else now.year

        budgets = self.repo.list_for_period(user_id=user_id, month=target_month, year=target_year)
        spent_dict = self.tx_repo.get_monthly_expense_by_category(
            user_id=user_id,
            month=target_month,
            year=target_year,
        )

        category_statuses: List[Dict[str, Any]] = []
        total_budget = 0.0
        total_spent = 0.0

        for b in budgets:
            spent = spent_dict.get(b.category, 0.0)
            remaining = max(0.0, b.monthly_limit - spent)
            pct = round((spent / b.monthly_limit) * 100, 1) if b.monthly_limit > 0 else 0.0

            total_budget += b.monthly_limit
            total_spent += spent

            category_statuses.append({
                "id": b.id,
                "category": b.category,
                "monthly_limit": b.monthly_limit,
                "spent_amount": spent,
                "remaining_amount": remaining,
                "percentage_used": pct,
                "month": b.month,
                "year": b.year,
                "is_exceeded": spent > b.monthly_limit,
            })

        overall_pct = round((total_spent / total_budget) * 100, 1) if total_budget > 0 else 0.0

        return {
            "month": target_month,
            "year": target_year,
            "total_budget": total_budget,
            "total_spent": total_spent,
            "overall_percentage_used": overall_pct,
            "is_overall_exceeded": total_spent > total_budget,
            "budgets": category_statuses,
        }

    def upsert_budget(self, user_id: int, payload: BudgetCreate) -> Budget:
        existing = self.repo.get_by_category_period(
            user_id=user_id,
            category=payload.category,
            month=payload.month,
            year=payload.year,
        )
        if existing:
            existing.monthly_limit = payload.monthly_limit
            return self.repo.save(existing)

        new_budget = Budget(
            user_id=user_id,
            category=payload.category,
            monthly_limit=payload.monthly_limit,
            month=payload.month,
            year=payload.year,
        )
        return self.repo.create(new_budget)

    def update_budget(self, user_id: int, budget_id: int, payload: BudgetUpdate) -> Budget:
        budget = self.repo.get_by_id_for_user(budget_id, user_id)
        if not budget:
            raise ResourceNotFoundError("Budget", budget_id)
        budget.monthly_limit = payload.monthly_limit
        return self.repo.save(budget)

    def delete_budget(self, user_id: int, budget_id: int) -> Dict[str, object]:
        budget = self.repo.get_by_id_for_user(budget_id, user_id)
        if not budget:
            raise ResourceNotFoundError("Budget", budget_id)
        self.repo.delete(budget)
        return {"message": "Budget deleted successfully", "id": budget_id}

    def seed_defaults(
        self,
        user_id: int,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> List[Budget]:
        now = datetime.now(timezone.utc)
        target_month = month if month is not None else now.month
        target_year = year if year is not None else now.year

        defaults = DEFAULT_BUDGETS

        created: List[Budget] = []
        for category, limit in defaults:
            existing = self.repo.get_by_category_period(user_id, category, target_month, target_year)
            if not existing:
                b = self.repo.create(
                    Budget(
                        user_id=user_id,
                        category=category,
                        monthly_limit=limit,
                        month=target_month,
                        year=target_year,
                    )
                )
                created.append(b)
            else:
                created.append(existing)
        return created

    def copy_from_previous(
        self,
        user_id: int,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> List[Budget]:
        now = datetime.now(timezone.utc)
        target_month = month if month is not None else now.month
        target_year = year if year is not None else now.year
        prev_month = target_month - 1 if target_month > 1 else 12
        prev_year = target_year if target_month > 1 else target_year - 1

        prev_budgets = self.repo.list_for_period(user_id=user_id, month=prev_month, year=prev_year)
        result: List[Budget] = []
        for pb in prev_budgets:
            existing = self.repo.get_by_category_period(user_id, pb.category, target_month, target_year)
            if existing:
                result.append(existing)
            else:
                result.append(
                    self.repo.create(
                        Budget(
                            user_id=user_id,
                            category=pb.category,
                            monthly_limit=pb.monthly_limit,
                            month=target_month,
                            year=target_year,
                        )
                    )
                )
        return result
