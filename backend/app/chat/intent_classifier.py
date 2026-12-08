import json
from pathlib import Path
from typing import Optional

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

from app.chat.normalizer import normalize_query
from app.core.config import ROOT_DIR

MODEL_DIR = ROOT_DIR / "backend" / "models_artifacts"
DEFAULT_MODEL_PATH = MODEL_DIR / "intent_classifier.pkl"


def build_pipeline() -> Pipeline:
    features = FeatureUnion(
        [
            ("word", TfidfVectorizer(ngram_range=(1, 2), min_df=1, sublinear_tf=True)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=1, sublinear_tf=True)),
        ]
    )
    clf = LogisticRegression(class_weight="balanced", max_iter=1000, C=2.5)
    return Pipeline([("features", features), ("clf", clf)])


class IntentClassifierService:
    def __init__(self) -> None:
        self._pipeline: Optional[Pipeline] = None
        self.version: str = "seed-bootstrap"

    def load_or_bootstrap(self, model_path: Optional[Path] = None) -> None:
        target = model_path or DEFAULT_MODEL_PATH
        if target.exists():
            try:
                bundle = joblib.load(target)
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
                _, expanded = normalize_query(q)
                texts.append(expanded)
                labels.append(intent)
                texts.append(q.lower())
                labels.append(intent)
        if texts and len(set(labels)) >= 2:
            pipe = build_pipeline()
            pipe.fit(texts, labels)
            self._pipeline = pipe
            self.version = "seed-bootstrap"

    def train_from_samples(self, texts: list[str], labels: list[str], version: str) -> Pipeline:
        processed = [normalize_query(t)[1] for t in texts]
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
        _, expanded = normalize_query(query)
        probs = self._pipeline.predict_proba([expanded])[0]
        classes = self._pipeline.classes_
        best_idx = int(probs.argmax())
        return str(classes[best_idx]), float(probs[best_idx])


intent_classifier = IntentClassifierService()
