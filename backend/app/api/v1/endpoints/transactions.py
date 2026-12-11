from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.schemas.transaction import (
    TransactionCreate,
    TransactionUpdate,
    TransactionResponse,
    TransactionSummary,
)
from app.services.transaction_service import TransactionService
from app.api.deps import get_current_user

router = APIRouter()


@router.get("", response_model=List[TransactionResponse], summary="List User Transactions with Filters")
def get_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    search: Optional[str] = Query(None, description="Search description"),
    category: Optional[str] = Query(None, description="Filter by category"),
    transaction_type: Optional[str] = Query(None, pattern="^(income|expense)$", description="Filter by income/expense"),
    start_date: Optional[date] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="End date (YYYY-MM-DD)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
):
    """Retrieves all transactions strictly isolated to the authenticated user."""
    service = TransactionService(db)
    return service.list_transactions(
        user_id=current_user.id,
        search=search,
        category=category,
        transaction_type=transaction_type,
        start_date=start_date,
        end_date=end_date,
        skip=skip,
        limit=limit,
    )


@router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED, summary="Create Transaction")
def create_transaction(
    tx_in: TransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Creates a new transaction for the current user and checks for initial anomalies."""
    return TransactionService(db).create_transaction(current_user.id, tx_in)


@router.get("/summary", response_model=TransactionSummary, summary="Get Financial Summary Telemetry")
def get_transaction_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Calculates live totals, net balance, savings rate, and monthly velocity directly from database records."""
    return TransactionService(db).get_summary(current_user.id)


@router.get("/{tx_id}", response_model=TransactionResponse, summary="Get Single Transaction")
def get_transaction_by_id(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Fetches single transaction ensuring strict user ownership."""
    return TransactionService(db).get_by_id(current_user.id, tx_id)


@router.put("/{tx_id}", response_model=TransactionResponse, summary="Update Transaction")
def update_transaction(
    tx_id: int,
    tx_update: TransactionUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Updates an existing transaction owned by the user."""
    return TransactionService(db).update_transaction(current_user.id, tx_id, tx_update)


@router.delete("/{tx_id}", summary="Delete Transaction")
def delete_transaction(
    tx_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Deletes a transaction owned by the user."""
    return TransactionService(db).delete_transaction(current_user.id, tx_id)


@router.post("/seed", response_model=List[TransactionResponse], summary="Seed Realistic User Transactions")
def seed_transactions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Populates user account with realistic baseline transactions if none exist."""
    return TransactionService(db).seed_sample_transactions(current_user.id)
