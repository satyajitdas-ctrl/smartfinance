from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.core.security import get_password_hash
from app.core.seed_data import build_realistic_transactions
from app.models.user import User
from app.models.transaction import Transaction
from app.models.budget import Budget


def seed_initial_data(db: Session) -> None:
    """
    Ensures that the default demo account, sample transactions,
    monthly budgets, and clean UAT tester account exist so
    new clones and local runs work out-of-the-box.
    """
    demo_email = "satyajit@example.com"
    demo_user = db.query(User).filter(User.email == demo_email).first()

    if not demo_user:
        demo_user = User(
            name="Satyajit Das",
            email=demo_email,
            hashed_password=get_password_hash("SecurePassword123!"),
            currency="INR",
        )
        db.add(demo_user)
        db.commit()
        db.refresh(demo_user)
        print(f"[+] Demo user seeded: {demo_email}")

    # Ensure dedicated UAT testing account exists for SDLC verification
    uat_email = "uat.tester@finwise.ai"
    uat_user = db.query(User).filter(User.email == uat_email).first()
    if not uat_user:
        uat_user = User(
            name="UAT SDLC Tester",
            email=uat_email,
            hashed_password=get_password_hash("UatTesting2026!"),
            currency="INR",
        )
        db.add(uat_user)
        db.commit()
        db.refresh(uat_user)
        print(f"[+] UAT Tester user seeded: {uat_email}")

    # Check transactions
    tx_count = db.query(Transaction).filter(Transaction.user_id == demo_user.id).count()
    if tx_count == 0:
        sample_transactions = build_realistic_transactions()
        for desc, amt, tx_type, cat, tx_date, is_anom, reason in sample_transactions:
            db.add(
                Transaction(
                    user_id=demo_user.id,
                    description=desc,
                    amount=amt,
                    transaction_type=tx_type,
                    category=cat,
                    transaction_date=tx_date,
                    is_flagged_anomaly=is_anom,
                    anomaly_reason=reason,
                )
            )
        db.commit()
        print(f"[+] Seeded {len(sample_transactions)} transactions for demo user.")

    # Check budgets
    now = datetime.now(timezone.utc)
    target_month = now.month
    target_year = now.year
    budget_count = (
        db.query(Budget)
        .filter(
            Budget.user_id == demo_user.id,
            Budget.month == target_month,
            Budget.year == target_year,
        )
        .count()
    )
    if budget_count == 0:
        default_budgets = [
            ("Food", 15000.0),
            ("Rent", 18000.0),
            ("Shopping", 8000.0),
            ("Transportation", 5000.0),
            ("Entertainment", 4000.0),
            ("Bills", 6000.0),
            ("Healthcare", 3000.0),
            ("Education", 5000.0),
            ("Travel", 6000.0),
            ("Investments", 15000.0),
        ]
        for cat, limit in default_budgets:
            db.add(
                Budget(
                    user_id=demo_user.id,
                    category=cat,
                    monthly_limit=limit,
                    month=target_month,
                    year=target_year,
                )
            )
        db.commit()
        print(f"[+] Seeded {len(default_budgets)} default budgets for demo user.")
