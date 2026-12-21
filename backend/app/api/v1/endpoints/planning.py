from typing import List
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.planning import (
    GoalCreate,
    GoalContribute,
    GoalResponse,
    RecurringCreate,
    RecurringResponse,
    PlanningOverviewResponse,
)
from app.services.planning_service import PlanningService

router = APIRouter()


@router.get("/overview", response_model=PlanningOverviewResponse, summary="Get Savings Goals & Recurring Bills Overview")
def get_planning_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).get_overview(current_user.id)


@router.post("/goals", response_model=GoalResponse, status_code=status.HTTP_201_CREATED, summary="Create Savings Goal")
def create_goal(
    payload: GoalCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).create_goal(current_user.id, payload)


@router.post("/goals/{goal_id}/contribute", response_model=GoalResponse, summary="Add Contribution to Savings Goal")
def contribute_to_goal(
    goal_id: int,
    payload: GoalContribute,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).contribute_goal(current_user.id, goal_id, payload.amount)


@router.delete("/goals/{goal_id}", summary="Delete Savings Goal")
def delete_goal(
    goal_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).delete_goal(current_user.id, goal_id)


@router.post("/goals/seed-defaults", response_model=List[GoalResponse], summary="Seed Starter Savings Goals")
def seed_default_goals(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).seed_default_goals(current_user.id)


@router.post("/recurring", response_model=RecurringResponse, status_code=status.HTTP_201_CREATED, summary="Create Recurring Bill or SIP")
def create_recurring_rule(
    payload: RecurringCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).create_recurring(current_user.id, payload)


@router.patch("/recurring/{rule_id}/toggle", response_model=RecurringResponse, summary="Pause or Resume Recurring Schedule")
def toggle_recurring_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).toggle_recurring(current_user.id, rule_id)


@router.post("/recurring/{rule_id}/post-now", summary="Log Recurring Bill as Transaction Today")
def post_recurring_now(
    rule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).post_recurring_now(current_user.id, rule_id)


@router.delete("/recurring/{rule_id}", summary="Delete Recurring Schedule")
def delete_recurring_rule(
    rule_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).delete_recurring(current_user.id, rule_id)


@router.post("/recurring/seed-defaults", response_model=List[RecurringResponse], summary="Seed Starter Recurring Bills & SIPs")
def seed_default_recurring(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return PlanningService(db).seed_default_recurring(current_user.id)
