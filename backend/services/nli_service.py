"""
CPU-compatible Natural Language Inference (NLI) service using cross-encoder/nli-deberta-v3-small.
Loads once (lazy singleton), inspects model.config.id2label dynamically, and batches inference.
Premise = retrieved evidence passage; Hypothesis = user claim.
"""

import logging
import os
import threading
from typing import Optional

os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

logger = logging.getLogger(__name__)

DEFAULT_NLI_MODEL = "cross-encoder/nli-deberta-v3-small"
ENTAILMENT_THRESHOLD = 0.65
CONTRADICTION_THRESHOLD = 0.65

_LOCK = threading.Lock()
_NLI_STATE = {
    "attempted": False,
    "available": False,
    "model_name": DEFAULT_NLI_MODEL,
    "tokenizer": None,
    "model": None,
    "id2label": {},
    "error": None,
}


def _load_nli_model(local_files_only: bool = False) -> bool:
    """Load tokenizer and model once in a thread-safe manner."""
    with _LOCK:
        if _NLI_STATE["attempted"]:
            return _NLI_STATE["available"]
        _NLI_STATE["attempted"] = True
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForSequenceClassification, AutoTokenizer

            model_name = os.getenv("VERIFIAI_NLI_MODEL", DEFAULT_NLI_MODEL)
            _NLI_STATE["model_name"] = model_name
            try:
                tok = AutoTokenizer.from_pretrained(model_name, local_files_only=True)
                model = AutoModelForSequenceClassification.from_pretrained(
                    model_name, local_files_only=True
                )
            except Exception:
                if local_files_only:
                    raise
                tok = AutoTokenizer.from_pretrained(model_name, local_files_only=False)
                model = AutoModelForSequenceClassification.from_pretrained(
                    model_name, local_files_only=False
                )
            model.eval()
            raw_map = getattr(model.config, "id2label", {}) or {}
            normalized_map = {int(k): str(v).strip().lower() for k, v in raw_map.items()}
            _NLI_STATE["tokenizer"] = tok
            _NLI_STATE["model"] = model
            _NLI_STATE["id2label"] = normalized_map
            _NLI_STATE["available"] = True
            _NLI_STATE["error"] = None
            logger.info("Loaded NLI model %s with id2label=%s", model_name, normalized_map)
            return True
        except Exception as exc:
            _NLI_STATE["available"] = False
            _NLI_STATE["error"] = f"{exc.__class__.__name__}: {exc}"
            logger.warning("NLI model unavailable (%s); falling back to rule-based assessment.", _NLI_STATE["error"])
            return False


def get_nli_status() -> dict:
    """Return NLI model loading status without forcing a network download if unattempted."""
    return {
        "attempted": _NLI_STATE["attempted"],
        "available": _NLI_STATE["available"],
        "modelName": _NLI_STATE["model_name"],
        "id2label": {str(k): v for k, v in _NLI_STATE["id2label"].items()},
        "error": _NLI_STATE["error"],
    }


def evaluate_nli_batch(
    pairs: list[tuple[str, str]],
    allow_download: bool = True,
) -> list[dict]:
    """
    Evaluate a batch of (premise, hypothesis) pairs.
    Returns a list of dicts: {available, label, scores, meetsThreshold, reason}.
    """
    if not pairs:
        return []

    if not _NLI_STATE["attempted"]:
        _load_nli_model(local_files_only=not allow_download)

    if not _NLI_STATE["available"]:
        return [
            {
                "available": False,
                "label": None,
                "scores": {},
                "meetsThreshold": False,
                "reason": _NLI_STATE["error"] or "nli_unavailable",
            }
            for _ in pairs
        ]

    import torch

    tok = _NLI_STATE["tokenizer"]
    model = _NLI_STATE["model"]
    id2label = _NLI_STATE["id2label"]

    premises = [p[:900] for p, _ in pairs]
    hypotheses = [h[:300] for _, h in pairs]

    results: list[dict] = []
    try:
        with torch.no_grad():
            enc = tok(
                premises,
                hypotheses,
                padding=True,
                truncation=True,
                max_length=512,
                return_tensors="pt",
            )
            logits = model(**enc).logits
            probs_batch = torch.softmax(logits, dim=-1).tolist()

        for probs in probs_batch:
            scores = {id2label.get(i, f"label_{i}"): round(float(probs[i]), 4) for i in range(len(probs))}
            best_idx = max(range(len(probs)), key=lambda i: probs[i])
            raw_label = id2label.get(best_idx, "neutral")
            best_score = float(probs[best_idx])

            if raw_label == "entailment" and best_score >= ENTAILMENT_THRESHOLD:
                meets = True
                mapped = "entailment"
            elif raw_label == "contradiction" and best_score >= CONTRADICTION_THRESHOLD:
                meets = True
                mapped = "contradiction"
            else:
                meets = raw_label == "neutral"
                mapped = "neutral"

            results.append(
                {
                    "available": True,
                    "label": mapped,
                    "rawTopLabel": raw_label,
                    "scores": scores,
                    "meetsThreshold": meets,
                    "reason": "ok",
                }
            )
        return results
    except Exception as exc:
        logger.warning("NLI batch inference failed: %s", exc.__class__.__name__)
        return [
            {
                "available": False,
                "label": None,
                "scores": {},
                "meetsThreshold": False,
                "reason": exc.__class__.__name__,
            }
            for _ in pairs
        ]
