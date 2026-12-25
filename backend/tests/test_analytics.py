from datetime import date


def test_analytics_endpoints(client):
    # Register and seed user
    res = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Analytics User",
            "email": "analytics@example.com",
            "password": "Password123!",
            "currency": "INR",
        },
    )
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Seed data
    client.post("/api/v1/transactions/seed", headers=headers)

    # 1. Category breakdown
    cat_res = client.get("/api/v1/analytics/category-breakdown", headers=headers)
    assert cat_res.status_code == 200
    cat_data = cat_res.json()
    assert "categories" in cat_data
    assert len(cat_data["categories"]) > 0
    assert cat_data["total_expense"] > 0

    # 2. Monthly comparison
    comp_res = client.get("/api/v1/analytics/monthly-comparison", headers=headers)
    assert comp_res.status_code == 200
    comp_data = comp_res.json()
    assert "categories" in comp_data

    # 3. Cashflow trends
    trend_res = client.get("/api/v1/analytics/cashflow-trends", headers=headers)
    assert trend_res.status_code == 200
    trend_data = trend_res.json()
    assert len(trend_data) == 6


def test_live_alerts_thresholds_and_anomalies(client, auth_headers, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "LLM_PROVIDER", "fallback")
    today = date.today()
    # 100%+ exceeded budget (`Shopping`: 12000 spent / 8000 limit)
    client.post(
        "/api/v1/budgets/",
        headers=auth_headers,
        json={"category": "Shopping", "monthly_limit": 8000.0, "month": today.month, "year": today.year},
    )
    client.post(
        "/api/v1/transactions",
        headers=auth_headers,
        json={
            "description": "Electronics Laptop Upgrade",
            "amount": 12000.0,
            "transaction_type": "expense",
            "category": "Shopping",
            "transaction_date": today.isoformat(),
        },
    )

    # 80%+ warning budget (`Food`: 8500 spent / 10000 limit)
    client.post(
        "/api/v1/budgets/",
        headers=auth_headers,
        json={"category": "Food", "monthly_limit": 10000.0, "month": today.month, "year": today.year},
    )
    client.post(
        "/api/v1/transactions",
        headers=auth_headers,
        json={
            "description": "Weekly Family Groceries",
            "amount": 8500.0,
            "transaction_type": "expense",
            "category": "Food",
            "transaction_date": today.isoformat(),
        },
    )

    alerts_res = client.get("/api/v1/analytics/alerts", headers=auth_headers)
    assert alerts_res.status_code == 200
    payload = alerts_res.json()
    assert payload["critical_count"] >= 1
    assert payload["warning_count"] >= 1
    alert_types = {(a["category"], a["type"]) for a in payload["alerts"]}
    assert ("Shopping", "budget_exceeded") in alert_types
    assert ("Food", "budget_warning") in alert_types

    # Assistant alerts intent responds grounded in live alerts
    chat_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "Show my budget alerts and notifications"},
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["intent"] == "alerts_summary"
    assert "Shopping" in chat_res.json()["response"]

    # Single-roundtrip bootstrap returns all core workspace keys cleanly
    boot_res = client.get("/api/v1/analytics/bootstrap", headers=auth_headers)
    assert boot_res.status_code == 200
    boot = boot_res.json()
    for key in [
        "summary",
        "transactions",
        "cashflow_trends",
        "category_breakdown",
        "monthly_comparison",
        "budgets_status",
        "planning_overview",
        "anomalies",
        "alerts",
    ]:
        assert key in boot
