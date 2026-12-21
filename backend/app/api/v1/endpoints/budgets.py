from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.api.v1.endpoints.auth import get_current_user
from app.models.user import User
from app.schemas.budget import BudgetCreate, BudgetUpdate, BudgetResponse
from app.services.budget_service import BudgetService

router = APIRouter()


@router.get("/", response_model=List[BudgetResponse])
def get_budgets(
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Retrieve all category budgets configured by the authenticated user."""
    return BudgetService(db).list_budgets(current_user.id, month=month, year=year)


@router.get("/status")
def get_budgets_status(
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Computes real-time budget utilization per category cross-referenced with actual expenses."""
    return BudgetService(db).get_budget_status(current_user.id, month=month, year=year)


@router.post("/", response_model=BudgetResponse, status_code=status.HTTP_201_CREATED)
def create_or_update_budget(
    payload: BudgetCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Creates or updates a monthly budget for a specific category."""
    return BudgetService(db).upsert_budget(current_user.id, payload)


@router.put("/{budget_id}", response_model=BudgetResponse)
def update_budget(
    budget_id: int,
    payload: BudgetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an existing budget limit by ID."""
    return BudgetService(db).update_budget(current_user.id, budget_id, payload)


@router.delete("/{budget_id}")
def delete_budget(
    budget_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a budget configuration."""
    return BudgetService(db).delete_budget(current_user.id, budget_id)


@router.post("/seed-defaults", response_model=List[BudgetResponse])
def seed_default_budgets(
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Seed standard realistic Indian monthly budget allocations for easy testing."""
    return BudgetService(db).seed_defaults(current_user.id, month=month, year=year)


@router.post("/copy-previous", response_model=List[BudgetResponse])
def copy_previous_month_budgets(
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020, le=2100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Roll over category budgets from the immediately preceding month into the target month."""
    return BudgetService(db).copy_from_previous(current_user.id, month=month, year=year)
