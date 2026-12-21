from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Date, Boolean, DateTime, ForeignKey, CheckConstraint, Index
from sqlalchemy.orm import relationship
from app.core.database import Base


class RecurringRule(Base):
    """Recurring bill, SIP, rent, or subscription schedule."""

    __tablename__ = "recurring_rules"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    description = Column(String(200), nullable=False)
    amount = Column(Float, nullable=False)
    transaction_type = Column(String(20), default="expense", nullable=False)
    category = Column(String(50), nullable=False)
    cadence = Column(String(20), default="monthly", nullable=False)  # monthly | weekly
    next_due_date = Column(Date, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    last_posted_date = Column(Date, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_recurring_positive_amount"),
        CheckConstraint("transaction_type IN ('income', 'expense')", name="ck_recurring_valid_type"),
        CheckConstraint("cadence IN ('monthly', 'weekly')", name="ck_recurring_valid_cadence"),
        Index("ix_recurring_user_due", "user_id", "next_due_date"),
    )

    user = relationship("User", back_populates="recurring_rules")
