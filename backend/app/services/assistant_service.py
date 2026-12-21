import calendar
from datetime import datetime, date, timezone
from typing import Dict, Any, List, Optional, Tuple
import httpx
from sqlalchemy.orm import Session
from sqlalchemy import func, extract

from app.models.transaction import Transaction
from app.models.budget import Budget
from app.models.user import User
from app.core.config import settings

Tuple_Response = Tuple[str, str]


class AssistantService:
    """
    AI Financial Assistant Service.
    Calculates deterministic ground-truth financial figures from user ledger records
    and synthesizes context-grounded responses without financial hallucination.
    """

    def calculate_user_financial_context(self, db: Session, user_id: int) -> Dict[str, Any]:
        """Calculates exact deterministic metrics from the user's database records."""
        now = datetime.now(timezone.utc)
        current_month = now.month
        current_year = now.year

        # Determine previous month
        if current_month == 1:
            prev_month = 12
            prev_year = current_year - 1
        else:
            prev_month = current_month - 1
            prev_year = current_year

        month_name = calendar.month_name[current_month]
        prev_month_name = calendar.month_name[prev_month]

        # 1. Current Month Expenses & Incomes
        cur_expenses_sum = (
            db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(
                Transaction.user_id == user_id,
                Transaction.transaction_type == "expense",
                extract("month", Transaction.transaction_date) == current_month,
                extract("year", Transaction.transaction_date) == current_year,
            )
            .scalar()
        ) or 0.0

        cur_income_sum = (
            db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(
                Transaction.user_id == user_id,
                Transaction.transaction_type == "income",
                extract("month", Transaction.transaction_date) == current_month,
                extract("year", Transaction.transaction_date) == current_year,
            )
            .scalar()
        ) or 0.0

        # 2. Previous Month Expenses
        prev_expenses_sum = (
            db.query(func.coalesce(func.sum(Transaction.amount), 0.0))
            .filter(
                Transaction.user_id == user_id,
                Transaction.transaction_type == "expense",
                extract("month", Transaction.transaction_date) == prev_month,
                extract("year", Transaction.transaction_date) == prev_year,
            )
            .scalar()
        ) or 0.0

        # 3. Current Month Category Breakdown
        cat_rows = (
            db.query(
                Transaction.category,
                func.sum(Transaction.amount).label("total_amt"),
            )
            .filter(
                Transaction.user_id == user_id,
                Transaction.transaction_type == "expense",
                extract("month", Transaction.transaction_date) == current_month,
                extract("year", Transaction.transaction_date) == current_year,
            )
            .group_by(Transaction.category)
            .order_by(func.sum(Transaction.amount).desc())
            .all()
        )

        categories = [
            {"category": r.category, "amount": float(r.total_amt)}
            for r in cat_rows
        ]
        top_cat = categories[0] if categories else None

        # 4. Budgets & per-category threshold alerts (80% / 100%)
        budgets = (
            db.query(Budget)
            .filter(
                Budget.user_id == user_id,
                Budget.month == current_month,
                Budget.year == current_year,
            )
            .all()
        )
        total_budget_limit = sum(b.monthly_limit for b in budgets)
        spent_by_cat = {c["category"]: c["amount"] for c in categories}
        budget_alerts = []
        for b in budgets:
            cat_spent = spent_by_cat.get(b.category, 0.0)
            pct = round((cat_spent / b.monthly_limit * 100), 1) if b.monthly_limit > 0 else 0.0
            if pct >= 80.0:
                budget_alerts.append({
                    "category": b.category,
                    "spent": round(cat_spent, 2),
                    "limit": round(b.monthly_limit, 2),
                    "percentage": pct,
                    "status": "exceeded" if pct >= 100.0 else "warning",
                })

        # 5. Flagged Anomalies (include top unreviewed details for generative & grounded reasoning)
        flagged_txs = (
            db.query(Transaction)
            .filter(
                Transaction.user_id == user_id,
                Transaction.is_flagged_anomaly == True,
                Transaction.review_status == "unreviewed",
            )
            .order_by(Transaction.amount.desc())
            .limit(5)
            .all()
        )
        flagged_count = (
            db.query(func.count(Transaction.id))
            .filter(
                Transaction.user_id == user_id,
                Transaction.is_flagged_anomaly == True,
            )
            .scalar()
        ) or 0
        unreviewed_anomalies = [
            {
                "description": t.description,
                "amount": float(t.amount),
                "category": t.category,
                "date": str(t.transaction_date),
            }
            for t in flagged_txs
        ]

        savings = cur_income_sum - cur_expenses_sum
        savings_rate = round((savings / cur_income_sum * 100), 1) if cur_income_sum > 0 else 0.0
        mom_diff = cur_expenses_sum - prev_expenses_sum
        mom_pct = round((mom_diff / prev_expenses_sum * 100), 1) if prev_expenses_sum > 0 else 0.0

        return {
            "current_month": month_name,
            "current_year": current_year,
            "previous_month": prev_month_name,
            "current_expenses": float(cur_expenses_sum),
            "current_income": float(cur_income_sum),
            "current_savings": float(savings),
            "savings_rate": savings_rate,
            "previous_expenses": float(prev_expenses_sum),
            "mom_diff": float(mom_diff),
            "mom_pct": mom_pct,
            "categories": categories,
            "top_category": top_cat,
            "total_budget": float(total_budget_limit),
            "budget_exceeded": cur_expenses_sum > total_budget_limit if total_budget_limit > 0 else False,
            "budget_alerts": budget_alerts,
            "flagged_anomalies_count": int(flagged_count),
            "unreviewed_anomalies": unreviewed_anomalies,
        }

    def generate_grounded_response(self, user_msg: str, ctx: Dict[str, Any]) -> Tuple_Response:
        """
        Synthesizes a factually grounded answer matching the user query with
        the exact computed financial figures.
        """
        msg = user_msg.lower().strip()
        month = ctx["current_month"]
        exp = ctx["current_expenses"]
        inc = ctx["current_income"]
        sav = ctx["current_savings"]
        sav_rate = ctx["savings_rate"]
        top = ctx["top_category"]
        prev_exp = ctx["previous_expenses"]
        bgt = ctx["total_budget"]

        # Intent: Alerts, notifications, or anomalies
        if any(w in msg for w in ["alert", "notification", "anomal", "unusual", "outlier", "flag", "warning"]):
            lines = []
            for ba in ctx.get("budget_alerts", []):
                tag = "EXCEEDED (100%+)" if ba["status"] == "exceeded" else "WARNING (80%+)"
                lines.append(f"• **{ba['category']} [{tag}]**: ₹{ba['spent']:,.0f} / ₹{ba['limit']:,.0f} ({ba['percentage']}%)")
            for ua in ctx.get("unreviewed_anomalies", []):
                lines.append(f"• **ML Outlier ({ua['category']})**: {ua['description']} — ₹{ua['amount']:,.0f} on {ua['date']}")
            if lines:
                return (
                    f"Here are your live alerts for {month} {ctx['current_year']}:\n\n" + "\n".join(lines),
                    "alerts_summary",
                )
            return (
                f"✅ All clear! No budgets have crossed the 80% warning threshold and there are no unreviewed anomalies in {month}.",
                "alerts_summary",
            )

        # Intent: Biggest spending category
        if any(w in msg for w in ["biggest", "highest", "top category", "most", "largest", "maximum"]):
            if top:
                pct = round((top["amount"] / exp * 100), 1) if exp > 0 else 0.0
                return (
                    f"Your biggest spending category in {month} is **{top['category']}** "
                    f"with total expenses of ₹{top['amount']:,.2f} ({pct}% of your total monthly expenditures).",
                    "top_category",
                )
            return (
                f"You do not have any recorded expenses for {month} yet.",
                "top_category",
            )

        # Intent: Total spending this month
        if any(w in msg for w in ["spend", "expense", "spent", "spending"]):
            if "last month" in msg or "previous" in msg or "compare" in msg:
                trend_dir = "higher" if ctx["mom_diff"] > 0 else "lower"
                return (
                    f"In {ctx['previous_month']}, you spent ₹{prev_exp:,.2f}. "
                    f"So far in {month}, you have spent ₹{exp:,.2f}. "
                    f"Your spending is {abs(ctx['mom_pct'])}% {trend_dir} than last month.",
                    "compare_monthly_spending",
                )
            return (
                f"Your total spending for {month} {ctx['current_year']} is ₹{exp:,.2f} "
                f"across {len(ctx['categories'])} expense categories.",
                "current_spending",
            )

        # Intent: Savings
        if any(w in msg for w in ["save", "saving", "savings", "balance", "left over"]):
            if inc > 0:
                return (
                    f"In {month}, you earned ₹{inc:,.2f} and spent ₹{exp:,.2f}, resulting in net savings "
                    f"of ₹{sav:,.2f} (a savings rate of {sav_rate}%).",
                    "savings_summary",
                )
            return (
                f"Your net balance for {month} is ₹{sav:,.2f} (Total Income: ₹{inc:,.2f}, Total Expenses: ₹{exp:,.2f}).",
                "savings_summary",
            )

        # Intent: Budget limits and predictions
        if any(w in msg for w in ["budget", "exceed", "limit", "over budget"]):
            if bgt > 0:
                if exp > bgt:
                    over = exp - bgt
                    return (
                        f"⚠️ Yes, your expenses (₹{exp:,.2f}) have exceeded your total monthly budget "
                        f"threshold of ₹{bgt:,.2f} by ₹{over:,.2f}.",
                        "budget_status",
                    )
                remaining = bgt - exp
                pct = round((exp / bgt * 100), 1)
                return (
                    f"✅ You are currently within budget! You have utilized {pct}% of your ₹{bgt:,.2f} limit, "
                    f"with ₹{remaining:,.2f} remaining for the rest of {month}.",
                    "budget_status",
                )
            return (
                f"You have spent ₹{exp:,.2f} in {month}, but you haven't set any budget limits yet. "
                f"Head over to the Budgets page to configure monthly thresholds!",
                "budget_status",
            )

        # Intent: Suggestions to reduce spending
        if any(w in msg for w in ["reduce", "cut", "save more", "suggestion", "advice", "tip"]):
            advice_lines = []
            if top:
                advice_lines.append(
                    f"1. **Audit {top['category']}**: This is your highest expenditure at ₹{top['amount']:,.2f}. Look for recurring discretionary subscriptions or dining receipts."
                )
            if ctx["mom_diff"] > 0:
                advice_lines.append(
                    f"2. **Address Month-Over-Month Spike**: Your expenditures rose by {ctx['mom_pct']}% compared to {ctx['previous_month']}."
                )
            advice_lines.append(
                "3. **Set Category Budgets**: Allocating strict limits for non-essential categories (e.g., Shopping, Entertainment) prevents impulse transactions."
            )
            return (
                "Here are actionable suggestions grounded in your active financial ledger:\n\n" + "\n".join(advice_lines),
                "spending_suggestions",
            )

        # General summary default
        summary = (
            f"Here is your financial summary for {month} {ctx['current_year']}:\n"
            f"• **Total Income**: ₹{inc:,.2f}\n"
            f"• **Total Expenses**: ₹{exp:,.2f}\n"
            f"• **Net Savings**: ₹{sav:,.2f} ({sav_rate}%)\n"
        )
        if top:
            summary += f"• **Top Category**: {top['category']} (₹{top['amount']:,.2f})\n"
        if bgt > 0:
            summary += f"• **Budget Status**: ₹{exp:,.2f} of ₹{bgt:,.2f} used\n"
        if ctx["flagged_anomalies_count"] > 0:
            summary += f"• **Alert**: {ctx['flagged_anomalies_count']} unusual transaction(s) flagged for review.\n"

        return (summary, "general_summary")

    async def answer_query(self, db: Session, user_id: int, message: str) -> Dict[str, Any]:
        """
        Main query responder. Computes exact context metrics, generates grounded response,
        and optionally proxies through configured LLM provider if an API key is available.
        """
        ctx = self.calculate_user_financial_context(db, user_id)
        grounded_text, intent = self.generate_grounded_response(message, ctx)

        # Optional generative LLM reasoning (Gemini / OpenAI / Groq) grounded in live ledger context
        llm_response = await self._call_llm(message, ctx, grounded_text)
        if llm_response:
            grounded_text = llm_response

        return {
            "response": grounded_text,
            "intent": intent,
            "data_context": {
                "current_expenses": ctx["current_expenses"],
                "current_income": ctx["current_income"],
                "current_savings": ctx["current_savings"],
                "savings_rate": ctx["savings_rate"],
                "month": ctx["current_month"],
            },
        }

    def _build_system_prompt(self, context: Dict[str, Any], grounded_baseline: str) -> str:
        alerts_txt = ", ".join(
            f"{a['category']} {a['percentage']}% (₹{a['spent']:,.0f}/₹{a['limit']:,.0f})"
            for a in context.get("budget_alerts", [])
        ) or "None"
        anom_txt = ", ".join(
            f"{u['description']} ₹{u['amount']:,.0f} ({u['category']})"
            for u in context.get("unreviewed_anomalies", [])
        ) or "None"
        cats_txt = ", ".join(
            f"{c['category']}: ₹{c['amount']:,.0f}" for c in context.get("categories", [])[:6]
        ) or "None"
        return (
            "You are FinWise AI, an expert personal finance assistant. "
            "You MUST ONLY cite the verified financial ledger metrics below. "
            "NEVER hallucinate or invent numbers, dates, or transactions. Use INR (₹) formatting concisely.\n\n"
            f"Verified Ledger Context ({context['current_month']} {context['current_year']}):\n"
            f"- Total Income: ₹{context['current_income']:,.2f}\n"
            f"- Total Expenses: ₹{context['current_expenses']:,.2f}\n"
            f"- Net Savings: ₹{context['current_savings']:,.2f} ({context['savings_rate']}%)\n"
            f"- Previous Month Expenses: ₹{context['previous_expenses']:,.2f}\n"
            f"- Monthly Budget Limit: ₹{context['total_budget']:,.2f}\n"
            f"- Top Categories: {cats_txt}\n"
            f"- Active Budget Threshold Alerts (>=80%/100%): {alerts_txt}\n"
            f"- Unreviewed Anomaly Flags: {anom_txt}\n"
            f"- Deterministic Baseline Summary: {grounded_baseline}\n"
        )

    async def _call_llm(
        self,
        user_message: str,
        context: Dict[str, Any],
        grounded_baseline: str,
    ) -> Optional[str]:
        """Dispatches grounded generative reasoning to Gemini, Groq, or OpenAI when configured."""
        provider = (getattr(settings, "LLM_PROVIDER", "") or "fallback").lower().strip()
        if provider == "fallback":
            return None

        system_prompt = self._build_system_prompt(context, grounded_baseline)
        gemini_key = getattr(settings, "GEMINI_API_KEY", "") or ""
        openai_key = getattr(settings, "OPENAI_API_KEY", "") or ""
        groq_key = getattr(settings, "GROQ_API_KEY", "") or ""

        try:
            if (provider == "gemini" or (not openai_key and not groq_key)) and gemini_key.strip():
                return await self._call_gemini(gemini_key.strip(), system_prompt, user_message)
            if provider == "groq" and groq_key.strip():
                return await self._call_openai_compatible(
                    "https://api.groq.com/openai/v1/chat/completions",
                    groq_key.strip(),
                    "llama-3.1-8b-instant",
                    system_prompt,
                    user_message,
                )
            if openai_key.startswith("sk-"):
                return await self._call_openai_compatible(
                    "https://api.openai.com/v1/chat/completions",
                    openai_key.strip(),
                    "gpt-4o-mini",
                    system_prompt,
                    user_message,
                )
        except Exception:
            # Silently fall back to deterministic zero-hallucination grounded response
            return None
        return None

    async def _call_gemini(self, api_key: str, system_prompt: str, user_message: str) -> Optional[str]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={api_key}"
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_message}]}],
            "generationConfig": {"temperature": 0.3, "maxOutputTokens": 350},
        }
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(url, json=body)
            if resp.status_code == 200:
                candidates = resp.json().get("candidates") or []
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts") or []
                    if parts and parts[0].get("text"):
                        return parts[0]["text"].strip()
        return None

    async def _call_openai_compatible(
        self,
        endpoint: str,
        api_key: str,
        model: str,
        system_prompt: str,
        user_message: str,
    ) -> Optional[str]:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
            "max_tokens": 350,
            "temperature": 0.3,
        }
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(endpoint, headers=headers, json=body)
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"]
        return None


# Helper tuple type annotation
Tuple_Response = tuple[str, str]

assistant_service = AssistantService()
