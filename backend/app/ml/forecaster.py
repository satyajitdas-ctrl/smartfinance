import calendar
from datetime import date
from typing import List, Dict, Any, Optional
import numpy as np
import pandas as pd


class ExpenseForecaster:
    """
    Adaptive Time-Series Spending Forecaster.
    Blends Exponentially Weighted Moving Averages, Ordinary Least Squares Linear Trend
    Regression, and dampened month-to-date burn-rate velocity to project next month's
    category commitments against configured budgets.
    """

    def forecast(
        self,
        transactions: List[Dict[str, Any]],
        budgets: List[Dict[str, Any]],
        reference_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        ref = reference_date or date.today()
        current_year = ref.year
        current_month = ref.month

        if current_month == 12:
            next_month = 1
            next_year = current_year + 1
        else:
            next_month = current_month + 1
            next_year = current_year

        next_month_name = f"{calendar.month_name[next_month]} {next_year}"

        # Dampened month-to-date burn-rate cap avoids day-1 extreme over-extrapolation
        days_in_current_month = calendar.monthrange(current_year, current_month)[1]
        days_passed = max(1, ref.day)
        raw_ratio = days_in_current_month / days_passed
        dampened_ratio = min(raw_ratio, 4.0)

        expense_txs = [
            t for t in transactions
            if t.get("transaction_type") == "expense" and t.get("amount", 0) > 0
        ]

        budget_map = {b["category"]: float(b["monthly_limit"]) for b in budgets if "category" in b}
        total_budget = sum(budget_map.values())

        if not expense_txs:
            default_categories = ["Food", "Shopping", "Transportation", "Bills", "Entertainment", "Rent"]
            category_forecasts = []
            for cat in default_categories:
                b_limit = budget_map.get(cat, 5000.0)
                category_forecasts.append({
                    "category": cat,
                    "predicted_amount": round(b_limit * 0.85, 2),
                    "historical_avg": round(b_limit * 0.85, 2),
                    "trend": "stable",
                })
            total_pred = sum(c["predicted_amount"] for c in category_forecasts)
            return {
                "forecast_month": next_month_name,
                "total_predicted_expense": round(total_pred, 2),
                "current_budget": round(total_budget or (total_pred * 1.1), 2),
                "budget_variance": round(total_pred - (total_budget or total_pred), 2),
                "is_budget_exceeded": total_pred > total_budget if total_budget > 0 else False,
                "categories": category_forecasts,
                "disclaimer": (
                    "Forecasts are algorithmic estimates based on historical spending velocity "
                    "and should be used for budgeting guidance, not guaranteed financial outcomes."
                ),
            }

        df = pd.DataFrame(expense_txs)
        df["dt"] = pd.to_datetime(df["transaction_date"])
        df["year_month"] = df["dt"].dt.to_period("M")

        cat_monthly = (
            df.groupby(["category", "year_month"])["amount"]
            .sum()
            .reset_index()
        )

        all_categories = sorted(df["category"].unique())
        category_forecasts = []
        total_predicted = 0.0

        current_period = pd.Period(f"{current_year}-{current_month:02d}", freq="M")

        for cat in all_categories:
            cat_df = cat_monthly[cat_monthly["category"] == cat].sort_values("year_month")
            monthly_amounts = cat_df["amount"].tolist()

            cur_spent_rows = cat_df[cat_df["year_month"] == current_period]
            cur_spent = float(cur_spent_rows["amount"].iloc[0]) if not cur_spent_rows.empty else 0.0
            cur_month_extrapolated = cur_spent * dampened_ratio if cur_spent > 0 else 0.0

            if len(monthly_amounts) >= 3:
                # Exponentially decaying weights + linear slope dampener
                alpha = 0.45
                exp_weights = np.array([(1 - alpha) ** i for i in range(len(monthly_amounts) - 1, -1, -1)])
                exp_weights /= exp_weights.sum()
                ewma_val = float(np.average(monthly_amounts, weights=exp_weights))

                x = np.arange(len(monthly_amounts))
                y = np.array(monthly_amounts)
                slope, _ = np.polyfit(x, y, 1)

                predicted = max(200.0, ewma_val + (slope * 0.45))
                if slope > (ewma_val * 0.08):
                    trend = "increasing"
                elif slope < -(ewma_val * 0.08):
                    trend = "decreasing"
                else:
                    trend = "stable"
                hist_avg = float(np.mean(monthly_amounts))
            elif len(monthly_amounts) == 2:
                prev, cur = monthly_amounts[0], monthly_amounts[1]
                cur_blend = max(cur, cur_month_extrapolated * 0.7) if cur_month_extrapolated > 0 else cur
                predicted = max(200.0, (prev * 0.35) + (cur_blend * 0.65))
                trend = "increasing" if cur_blend > prev * 1.05 else ("decreasing" if cur_blend < prev * 0.95 else "stable")
                hist_avg = float(np.mean(monthly_amounts))
            else:
                base_val = monthly_amounts[0] if monthly_amounts else 1000.0
                predicted = max(base_val, cur_month_extrapolated) if cur_month_extrapolated > 0 else base_val
                trend = "stable"
                hist_avg = float(base_val)

            predicted = round(float(predicted), 2)
            hist_avg = round(float(hist_avg), 2)
            total_predicted += predicted

            category_forecasts.append({
                "category": cat,
                "predicted_amount": predicted,
                "historical_avg": hist_avg,
                "trend": trend,
            })

        total_predicted = round(total_predicted, 2)
        variance = round(total_predicted - total_budget, 2) if total_budget > 0 else 0.0
        is_exceeded = total_predicted > total_budget if total_budget > 0 else False

        return {
            "forecast_month": next_month_name,
            "total_predicted_expense": total_predicted,
            "current_budget": round(total_budget, 2),
            "budget_variance": variance,
            "is_budget_exceeded": is_exceeded,
            "categories": category_forecasts,
            "disclaimer": (
                "Forecasts are algorithmic estimates based on historical spending patterns and mathematical probability. "
                "They are intended for guidance and financial planning, not guaranteed financial outcomes."
            ),
        }


expense_forecaster = ExpenseForecaster()
