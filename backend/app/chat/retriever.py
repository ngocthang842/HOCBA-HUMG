from dataclasses import dataclass
from typing import Optional

import numpy as np
from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.chat.normalizer import normalize_query


@dataclass
class DocEntry:
    id: int
    intent: str
    role_scope: str
    title: str
    search_text: str
    answer: str
    dynamic_source: Optional[str]


class HybridRetriever:
    """BM25 + TF-IDF cosine retriever over knowledge_docs cached in RAM."""

    def __init__(self) -> None:
        self.docs: list[DocEntry] = []
        self._bm25: Optional[BM25Okapi] = None
        self._tfidf: Optional[TfidfVectorizer] = None
        self._tfidf_matrix = None

    def rebuild(self, entries: list[DocEntry]) -> None:
        self.docs = entries
        if not entries:
            self._bm25 = None
            self._tfidf = None
            self._tfidf_matrix = None
            return
        corpus = [normalize_query(d.search_text)[1] for d in entries]
        tokenized = [c.split() for c in corpus]
        self._bm25 = BM25Okapi(tokenized)
        self._tfidf = TfidfVectorizer(ngram_range=(1, 2))
        self._tfidf_matrix = self._tfidf.fit_transform(corpus)

    def search(self, query: str, role_scope: str = "candidate", top_k: int = 3) -> list[tuple[DocEntry, float]]:
        if not self.docs or self._bm25 is None or self._tfidf is None:
            return []
        _, q_exp = normalize_query(query)
        tokens = q_exp.split()
        bm25_scores = self._bm25.get_scores(tokens)
        if np.max(bm25_scores) > 0:
            bm25_scores = bm25_scores / np.max(bm25_scores)

        q_vec = self._tfidf.transform([q_exp])
        tfidf_scores = cosine_similarity(q_vec, self._tfidf_matrix)[0]

        combined = 0.55 * bm25_scores + 0.45 * tfidf_scores
        results: list[tuple[DocEntry, float]] = []
        for idx, score in enumerate(combined):
            doc = self.docs[idx]
            if role_scope == "candidate" and doc.role_scope == "staff":
                continue
            results.append((doc, float(score)))
        results.sort(key=lambda x: -x[1])
        return results[:top_k]


hybrid_retriever = HybridRetriever()
