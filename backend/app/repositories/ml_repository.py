from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.category_correction import CategoryCorrection
from app.repositories.base import BaseRepository


class MLRepository(BaseRepository[CategoryCorrection]):
    """Data-access repository for ML active-learning feedback & user corrections."""

    def __init__(self, db: Session):
        super().__init__(CategoryCorrection, db)

    def list_user_corrections(self, user_id: int, limit: int = 200) -> List[CategoryCorrection]:
        return (
            self.db.query(CategoryCorrection)
            .filter(CategoryCorrection.user_id == user_id)
            .order_by(CategoryCorrection.created_at.desc())
            .limit(limit)
            .all()
        )

    def find_exact_correction(self, user_id: int, description: str) -> Optional[CategoryCorrection]:
        normalized = description.strip().lower()
        recent = self.list_user_corrections(user_id=user_id, limit=200)
        for corr in recent:
            if corr.description.strip().lower() == normalized:
                return corr
        return None
