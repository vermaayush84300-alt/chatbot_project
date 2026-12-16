import hashlib
import json
import math
import re
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.memory.models.memory_models import MemoryEmbedding, MemoryRecord

VECTOR_DIM = 128


def embed_text(text: str) -> list[float]:
    """Generate a deterministic L2-normalized local embedding vector (word + 3-gram hashing)."""
    vec = [0.0] * VECTOR_DIM
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    features = list(tokens)
    for tok in tokens:
        if len(tok) >= 3:
            for i in range(len(tok) - 2):
                features.append(tok[i : i + 3])
    for feat in features:
        h = int(hashlib.md5(feat.encode("utf-8")).hexdigest(), 16)
        idx = h % VECTOR_DIM
        sign = 1.0 if (h // VECTOR_DIM) % 2 == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [round(x / norm, 6) for x in vec]
    return vec


def cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    return max(0.0, min(1.0, sum(x * y for x, y in zip(a, b))))


def upsert_embedding(db: Session, memory_id: str, text: str) -> None:
    vec = embed_text(text)
    existing = db.get(MemoryEmbedding, memory_id)
    if existing:
        existing.vector_json = json.dumps(vec)
    else:
        db.add(MemoryEmbedding(memory_id=memory_id, adapter="local_ngram_cosine", vector_json=json.dumps(vec)))


def reindex_all_embeddings(db: Session) -> int:
    records = db.scalars(select(MemoryRecord).where(MemoryRecord.is_archived.is_(False))).all()
    for r in records:
        upsert_embedding(db, r.memory_id, f"{r.title} {r.content} {r.category}")
    db.commit()
    return len(records)
