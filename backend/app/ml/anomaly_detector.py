import math
from typing import List, Dict, Any
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest


class AnomalyDetector:
    """
    Ensemble ML Anomaly Detection Engine for Personal Finance.
    Combines:
      1. Scikit-learn Isolation Forest over engineered log/ratio/dispersion features
      2. Robust MAD Modified Z-Score (0.6745 * |x - median| / MAD)
      3. Tukey IQR Fence (Q3 + 1.5 * IQR) & Category Mean Ratio
    to detect spending outliers reliably without mislabeling statistical spikes as fraud.
    """

    def __init__(self, contamination: float = 0.08, random_state: int = 42):
        self.contamination = contamination
        self.random_state = random_state

    @staticmethod
    def _compute_category_stats(df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
        cat_stats: Dict[str, Dict[str, float]] = {}
        for cat, group in df.groupby("category"):
            amounts = group["amount"].astype(float).values
            mean_val = float(np.mean(amounts))
            median_val = float(np.median(amounts))
            std_val = float(np.std(amounts, ddof=0)) if len(amounts) > 1 else (mean_val * 0.3)
            mad_val = float(np.median(np.abs(amounts - median_val))) if len(amounts) > 1 else (median_val * 0.2)
            q1, q3 = np.percentile(amounts, [25, 75]) if len(amounts) >= 4 else (median_val * 0.75, median_val * 1.25)
            iqr_val = float(q3 - q1)
            tukey_fence = float(q3 + 1.5 * max(iqr_val, median_val * 0.15))

            cat_stats[str(cat)] = {
                "mean": mean_val,
                "std": std_val if std_val > 0 else (mean_val * 0.2 or 1.0),
                "median": median_val,
                "mad": mad_val if mad_val > 0 else (median_val * 0.15 or 1.0),
                "tukey_fence": tukey_fence,
                "iqr": iqr_val if iqr_val > 0 else (median_val * 0.2 or 1.0),
                "count": float(len(amounts)),
            }
        return cat_stats

    def detect_anomalies(self, transactions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Analyzes expense transactions using Ensemble Isolation Forest + Robust MAD/Tukey statistics."""
        if not transactions:
            return []

        df = pd.DataFrame(transactions)
        if "transaction_type" in df.columns:
            df = df[df["transaction_type"] == "expense"].copy()

        if len(df) == 0:
            return []

        cat_stats = self._compute_category_stats(df)
        flagged_anomalies: List[Dict[str, Any]] = []

        if len(df) >= 5:
            features = []
            mod_z_scores = []
            for _, row in df.iterrows():
                amt = float(row["amount"])
                cat = str(row["category"])
                stats = cat_stats[cat]

                ratio = amt / (stats["mean"] if stats["mean"] > 0 else 1.0)
                z_score = abs(amt - stats["mean"]) / stats["std"]
                mod_z = 0.6745 * abs(amt - stats["median"]) / stats["mad"]
                iqr_excess = max(0.0, amt - stats["tukey_fence"]) / stats["iqr"]

                mod_z_scores.append(mod_z)
                features.append([amt, math.log1p(amt), ratio, z_score, iqr_excess])

            X = np.array(features)

            iso_forest = IsolationForest(
                contamination=self.contamination,
                random_state=self.random_state,
                n_estimators=150,
            )
            iso_forest.fit(X)
            raw_scores = iso_forest.decision_function(X)
            predictions = iso_forest.predict(X)

            min_s, max_s = raw_scores.min(), raw_scores.max()
            span = (max_s - min_s) if max_s != min_s else 1.0

            for idx, (_, row) in enumerate(df.iterrows()):
                amt = float(row["amount"])
                cat = str(row["category"])
                stats = cat_stats[cat]
                mean = stats["mean"]
                ratio = amt / (mean if mean > 0 else 1.0)
                mod_z = mod_z_scores[idx]

                iso_norm = float(1.0 - ((raw_scores[idx] - min_s) / span))
                mad_norm = min(1.0, mod_z / 6.0)
                ensemble_score = round((0.65 * iso_norm) + (0.35 * mad_norm), 2)

                is_iso_outlier = predictions[idx] == -1
                is_tukey_outlier = amt > stats["tukey_fence"] and mod_z >= 3.0 and amt >= 800

                is_anomaly = (
                    (is_iso_outlier and ratio >= 1.6 and amt >= 500)
                    or (ratio >= 2.5 and amt >= 1000)
                    or is_tukey_outlier
                )

                if is_anomaly:
                    reason = (
                        f"Transaction amount ₹{amt:,.0f} is {ratio:.1f}x higher than your "
                        f"average {cat} spending of ₹{mean:,.0f} (Modified Z-score: {mod_z:.1f})."
                    )
                    flagged_anomalies.append({
                        "transaction_id": int(row["id"]),
                        "description": str(row["description"]),
                        "amount": amt,
                        "category": cat,
                        "transaction_date": str(row["transaction_date"]),
                        "anomaly_reason": reason,
                        "anomaly_score": max(0.65, min(0.98, ensemble_score)),
                        "review_status": row.get("review_status", "unreviewed") or "unreviewed",
                    })
        else:
            for _, row in df.iterrows():
                amt = float(row["amount"])
                cat = str(row["category"])
                stats = cat_stats[cat]
                mean = stats["mean"]
                ratio = amt / (mean if mean > 0 else 1.0)
                if ratio >= 2.5 and amt >= 1000:
                    reason = (
                        f"Amount ₹{amt:,.0f} significantly exceeds your recorded {cat} "
                        f"average of ₹{mean:,.0f}."
                    )
                    flagged_anomalies.append({
                        "transaction_id": int(row["id"]),
                        "description": str(row["description"]),
                        "amount": amt,
                        "category": cat,
                        "transaction_date": str(row["transaction_date"]),
                        "anomaly_reason": reason,
                        "anomaly_score": 0.85,
                        "review_status": row.get("review_status", "unreviewed") or "unreviewed",
                    })

        return flagged_anomalies


anomaly_detector = AnomalyDetector()
