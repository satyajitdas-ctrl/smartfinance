from datetime import date, timedelta
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.core.database import get_db
from app.models.transaction import Transaction
from app.models.recurring import RecurringRule
from app.models.user import User
from app.api.deps import get_current_user
from app.services.budget_service import BudgetService
from app.services.ml_service import MLService
from app.services.transaction_service import TransactionService
from app.services.planning_service import PlanningService
from app.schemas.transaction import TransactionResponse

router = APIRouter()


@router.get("/category-breakdown", summary="Get Category Expense Breakdown")
def get_category_breakdown(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    month: Optional[int] = Query(None, ge=1, le=12),
    year: Optional[int] = Query(None, ge=2020, le=2100),
):
    """Calculates category-wise expense distribution and percentage shares from the database."""
    today = date.today()
    target_year = year or today.year
    target_month = month or today.month

    # Total expenses for the selected period
    query = db.query(Transaction).filter(
        Transaction.user_id == current_user.id,
        Transaction.transaction_type == "expense",
    )

    if month and year:
        start_date = date(target_year, target_month, 1)
        next_month = target_month + 1 if target_month < 12 else 1
        next_year = target_year if target_month < 12 else target_year + 1
        end_date = date(next_year, next_month, 1) - timedelta(days=1)
        query = query.filter(Transaction.transaction_date.between(start_date, end_date))

    results = (
        db.query(
            Transaction.category,
            func.coalesce(func.sum(Transaction.amount), 0.0).label("total_amount"),
            func.count(Transaction.id).label("count"),
        )
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense",
        )
        .group_by(Transaction.category)
        .order_by(func.sum(Transaction.amount).desc())
        .all()
    )

    total_expense = sum(r.total_amount for r in results)

    breakdown = []
    palette = ["#6366f1", "#10b981", "#f59e0b", "#ec4899", "#06b6d4", "#8b5cf6", "#f43f5e", "#14b8a6", "#64748b"]

    for idx, r in enumerate(results):
        pct = round((r.total_amount / total_expense * 100), 1) if total_expense > 0 else 0.0
        breakdown.append({
            "category": r.category,
            "amount": round(r.total_amount, 2),
            "percentage": pct,
            "count": r.count,
            "color": palette[idx % len(palette)],
        })

    return {
        "total_expense": round(total_expense, 2),
        "period": f"{target_year}-{target_month:02d}",
        "categories": breakdown,
    }


