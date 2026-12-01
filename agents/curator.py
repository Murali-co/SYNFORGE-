"""Deduplication: exact + optional embeddings/FAISS; fails closed only on real duplicate errors."""
import re
from difflib import SequenceMatcher

class CuratorAgent:
    def __init__(self, semantic=False, similarity_threshold=0.88):
        self.items = []
        self.threshold = similarity_threshold
        self.model = None
        self.faiss = None
        self.index = None
        if semantic:
            try:
                import faiss
                from sentence_transformers import SentenceTransformer
                self.model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')
                self.faiss = faiss
            except (ImportError, OSError, RuntimeError) as exc:
                raise RuntimeError('Embedding model unavailable; disable semantic mode or install/download dependencies.') from exc

    @staticmethod
    def normalized(s):
        return re.sub(r'\s+', ' ', re.sub(r'[^\w ]+', ' ', s.casefold())).strip()

    def check_and_add(self, sample):
        key = self.normalized(sample.instruction)
        if not key:
            return False, 'Empty normalized question'
        if key in (i['key'] for i in self.items):
            return False, 'Exact duplicate'
        # Transparent small-dataset lexical check when embeddings are not enabled.
        if self.model is None:
            if any(SequenceMatcher(None, key, i['key']).ratio() >= .94 for i in self.items):
                return False, 'Near duplicate (lexical)'
        else:
            import numpy as np
            vec = self.model.encode([sample.instruction], convert_to_numpy=True, normalize_embeddings=True).astype('float32')
            if self.index is not None and self.index.ntotal:
                dist, _ = self.index.search(vec, 1)
                if float(dist[0][0]) >= self.threshold:
                    return False, f'Semantic duplicate ({float(dist[0][0]):.3f})'
            if self.index is None:
                self.index = self.faiss.IndexFlatIP(vec.shape[1])
            self.index.add(vec)
        self.items.append({'key': key, 'text': sample.instruction})
        return True, 'Unique'
