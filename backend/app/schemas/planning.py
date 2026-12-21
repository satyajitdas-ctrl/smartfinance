from datetime import date, datetime
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


class GoalCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    category: str = Field(default="General", min_length=1, max_length=50)
    target_amount: float = Field(..., gt=0)
    current_amount: float = Field(default=0.0, ge=0)
    target_date: Optional[date] = None


class GoalContribute(BaseModel):
    amount: float = Field(..., gt=0)


class GoalResponse(BaseModel):
    id: int
    user_id: int
    name: str
    category: str
    target_amount: float
    current_amount: float
    remaining_amount: float
    progress_percentage: float
    is_completed: bool
    target_date: Optional[date] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RecurringCreate(BaseModel):
    description: str = Field(..., min_length=1, max_length=200)
    amount: float = Field(..., gt=0)
    transaction_type: str = Field(default="expense", pattern="^(income|expense)$")
    category: str = Field(..., min_length=1, max_length=50)
    cadence: str = Field(default="monthly", pattern="^(monthly|weekly)$")
    next_due_date: date


class RecurringResponse(BaseModel):
    id: int
    user_id: int
    description: str
    amount: float
    transaction_type: str
    category: str
    cadence: str
    next_due_date: date
    is_active: bool
    last_posted_date: Optional[date] = None
    days_until_due: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PlanningOverviewResponse(BaseModel):
    total_goals_target: float
    total_goals_saved: float
    monthly_recurring_commitments: float
    due_soon_count: int
    goals: List[GoalResponse]
    recurring_rules: List[RecurringResponse]
