import calendar
from datetime import date, timedelta
from typing import List, Dict, Any
from sqlalchemy.orm import Session

from app.core.exceptions import ResourceNotFoundError
from app.models.goal import SavingsGoal
from app.models.recurring import RecurringRule
from app.schemas.planning import GoalCreate, RecurringCreate
from app.schemas.transaction import TransactionCreate
from app.services.transaction_service import TransactionService


def _advance_due_date(current_due: date, cadence: str) -> date:
    """Advance due date cleanly by 1 week or 1 calendar month."""
    if cadence == "weekly":
        return current_due + timedelta(days=7)
    next_month = current_due.month + 1
    next_year = current_due.year
    if next_month > 12:
        next_month = 1
        next_year += 1
    max_day = calendar.monthrange(next_year, next_month)[1]
    return date(next_year, next_month, min(current_due.day, max_day))


class PlanningService:
    """Service layer for Savings Goals, Sinking Funds, and Recurring Bills/SIPs."""

    def __init__(self, db: Session):
        self.db = db

    @staticmethod
    def _serialize_goal(goal: SavingsGoal) -> Dict[str, Any]:
        remaining = max(0.0, round(goal.target_amount - goal.current_amount, 2))
        pct = min(100.0, round((goal.current_amount / goal.target_amount) * 100, 1)) if goal.target_amount > 0 else 0.0
        return {
            "id": goal.id,
            "user_id": goal.user_id,
            "name": goal.name,
            "category": goal.category,
            "target_amount": round(goal.target_amount, 2),
            "current_amount": round(goal.current_amount, 2),
            "remaining_amount": remaining,
            "progress_percentage": pct,
            "is_completed": goal.current_amount >= goal.target_amount,
            "target_date": goal.target_date,
            "created_at": goal.created_at,
        }

    @staticmethod
    def _serialize_rule(rule: RecurringRule) -> Dict[str, Any]:
        days_left = (rule.next_due_date - date.today()).days
        return {
            "id": rule.id,
            "user_id": rule.user_id,
            "description": rule.description,
            "amount": round(rule.amount, 2),
            "transaction_type": rule.transaction_type,
            "category": rule.category,
            "cadence": rule.cadence,
            "next_due_date": rule.next_due_date,
            "is_active": rule.is_active,
            "last_posted_date": rule.last_posted_date,
            "days_until_due": days_left,
            "created_at": rule.created_at,
        }

    def get_overview(self, user_id: int) -> Dict[str, Any]:
        goals = (
            self.db.query(SavingsGoal)
            .filter(SavingsGoal.user_id == user_id)
            .order_by(SavingsGoal.created_at.desc())
            .all()
        )
        rules = (
            self.db.query(RecurringRule)
            .filter(RecurringRule.user_id == user_id)
            .order_by(RecurringRule.next_due_date.asc())
            .all()
        )
        serialized_goals = [self._serialize_goal(g) for g in goals]
        serialized_rules = [self._serialize_rule(r) for r in rules]

        monthly_commitments = sum(
            (r.amount * 4.33 if r.cadence == "weekly" else r.amount)
            for r in rules
            if r.is_active and r.transaction_type == "expense"
        )
        due_soon = sum(1 for r in serialized_rules if r["is_active"] and r["days_until_due"] <= 5)

        return {
            "total_goals_target": round(sum(g.target_amount for g in goals), 2),
            "total_goals_saved": round(sum(g.current_amount for g in goals), 2),
            "monthly_recurring_commitments": round(monthly_commitments, 2),
            "due_soon_count": due_soon,
            "goals": serialized_goals,
            "recurring_rules": serialized_rules,
        }

    def create_goal(self, user_id: int, payload: GoalCreate) -> Dict[str, Any]:
        goal = SavingsGoal(
            user_id=user_id,
            name=payload.name.strip(),
            category=payload.category.strip(),
            target_amount=payload.target_amount,
            current_amount=payload.current_amount,
            target_date=payload.target_date,
        )
        self.db.add(goal)
        self.db.commit()
        self.db.refresh(goal)
        return self._serialize_goal(goal)

    def contribute_goal(self, user_id: int, goal_id: int, amount: float) -> Dict[str, Any]:
        goal = (
            self.db.query(SavingsGoal)
            .filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id)
            .first()
        )
        if not goal:
            raise ResourceNotFoundError("SavingsGoal", goal_id)
        goal.current_amount = round(goal.current_amount + amount, 2)
        self.db.commit()
        self.db.refresh(goal)
        return self._serialize_goal(goal)

    def delete_goal(self, user_id: int, goal_id: int) -> Dict[str, object]:
        goal = (
            self.db.query(SavingsGoal)
            .filter(SavingsGoal.id == goal_id, SavingsGoal.user_id == user_id)
            .first()
        )
        if not goal:
            raise ResourceNotFoundError("SavingsGoal", goal_id)
        self.db.delete(goal)
        self.db.commit()
        return {"message": "Savings goal deleted", "id": goal_id}

    def seed_default_goals(self, user_id: int) -> List[Dict[str, Any]]:
        existing = self.db.query(SavingsGoal).filter(SavingsGoal.user_id == user_id).all()
        if existing:
            return [self._serialize_goal(g) for g in existing]

        today = date.today()
        defaults = [
            ("6-Month Emergency Reserve", "Emergency Fund", 300000.0, 145000.0, today + timedelta(days=240)),
            ("Goa & Coastal Holiday Fund", "Travel", 45000.0, 22500.0, today + timedelta(days=75)),
            ("MacBook Pro Upgrade Sinking Fund", "Gadget", 90000.0, 38000.0, today + timedelta(days=150)),
        ]
        created = []
        for name, cat, target, current, t_date in defaults:
            g = SavingsGoal(
                user_id=user_id,
                name=name,
                category=cat,
                target_amount=target,
                current_amount=current,
                target_date=t_date,
            )
            self.db.add(g)
            created.append(g)
        self.db.commit()
        for g in created:
            self.db.refresh(g)
        return [self._serialize_goal(g) for g in created]

    def create_recurring(self, user_id: int, payload: RecurringCreate) -> Dict[str, Any]:
        rule = RecurringRule(
            user_id=user_id,
            description=payload.description.strip(),
            amount=payload.amount,
            transaction_type=payload.transaction_type,
            category=payload.category.strip(),
            cadence=payload.cadence,
            next_due_date=payload.next_due_date,
            is_active=True,
        )
        self.db.add(rule)
        self.db.commit()
        self.db.refresh(rule)
        return self._serialize_rule(rule)

    def toggle_recurring(self, user_id: int, rule_id: int) -> Dict[str, Any]:
        rule = (
            self.db.query(RecurringRule)
            .filter(RecurringRule.id == rule_id, RecurringRule.user_id == user_id)
            .first()
        )
        if not rule:
            raise ResourceNotFoundError("RecurringRule", rule_id)
        rule.is_active = not rule.is_active
        self.db.commit()
        self.db.refresh(rule)
        return self._serialize_rule(rule)

    def post_recurring_now(self, user_id: int, rule_id: int) -> Dict[str, Any]:
        """Logs the recurring commitment as a transaction today and advances its next due date."""
        rule = (
            self.db.query(RecurringRule)
            .filter(RecurringRule.id == rule_id, RecurringRule.user_id == user_id)
            .first()
        )
        if not rule:
            raise ResourceNotFoundError("RecurringRule", rule_id)

        tx = TransactionService(self.db).create_transaction(
            user_id,
            TransactionCreate(
                description=rule.description,
                amount=rule.amount,
                transaction_type=rule.transaction_type,
                category=rule.category,
                transaction_date=date.today(),
            ),
        )
        rule.last_posted_date = date.today()
        rule.next_due_date = _advance_due_date(rule.next_due_date, rule.cadence)
        self.db.commit()
        self.db.refresh(rule)
        return {"rule": self._serialize_rule(rule), "transaction_id": tx.id}

    def delete_recurring(self, user_id: int, rule_id: int) -> Dict[str, object]:
        rule = (
            self.db.query(RecurringRule)
            .filter(RecurringRule.id == rule_id, RecurringRule.user_id == user_id)
            .first()
        )
        if not rule:
            raise ResourceNotFoundError("RecurringRule", rule_id)
        self.db.delete(rule)
        self.db.commit()
        return {"message": "Recurring schedule deleted", "id": rule_id}

    def seed_default_recurring(self, user_id: int) -> List[Dict[str, Any]]:
        existing = self.db.query(RecurringRule).filter(RecurringRule.user_id == user_id).all()
        if existing:
            return [self._serialize_rule(r) for r in existing]

        today = date.today()
        defaults = [
            ("2BHK Apartment Rent Transfer", 18000.0, "expense", "Rent", "monthly", today + timedelta(days=2)),
            ("HDFC Nifty 50 Index Mutual Fund SIP", 15000.0, "expense", "Investments", "monthly", today + timedelta(days=5)),
            ("Reliance Jio Fiber Broadband", 999.0, "expense", "Bills", "monthly", today + timedelta(days=8)),
            ("Netflix 4K Premium Subscription", 649.0, "expense", "Entertainment", "monthly", today + timedelta(days=11)),
            ("Monthly Tech Company Salary Credit", 125000.0, "income", "Salary", "monthly", today + timedelta(days=10)),
        ]
        created = []
        for desc, amt, t_type, cat, cadence, due_d in defaults:
            r = RecurringRule(
                user_id=user_id,
                description=desc,
                amount=amt,
                transaction_type=t_type,
                category=cat,
                cadence=cadence,
                next_due_date=due_d,
                is_active=True,
            )
            self.db.add(r)
            created.append(r)
        self.db.commit()
        for r in created:
            self.db.refresh(r)
        return [self._serialize_rule(r) for r in created]
