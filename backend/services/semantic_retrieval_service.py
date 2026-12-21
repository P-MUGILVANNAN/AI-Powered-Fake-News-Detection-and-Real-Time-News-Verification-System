"""
Semantic Evidence Retrieval service using sentence-transformers/all-MiniLM-L6-v2.
Computes dense embeddings and cosine similarity to rank retrieved passages.
Semantic similarity is strictly for retrieval/ranking, never for assigning Real/Fake truth labels.
"""

import logging
import os
import threading
from typing import Optional

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

_LOCK = threading.Lock()
_EMB_STATE = {
    "attempted": False,
    "available": False,
    "model_name": DEFAULT_EMBEDDING_MODEL,
    "tokenizer": None,
    "model": None,
    "error": None,
}


def _load_embedding_model(allow_download: bool = False) -> bool:
    with _LOCK:
        if _EMB_STATE["attempted"]:
            return _EMB_STATE["available"]
        _EMB_STATE["attempted"] = True
        try:
            import torch  # noqa: F401
            from transformers import AutoModel, AutoTokenizer

            model_name = os.getenv("VERIFIAI_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
            _EMB_STATE["model_name"] = model_name
            try:
                tok = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
                model = AutoModel.from_pretrained(model_name, local_files_only=True)
            except Exception:
                if not allow_download:
                    raise
                tok = AutoTokenizer.from_pretrained(model_name, local_files_only=False)
                model = AutoModel.from_pretrained(model_name, local_files_only=False)
            model.eval()
            _EMB_STATE["tokenizer"] = tok
            _EMB_STATE["model"] = model
            _EMB_STATE["available"] = True
            _EMB_STATE["error"] = None
            logger.info("Loaded semantic retrieval model %s", model_name)
            return True
        except Exception as exc:
            _EMB_STATE["available"] = False
            _EMB_STATE["error"] = f"{exc.__class__.__name__}: {exc}"
            logger.warning("Semantic retrieval model unavailable (%s); using TF-IDF ranking.", _EMB_STATE["error"])
            return False


def get_semantic_retrieval_status() -> dict:
    return {
        "attempted": _EMB_STATE["attempted"],
        "available": _EMB_STATE["available"],
        "modelName": _EMB_STATE["model_name"],
        "error": _EMB_STATE["error"],
    }


def compute_semantic_similarities(
    query: str,
    passages: list[str],
    allow_download: bool = False,
) -> Optional[list[float]]:
    """
    Compute cosine similarity between query and each passage using all-MiniLM-L6-v2.
    Returns None if the embedding model is unavailable so callers can fall back cleanly.
    """
    if not query or not passages:
        return []
    if not _EMB_STATE["attempted"]:
        _load_embedding_model(allow_download=allow_download)
    if not _EMB_STATE["available"]:
        return None

    import torch
    import torch.nn.functional as F

    tok = _EMB_STATE["tokenizer"]
    model = _EMB_STATE["model"]
    texts = [query[:400]] + [p[:600] for p in passages]

    try:
        with torch.no_grad():
            enc = tok(texts, padding=True, truncation=True, max_length=256, return_tensors="pt")
            out = model(**enc)
            mask = enc["attention_mask"].unsqueeze(-1).expand(out.last_hidden_state.size()).float()
            pooled = torch.sum(out.last_hidden_state * mask, 1) / torch.clamp(mask.sum(1), min=1e-9)
            normed = F.normalize(pooled, p=2, dim=1)
            q_vec = normed[0:1]
            p_vecs = normed[1:]
            sims = torch.mm(q_vec, p_vecs.transpose(0, 1)).squeeze(0).tolist()
            if isinstance(sims, float):
                sims = [sims]
            return [max(0.0, min(1.0, float(s))) for s in sims]
    except Exception as exc:
        logger.warning("Semantic similarity computation failed: %s", exc.__class__.__name__)
        return None
