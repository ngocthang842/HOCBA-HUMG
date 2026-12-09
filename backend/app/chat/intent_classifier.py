import json
import re
import warnings
from pathlib import Path
from typing import Optional

import joblib
import sklearn
from sklearn.exceptions import InconsistentVersionWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from app.chat.normalizer import normalize_query
from app.core.config import ROOT_DIR

MODEL_DIR = ROOT_DIR / "backend" / "models_artifacts"
DEFAULT_MODEL_PATH = MODEL_DIR / "intent_classifier.pkl"


def featurize_query(text: str) -> str:
    """Dual-channel (lowercase accented + expanded unaccented) with entity masking."""
    nfc, expanded = normalize_query(text)
    masked_nfc = re.sub(r"\bMDA\d{2}-\d{6}\b", " __mahoso__ ", nfc, flags=re.IGNORECASE)
    masked_nfc = re.sub(r"\b\d{12}\b", " __cccd__ ", masked_nfc)
    masked_nfc = re.sub(r"\b[A-DX]\d{2}\b", " __tohop__ ", masked_nfc, flags=re.IGNORECASE)

    masked_exp = re.sub(r"\bmda\d{2}-\d{6}\b", " __mahoso__ ", expanded, flags=re.IGNORECASE)
    masked_exp = re.sub(r"\b\d{12}\b", " __cccd__ ", masked_exp)
    masked_exp = re.sub(r"\b[a-dx]\d{2}\b", " __tohop__ ", masked_exp, flags=re.IGNORECASE)
    return f"{masked_nfc.lower()} | {masked_exp}"


def build_pipeline() -> Pipeline:
    features = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, sublinear_tf=True)),
        ]
    )
    clf = LogisticRegression(class_weight="balanced", max_iter=1000, C=6.0)
    return Pipeline([("features", features), ("clf", clf)])


class IntentClassifierService:
    def __init__(self) -> None:
        self._pipeline: Optional[Pipeline] = None
        self.version: str = "seed-bootstrap"

    def load_or_bootstrap(self, model_path: Optional[Path] = None) -> None:
        target = model_path or DEFAULT_MODEL_PATH
        if target.exists():
            try:
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter("always", InconsistentVersionWarning)
                    bundle = joblib.load(target)
                has_mismatch = any(issubclass(w.category, InconsistentVersionWarning) for w in caught)
                if not has_mismatch:
                    self._pipeline = bundle["pipeline"]
                    self.version = bundle.get("version", "loaded")
                    return
            except Exception:
                pass
        self._bootstrap_from_seed()

    def _bootstrap_from_seed(self) -> None:
        seed_file = ROOT_DIR / "seed" / "faq_seed.json"
        if not seed_file.exists():
            return
        data = json.loads(seed_file.read_text(encoding="utf-8"))
        texts: list[str] = []
        labels: list[str] = []
        for item in data.get("items", []):
            intent = item["intent"]
            for q in item.get("questions", []):
                texts.append(featurize_query(q))
                labels.append(intent)
        if texts and len(set(labels)) >= 2:
            pipe = build_pipeline()
            pipe.fit(texts, labels)
            self._pipeline = pipe
            self.version = "seed-bootstrap"

    def train_from_samples(self, texts: list[str], labels: list[str], version: str) -> Pipeline:
        processed = [featurize_query(t) for t in texts]
        pipe = build_pipeline()
        pipe.fit(processed, labels)
        self._pipeline = pipe
        self.version = version
        return pipe

    def predict(self, query: str) -> tuple[str, float]:
        if self._pipeline is None:
            self.load_or_bootstrap()
        if self._pipeline is None:
            return ("out_of_scope", 0.0)
        feat = featurize_query(query)
        probs = self._pipeline.predict_proba([feat])[0]
        classes = self._pipeline.classes_
        best_idx = int(probs.argmax())
        return str(classes[best_idx]), float(probs[best_idx])


intent_classifier = IntentClassifierService()
