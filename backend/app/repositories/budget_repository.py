from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.budget import Budget
from app.repositories.base import BaseRepository


class BudgetRepository(BaseRepository[Budget]):
    """Data-access repository for user-isolated monthly category budgets."""

    def __init__(self, db: Session):
        super().__init__(Budget, db)

    def list_for_period(
        self,
        user_id: int,
        month: Optional[int] = None,
        year: Optional[int] = None,
    ) -> List[Budget]:
        query = self.db.query(Budget).filter(Budget.user_id == user_id)
        if month is not None:
            query = query.filter(Budget.month == month)
        if year is not None:
            query = query.filter(Budget.year == year)
        return query.all()

    def get_by_category_period(
        self,
        user_id: int,
        category: str,
        month: int,
        year: int,
    ) -> Optional[Budget]:
        return (
            self.db.query(Budget)
            .filter(
                Budget.user_id == user_id,
                Budget.category == category,
                Budget.month == month,
                Budget.year == year,
            )
            .first()
        )
