from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Date, DateTime, ForeignKey, CheckConstraint, Index
from sqlalchemy.orm import relationship
from app.core.database import Base


class SavingsGoal(Base):
    """Long-term savings target or sinking fund tracked per user."""

    __tablename__ = "savings_goals"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    category = Column(String(50), default="General", nullable=False)
    target_amount = Column(Float, nullable=False)
    current_amount = Column(Float, default=0.0, nullable=False)
    target_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        CheckConstraint("target_amount > 0", name="ck_goal_positive_target"),
        CheckConstraint("current_amount >= 0", name="ck_goal_non_negative_current"),
        Index("ix_goal_user", "user_id"),
    )

    user = relationship("User", back_populates="goals")
