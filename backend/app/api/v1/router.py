from fastapi import APIRouter
from app.api.v1.endpoints import (
    health,
    auth,
    transactions,
    analytics,
    ml,
    budgets,
    assistant,
    reports,
    planning,
)

api_router = APIRouter()

api_router.include_router(health.router, tags=["Health & Status"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(transactions.router, prefix="/transactions", tags=["Transactions"])
api_router.include_router(budgets.router, prefix="/budgets", tags=["Budgets"])
api_router.include_router(planning.router, prefix="/planning", tags=["Goals & Recurring Bills"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(ml.router, prefix="/ml", tags=["Machine Learning"])
api_router.include_router(assistant.router, prefix="/assistant", tags=["AI Finance Assistant"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports & Data"])
