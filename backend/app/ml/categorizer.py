import threading
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import joblib
import numpy as np

ML_DIR = Path(__file__).resolve().parent
MODEL_PATH = ML_DIR / "artifacts" / "expense_categorizer.joblib"


class ExpenseCategorizer:
    """
    Thread-safe NLP Expense Categorization Engine.
    Combines active-learning personalized correction memory with a pre-trained
    Scikit-learn TF-IDF + Multinomial Logistic Regression probability pipeline.
    """

    _instance = None
    _lock = threading.Lock()

    def __init__(self):
        self.model = None
        self.version = "1.1.0"
        self.classes: List[str] = []
        self._load_or_train()

    @classmethod
    def get_instance(cls) -> "ExpenseCategorizer":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def _load_or_train(self) -> None:
        if MODEL_PATH.exists():
            data = joblib.load(MODEL_PATH)
            self.model = data["model"]
            self.version = data.get("version", "1.1.0")
            self.classes = list(data.get("classes", []))
        else:
            from app.ml.train_categorizer import train_and_export_model
            data = train_and_export_model()
            self.model = data["model"]
            self.version = data.get("version", "1.1.0")
            self.classes = list(data.get("classes", []))

    @staticmethod
    def _match_user_correction(
        text: str,
        user_corrections: Optional[List[Tuple[str, str]]],
    ) -> Optional[str]:
        """Checks personalized user feedback (exact match or strong token overlap)."""
        if not user_corrections:
            return None

        norm_query = text.strip().lower()
        query_tokens = {tok for tok in norm_query.split() if len(tok) > 2}

        for corr_desc, corr_cat in user_corrections:
            norm_corr = corr_desc.strip().lower()
            if norm_corr == norm_query:
                return corr_cat

        if query_tokens:
            for corr_desc, corr_cat in user_corrections:
                corr_tokens = {tok for tok in corr_desc.strip().lower().split() if len(tok) > 2}
                if corr_tokens and len(query_tokens & corr_tokens) / len(query_tokens | corr_tokens) >= 0.75:
                    return corr_cat

        return None

    def predict(
        self,
        description: str,
        user_corrections: Optional[List[Tuple[str, str]]] = None,
    ) -> Dict[str, object]:
        """Predicts the category for a transaction description with calibrated top-k probabilities."""
        if not description or not description.strip():
            return {
                "description": description,
                "predicted_category": "Other",
                "confidence": 0.5,
                "model_version": self.version,
                "prediction_source": "fallback_default",
                "top_candidates": [{"category": "Other", "confidence": 0.5}],
            }

        text = description.strip()

        # 1. Check Active Learning user correction memory first
        memorized_cat = self._match_user_correction(text, user_corrections)
        if memorized_cat:
            return {
                "description": text,
                "predicted_category": memorized_cat,
                "confidence": 0.97,
                "model_version": self.version,
                "prediction_source": "active_learning_memory",
                "top_candidates": [{"category": memorized_cat, "confidence": 0.97}],
            }

        # 2. Run TF-IDF + Logistic Regression inference
        probs = self.model.predict_proba([text])[0]
        sorted_indices = np.argsort(probs)[::-1]
        max_idx = int(sorted_indices[0])
        predicted_cat = str(self.model.classes_[max_idx])
        confidence = round(float(probs[max_idx]), 2)

        top_candidates = [
            {
                "category": str(self.model.classes_[int(idx)]),
                "confidence": round(float(probs[int(idx)]), 2),
            }
            for idx in sorted_indices[:3]
        ]

        return {
            "description": text,
            "predicted_category": predicted_cat,
            "confidence": confidence,
            "model_version": self.version,
            "prediction_source": "tfidf_logreg",
            "top_candidates": top_candidates,
        }


categorizer = ExpenseCategorizer.get_instance()
