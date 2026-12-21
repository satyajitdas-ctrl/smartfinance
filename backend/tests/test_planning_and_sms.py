from datetime import date, timedelta


def test_savings_goals_and_recurring_bills(client, auth_headers):
    # 1. Seed starter goals and verify progress math
    seed_g = client.post("/api/v1/planning/goals/seed-defaults", headers=auth_headers)
    assert seed_g.status_code == 200
    assert len(seed_g.json()) >= 3

    # 2. Create custom goal & contribute to completion
    g_res = client.post(
        "/api/v1/planning/goals",
        headers=auth_headers,
        json={
            "name": "Home Studio Mic",
            "category": "Gadget",
            "target_amount": 10000.0,
            "current_amount": 6000.0,
        },
    )
    assert g_res.status_code == 201
    goal_id = g_res.json()["id"]
    assert g_res.json()["progress_percentage"] == 60.0

    contrib = client.post(
        f"/api/v1/planning/goals/{goal_id}/contribute",
        headers=auth_headers,
        json={"amount": 4000.0},
    )
    assert contrib.status_code == 200
    assert contrib.json()["is_completed"] is True
    assert contrib.json()["remaining_amount"] == 0.0

    # 3. Create recurring bill due tomorrow -> appears in alerts -> post-now creates tx & advances date
    tomorrow = date.today() + timedelta(days=1)
    r_res = client.post(
        "/api/v1/planning/recurring",
        headers=auth_headers,
        json={
            "description": "Airtel Fiber Broadband",
            "amount": 999.0,
            "transaction_type": "expense",
            "category": "Bills",
            "cadence": "monthly",
            "next_due_date": tomorrow.isoformat(),
        },
    )
    assert r_res.status_code == 201
    rule_id = r_res.json()["id"]

    alerts_res = client.get("/api/v1/analytics/alerts", headers=auth_headers)
    assert alerts_res.status_code == 200
    assert any(a["type"] == "upcoming_bill" for a in alerts_res.json()["alerts"])

    post_res = client.post(f"/api/v1/planning/recurring/{rule_id}/post-now", headers=auth_headers)
    assert post_res.status_code == 200
    assert post_res.json()["rule"]["next_due_date"] > tomorrow.isoformat()

    # Toggle pause/resume & delete cleanup
    tog = client.patch(f"/api/v1/planning/recurring/{rule_id}/toggle", headers=auth_headers)
    assert tog.status_code == 200
    assert tog.json()["is_active"] is False

    assert client.delete(f"/api/v1/planning/goals/{goal_id}", headers=auth_headers).status_code == 200
    assert client.delete(f"/api/v1/planning/recurring/{rule_id}", headers=auth_headers).status_code == 200


def test_budget_copy_previous_and_sms_parser(client, auth_headers):
    # Create a budget in previous month and roll it forward
    today = date.today()
    prev_m = today.month - 1 if today.month > 1 else 12
    prev_y = today.year if today.month > 1 else today.year - 1
    client.post(
        "/api/v1/budgets/",
        headers=auth_headers,
        json={"category": "Travel", "monthly_limit": 12000.0, "month": prev_m, "year": prev_y},
    )

    copy_res = client.post(
        f"/api/v1/budgets/copy-previous?month={today.month}&year={today.year}",
        headers=auth_headers,
    )
    assert copy_res.status_code == 200
    assert any(b["category"] == "Travel" and b["monthly_limit"] == 12000.0 for b in copy_res.json())

    # UPI debit SMS parse
    debit = client.post(
        "/api/v1/ml/parse-sms",
        headers=auth_headers,
        json={"raw_text": "INR 850.50 debited from A/c XX4120 on 21-12-2026 at Swiggy via UPI"},
    )
    assert debit.status_code == 200
    d_json = debit.json()
    assert d_json["amount"] == 850.5
    assert d_json["transaction_type"] == "expense"
    assert d_json["category"] == "Food"
    assert "Swiggy" in d_json["description"]

    # Bank salary credit SMS parse
    credit = client.post(
        "/api/v1/ml/parse-sms",
        headers=auth_headers,
        json={"raw_text": "Credited Rs. 1,25,000 to A/c XX9900 from Tech Corp Salary"},
    )
    assert credit.status_code == 200
    c_json = credit.json()
    assert c_json["amount"] == 125000.0
    assert c_json["transaction_type"] == "income"
    assert c_json["category"] == "Salary"
