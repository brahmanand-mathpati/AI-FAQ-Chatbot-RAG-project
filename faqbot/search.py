"""Build and search the local index: FAISS vectors plus BM25 keywords, reordered by a small reranker."""

import json
import math
import os
import re
import shutil
import threading
from collections import Counter
from datetime import datetime, timezone

import faiss
import numpy as np
from loguru import logger

from . import config
from .documents import load_documents, to_chunks, to_dict

# Without these two lines a normal first start prints red errors about models that are not downloaded yet.
logger.disable("fastembed")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

_models: dict = {}
_lock = threading.Lock()
WORD = re.compile(r"[a-z0-9]+")
STOP = set(
    "a an and any are at be by can do does for from get have how i if in is it me much my of on or "
    "our the there to we what when where which who will with you your".split()
)


def _load(kind, name: str):
    """Use the copy on disk when there is one, so starting up does not need the internet."""
    options = {"cache_dir": str(config.MODEL_CACHE), "threads": config.SEARCH_THREADS}
    try:
        return kind(name, **options, local_files_only=True)
    except Exception:
        print(f"Downloading {name} (first run only)")
        return kind(name, **options)


def _embedder():
    with _lock:
        if "embed" not in _models:
            from fastembed import TextEmbedding
            _models["embed"] = _load(TextEmbedding, config.EMBED_MODEL)
        return _models["embed"]


def _reranker():
    with _lock:
        if "rerank" not in _models:
            from fastembed.rerank.cross_encoder import TextCrossEncoder
            _models["rerank"] = _load(TextCrossEncoder, config.RERANK_MODEL)
        return _models["rerank"]


def words(text: str) -> list[str]:
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w
            for w in WORD.findall(text.lower()) if w not in STOP]


def passage(chunk: dict) -> str:
    return f"{chunk['title']}. {chunk['heading']}. {chunk['text']}"


def build_index() -> dict:
    """Read every file in documents/ and replace the index in one step."""
    docs, problems = load_documents(config.DOCS_DIR)
    chunks = to_chunks(docs)
    if not chunks:
        raise ValueError("There are no readable documents to index.")
    # One passage at a time: groups need over 100 MB more memory, which small hosts do not have.
    vectors = np.array(list(_embedder().embed([passage(c) for c in chunks], batch_size=1)), dtype="float32")
    faiss.normalize_L2(vectors)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)

    staging = config.DATA_DIR / "index-new"
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    # serialize_index + write_bytes because faiss.write_index fails on non-ASCII Windows paths.
    (staging / "vectors.faiss").write_bytes(faiss.serialize_index(index).tobytes())
    built = datetime.now(timezone.utc).isoformat(timespec="seconds")
    (staging / "index.json").write_text(json.dumps(
        {"built": built, "docs": [to_dict(d) for d in docs], "chunks": chunks},
        ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(config.INDEX_DIR, ignore_errors=True)
    staging.rename(config.INDEX_DIR)
    return {"documents": len(docs), "passages": len(chunks), "problems": problems, "built": built}


class Index:
    def __init__(self):
        data = json.loads((config.INDEX_DIR / "index.json").read_text(encoding="utf-8"))
        raw = (config.INDEX_DIR / "vectors.faiss").read_bytes()
        self.vectors = faiss.deserialize_index(np.frombuffer(raw, dtype="uint8"))
        self.built, self.docs, self.chunks = data["built"], data["docs"], data["chunks"]
        self.terms = [Counter(words(passage(c))) for c in self.chunks]
        self.lengths = [sum(t.values()) for t in self.terms]
        self.average = sum(self.lengths) / len(self.lengths)
        self.found_in = Counter(w for t in self.terms for w in t)

    def _keyword_ranking(self, query: str) -> list[int]:
        scores = []
        for i, terms in enumerate(self.terms):
            score = 0.0
            for word in set(words(query)):
                tf = terms.get(word, 0)
                if tf:
                    n = self.found_in[word]
                    idf = math.log(1 + (len(self.terms) - n + 0.5) / (n + 0.5))
                    score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * self.lengths[i] / self.average))
            scores.append(score)
        order = sorted(range(len(scores)), key=lambda i: -scores[i])
        return [i for i in order[:12] if scores[i] > 0]

    def search(self, query: str, k: int = config.TOP_K) -> list[dict]:
        vector = np.array(list(_embedder().query_embed(query)), dtype="float32")
        faiss.normalize_L2(vector)
        _, found = self.vectors.search(vector, min(12, len(self.chunks)))
        fused: Counter = Counter()
        for ranking in (list(found[0]), self._keyword_ranking(query)):
            for rank, i in enumerate(ranking):
                fused[int(i)] += 1 / (60 + rank)
        candidates = [i for i, _ in fused.most_common(12)]
        scores = list(_reranker().rerank(query, [passage(self.chunks[i]) for i in candidates]))
        ranked = sorted(zip(candidates, scores), key=lambda pair: -pair[1])[:k]
        return [{**self.chunks[i], "score": round(float(s), 3)} for i, s in ranked]


if __name__ == "__main__":
    result = build_index()
    print(f"Indexed {result['documents']} documents ({result['passages']} passages).")
    for problem in result["problems"]:
        print("  Skipped", problem)