@router.get("/monthly-comparison", summary="Month-over-Month Category Comparison")
def get_monthly_comparison(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Compares current month category expenditures against previous month records."""
    today = date.today()
    curr_start = date(today.year, today.month, 1)

    # Previous month boundaries
    if today.month == 1:
        prev_start = date(today.year - 1, 12, 1)
        prev_end = date(today.year, 1, 1) - timedelta(days=1)
    else:
        prev_start = date(today.year, today.month - 1, 1)
        prev_end = curr_start - timedelta(days=1)

    # Current month by category
    curr_records = (
        db.query(
            Transaction.category,
            func.coalesce(func.sum(Transaction.amount), 0.0).label("amount"),
        )
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense",
            Transaction.transaction_date >= curr_start,
        )
        .group_by(Transaction.category)
        .all()
    )
    curr_map = {r.category: round(r.amount, 2) for r in curr_records}

    # Previous month by category
    prev_records = (
        db.query(
            Transaction.category,
            func.coalesce(func.sum(Transaction.amount), 0.0).label("amount"),
        )
        .filter(
            Transaction.user_id == current_user.id,
            Transaction.transaction_type == "expense",
            Transaction.transaction_date.between(prev_start, prev_end),
        )
        .group_by(Transaction.category)
        .all()
    )
    prev_map = {r.category: round(r.amount, 2) for r in prev_records}

    all_categories = sorted(list(set(curr_map.keys()) | set(prev_map.keys())))
    comparison = []

    for cat in all_categories:
        c_amt = curr_map.get(cat, 0.0)
        p_amt = prev_map.get(cat, 0.0)
        diff = round(c_amt - p_amt, 2)
        pct_change = round(((c_amt - p_amt) / p_amt * 100), 1) if p_amt > 0 else 100.0 if c_amt > 0 else 0.0

        comparison.append({
            "category": cat,
            "current_month": c_amt,
            "previous_month": p_amt,
            "difference": diff,
            "percentage_change": pct_change,
            "trend": "increased" if diff > 0 else "decreased" if diff < 0 else "neutral",
        })

    return {
        "current_month": today.strftime("%B %Y"),
        "previous_month": prev_start.strftime("%B %Y"),
        "categories": comparison,
    }


@router.get("/cashflow-trends", summary="Historical 6-Month Cash Flow Trends")
def get_cashflow_trends(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Calculates income, expense, and savings trends over the last 6 months."""
    today = date.today()
    trends = []

    for i in range(5, -1, -1):
        # Calculate month i months ago
        year = today.year
        month = today.month - i
        while month <= 0:
            month += 12
            year -= 1

        start_d = date(year, month, 1)
        next_m = month + 1 if month < 12 else 1
        next_y = year if month < 12 else year + 1
        end_d = date(next_y, next_m, 1) - timedelta(days=1)

        inc = (
            db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(
                Transaction.user_id == current_user.id,
                Transaction.transaction_type == "income",
                Transaction.transaction_date.between(start_d, end_d),
            )
            .scalar()
        )

        exp = (
            db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(
                Transaction.user_id == current_user.id,
                Transaction.transaction_type == "expense",
                Transaction.transaction_date.between(start_d, end_d),
            )
            .scalar()
        )

        sav = round(inc - exp, 2) if inc > exp else 0.0

        trends.append({
            "month": start_d.strftime("%b"),
            "year": year,
            "income": round(inc, 2),
            "expenses": round(exp, 2),
            "savings": sav,
        })

    return trends


@router.get("/alerts", summary="Get Live Budget Threshold & ML Anomaly Alerts")
def get_live_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Aggregates 80%/100% monthly budget threshold breaches and unreviewed ML anomaly alerts."""
    today = date.today()
    budget_status = BudgetService(db).get_budget_status(current_user.id, today.month, today.year)
    anomalies = MLService(db).get_flagged_anomalies(current_user.id)

    alerts = []
    period_key = f"{today.year}-{today.month:02d}"

    for b in budget_status.get("budgets", []):
        pct = float(b["percentage_used"])
        spent = float(b["spent_amount"])
        limit = float(b["monthly_limit"])
        cat = b["category"]
        if pct > 100.0:
            alerts.append({
                "id": f"budget-100-{cat}-{period_key}",
                "type": "budget_exceeded",
                "severity": "critical",
                "category": cat,
                "title": f"{cat} Budget Exceeded ({pct:.1f}%)",
                "message": f"Spent ₹{spent:,.0f} against your ₹{limit:,.0f} limit (+₹{spent - limit:,.0f} over).",
                "amount": spent,
                "limit": limit,
                "percentage": pct,
                "route": "/budgets",
                "action_label": "Adjust Budget",
                "timestamp": period_key,
            })
        elif pct >= 80.0:
            title = (
                f"{cat} Reached Limit (100.0%)"
                if pct >= 100.0
                else f"{cat} Approaching Limit ({pct:.1f}%)"
            )
            alerts.append({
                "id": f"budget-80-{cat}-{period_key}",
                "type": "budget_warning",
                "severity": "warning",
                "category": cat,
                "title": title,
                "message": f"Spent ₹{spent:,.0f} of ₹{limit:,.0f} monthly cap (₹{max(0.0, limit - spent):,.0f} left).",
                "amount": spent,
                "limit": limit,
                "percentage": pct,
                "route": "/budgets",
                "action_label": "View Budget",
                "timestamp": period_key,
            })

    for a in anomalies:
        if a.review_status == "unreviewed":
            score = float(a.anomaly_score or 0.75)
            alerts.append({
                "id": f"anomaly-{a.transaction_id}",
                "transaction_id": a.transaction_id,
                "type": "anomaly_flag",
                "severity": "critical" if score >= 0.85 else "warning",
                "category": a.category,
                "title": f"Unusual {a.category} Expense Flagged",
                "message": f"{a.description} (₹{float(a.amount):,.0f}) — {a.anomaly_reason}",
                "amount": float(a.amount),
                "score": score,
                "route": "/insights",
                "action_label": "Inspect Outlier",
                "timestamp": str(a.transaction_date),
            })

    # Upcoming recurring bills/SIPs due within 3 days
    upcoming_rules = (
        db.query(RecurringRule)
        .filter(
            RecurringRule.user_id == current_user.id,
            RecurringRule.is_active == True,
            RecurringRule.next_due_date <= today + timedelta(days=3),
        )
        .all()
    )
    for r in upcoming_rules:
        days_left = (r.next_due_date - today).days
        when_label = "Due today" if days_left == 0 else ("Overdue" if days_left < 0 else f"Due in {days_left}d")
        alerts.append({
            "id": f"recurring-{r.id}-{r.next_due_date.isoformat()}",
            "type": "upcoming_bill",
            "severity": "critical" if days_left <= 0 else "warning",
            "category": r.category,
            "title": f"{r.description} ({when_label})",
            "message": f"Scheduled {r.cadence} {r.transaction_type} of ₹{r.amount:,.0f} on {r.next_due_date.isoformat()}.",
            "amount": float(r.amount),
            "route": "/planning",
            "action_label": "Open Bills",
            "timestamp": r.next_due_date.isoformat(),
        })

    # Critical alerts first, then warnings
    severity_rank = {"critical": 0, "warning": 1}
    alerts.sort(key=lambda item: (severity_rank.get(item["severity"], 2), -float(item.get("percentage") or item.get("amount") or 0)))

    critical_count = sum(1 for a in alerts if a["severity"] == "critical")
    warning_count = sum(1 for a in alerts if a["severity"] == "warning")

    return {
        "total_count": len(alerts),
        "critical_count": critical_count,
        "warning_count": warning_count,
        "alerts": alerts,
    }


@router.get("/bootstrap", summary="Single-Roundtrip Workspace Telemetry Bootstrap")
def get_workspace_bootstrap(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Hydrates core dashboard, ledger, budgets, planning, alerts, and ML endpoints in one HTTP call."""
    today = date.today()
    tx_service = TransactionService(db)
    tx_list = tx_service.list_transactions(user_id=current_user.id, limit=100)
    return {
        "summary": tx_service.get_summary(current_user.id),
        "transactions": [TransactionResponse.model_validate(t) for t in tx_list],
        "cashflow_trends": get_cashflow_trends(db=db, current_user=current_user),
        "category_breakdown": get_category_breakdown(db=db, current_user=current_user, month=None, year=None),
        "monthly_comparison": get_monthly_comparison(db=db, current_user=current_user),
        "budgets_status": BudgetService(db).get_budget_status(current_user.id, today.month, today.year),
        "planning_overview": PlanningService(db).get_overview(current_user.id),
        "anomalies": MLService(db).get_flagged_anomalies(current_user.id),
        "alerts": get_live_alerts(db=db, current_user=current_user),
    }
