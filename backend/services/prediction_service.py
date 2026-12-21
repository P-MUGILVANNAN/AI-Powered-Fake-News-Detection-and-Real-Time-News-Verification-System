"""
ML Prediction, Ensemble Majority Voting, and Multi-Algorithm Comparison Service.
Never fabricates probabilities, never trains per request, and works offline.
"""

import time
from typing import Optional
from bson import ObjectId

from database import get_db
from ml.model_registry import ModelRegistryManager
from ml.preprocess import analyze_nlp_features, preprocess_text
from services.assessment_service import build_assessment
from services.notification_service import create_notification
from services.verification_service import run_verification
from utils.security import sanitize_text, validate_optional_reference_url
from utils.serializers import serialize_doc, utc_now
from validators.common import assess_input_quality, validate_english_news_text

ALLOWED_ALGORITHMS = {
    "best",
    "ensemble",
    "logistic_regression",
    "naive_bayes",
    "passive_aggressive",
}
ALGO_DISPLAY_NAMES = {
    "ensemble": "Ensemble — Majority Voting",
    "logistic_regression": "Logistic Regression",
    "naive_bayes": "Multinomial Naive Bayes",
    "passive_aggressive": "Passive Aggressive Classifier",
}


DEFAULT_PROB_CONFIDENCE_THRESHOLD = 0.60
DEFAULT_MARGIN_CONFIDENCE_THRESHOLD = 0.50


def _evaluate_prediction_confidence(
    raw_label: int,
    probability: Optional[float],
    decision_margin: Optional[float],
    supports_probability: bool,
) -> dict:
    """
    Separate the model's raw predicted class from its confidence status.
    Never overwrites rawPrediction with 'Uncertain'.
    """
    raw_prediction = "Likely Real" if int(raw_label) == 1 else "Potentially Fake"

    if supports_probability and probability is not None:
        threshold = DEFAULT_PROB_CONFIDENCE_THRESHOLD
        if probability >= threshold:
            return {
                "rawPrediction": raw_prediction,
                "acceptedPrediction": raw_prediction,
                "confidenceStatus": "Accepted",
                "confidenceThreshold": threshold,
                "uncertaintyNote": None,
            }
        return {
            "rawPrediction": raw_prediction,
            "acceptedPrediction": "Uncertain",
            "confidenceStatus": "Low confidence",
            "confidenceThreshold": threshold,
            "uncertaintyNote": (
                f"Model predicted {raw_prediction} with {round(probability * 100, 1)}% probability, "
                f"below the {int(threshold * 100)}% confidence threshold."
            ),
        }

    if not supports_probability and decision_margin is not None:
        threshold = DEFAULT_MARGIN_CONFIDENCE_THRESHOLD
        if abs(decision_margin) >= threshold:
            return {
                "rawPrediction": raw_prediction,
                "acceptedPrediction": raw_prediction,
                "confidenceStatus": "Accepted",
                "confidenceThreshold": threshold,
                "uncertaintyNote": None,
            }
        return {
            "rawPrediction": raw_prediction,
            "acceptedPrediction": "Uncertain",
            "confidenceStatus": "Low confidence",
            "confidenceThreshold": threshold,
            "uncertaintyNote": (
                f"Model predicted {raw_prediction} with decision margin {abs(decision_margin):.3f}, "
                f"below the {threshold:.2f} margin threshold."
            ),
        }

    return {
        "rawPrediction": raw_prediction,
        "acceptedPrediction": raw_prediction,
        "confidenceStatus": "Accepted",
        "confidenceThreshold": DEFAULT_PROB_CONFIDENCE_THRESHOLD,
        "uncertaintyNote": None,
    }


def _extract_model_signals(pipeline, processed_text: str, top_k: int = 8) -> list[dict]:
    """
    Extract actual top TF-IDF feature contributions from the trained classifier:
    - Linear models (Logistic Regression, Passive Aggressive): coef_
    - Multinomial Naive Bayes: log-likelihood ratio (feature_log_prob_[1] - feature_log_prob_[0])
    """
    try:
        vectorizer = pipeline.named_steps.get("tfidf")
        clf = pipeline.named_steps.get("clf")
        if vectorizer is None or clf is None:
            return []
        vec = vectorizer.transform([processed_text])
        feature_names = vectorizer.get_feature_names_out()
        nonzero = vec.nonzero()[1]

        classes = list(getattr(clf, "classes_", [0, 1]))
        if hasattr(clf, "coef_"):
            weights = clf.coef_[0]
            if len(classes) == 2 and classes[0] == 1 and classes[1] == 0:
                weights = -weights
        elif hasattr(clf, "feature_log_prob_") and clf.feature_log_prob_.shape[0] >= 2:
            real_idx = classes.index(1) if 1 in classes else 1
            fake_idx = classes.index(0) if 0 in classes else 0
            weights = clf.feature_log_prob_[real_idx] - clf.feature_log_prob_[fake_idx]
        else:
            return []

        signals = []
        for idx in nonzero:
            contribution = float(vec[0, idx] * weights[idx])
            signals.append(
                {
                    "term": str(feature_names[idx]),
                    "direction": "real_signal" if contribution >= 0 else "fake_signal",
                    "impact": round(abs(contribution), 4),
                }
            )
        signals.sort(key=lambda x: x["impact"], reverse=True)
        return signals[:top_k]
    except Exception:
        return []


def _run_single_pipeline(
    pipeline,
    algo_key: str,
    supports_prob: bool,
    processed_text: str,
    version: str = "",
    vocab: Optional[set[str]] = None,
) -> dict:
    t0 = time.perf_counter()
    pred_class = int(pipeline.predict([processed_text])[0])
    prob_val: Optional[float] = None
    fake_prob: Optional[float] = None
    real_prob: Optional[float] = None
    decision_margin: Optional[float] = None

    clf = pipeline.named_steps.get("clf") if hasattr(pipeline, "named_steps") else None
    classes = list(getattr(clf, "classes_", [0, 1])) if clf is not None else [0, 1]

    if supports_prob and hasattr(pipeline, "predict_proba"):
        probs = pipeline.predict_proba([processed_text])[0]
        if 0 in classes and 1 in classes:
            fake_idx = classes.index(0)
            real_idx = classes.index(1)
            fake_prob = round(float(probs[fake_idx]), 4)
            real_prob = round(float(probs[real_idx]), 4)
        if pred_class in classes:
            prob_val = round(float(probs[classes.index(pred_class)]), 4)
    elif hasattr(pipeline, "decision_function"):
        try:
            raw_margin = float(pipeline.decision_function([processed_text])[0])
            # Positive margin must always correspond to Real (class 1)
            if len(classes) == 2 and classes[0] == 1 and classes[1] == 0:
                raw_margin = -raw_margin
            decision_margin = round(raw_margin, 4)
        except Exception:
            decision_margin = None

    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    conf = _evaluate_prediction_confidence(pred_class, prob_val, decision_margin, supports_prob)

    # Out-of-distribution / ultra-short input abstention gate
    tokens = [t for t in processed_text.split() if t]
    if len(tokens) < 8:
        conf["acceptedPrediction"] = "Uncertain"
        conf["confidenceStatus"] = "Low confidence"
        conf["uncertaintyNote"] = (
            f"Input has only {len(tokens)} meaningful tokens; short headlines cannot be "
            "reliably classified by statistical text models alone."
        )
    elif vocab:
        unique_tokens = set(tokens)
        coverage = len(unique_tokens & vocab) / max(1, len(unique_tokens))
        if coverage < 0.30:
            conf["acceptedPrediction"] = "Uncertain"
            conf["confidenceStatus"] = "Low confidence"
            conf["uncertaintyNote"] = (
                f"Low vocabulary overlap ({round(coverage * 100, 1)}%); input is outside "
                "the model's validated training distribution."
            )

    return {
        "algorithm": algo_key,
        "displayName": ALGO_DISPLAY_NAMES.get(algo_key, algo_key),
        "modelVersion": version or None,
        "rawPrediction": conf["rawPrediction"],
        "acceptedPrediction": conf["acceptedPrediction"],
        "predictedLabel": conf["acceptedPrediction"],
        "confidenceStatus": conf["confidenceStatus"],
        "confidenceThreshold": conf["confidenceThreshold"],
        "executionStatus": "Executed",
        "modelProbability": prob_val,
        "predictedClassProbability": prob_val,
        "fakeProbability": fake_prob,
        "realProbability": real_prob,
        "decisionMargin": decision_margin,
        "supportsProbability": supports_prob,
        "latencyMs": latency_ms,
        "uncertaintyNote": conf["uncertaintyNote"],
    }


def _compute_ensemble_result(
    comparison_results: list[dict],
    version: str = "",
    weights: Optional[dict[str, float]] = None,
) -> dict:
    """Compute validation-weighted (or majority) ensemble voting across executed models."""
    executed = [r for r in comparison_results if r.get("executionStatus", "Executed") == "Executed"]
    accepted_fake = sum(1 for r in executed if r.get("acceptedPrediction", r.get("predictedLabel")) == "Potentially Fake")
    accepted_real = sum(1 for r in executed if r.get("acceptedPrediction", r.get("predictedLabel")) == "Likely Real")
    raw_fake = sum(1 for r in executed if r.get("rawPrediction", r.get("predictedLabel")) == "Potentially Fake")
    raw_real = sum(1 for r in executed if r.get("rawPrediction", r.get("predictedLabel")) == "Likely Real")
    low_conf = sum(1 for r in executed if r.get("confidenceStatus") == "Low confidence")
    total_latency = round(sum(r.get("latencyMs", 0.0) for r in executed), 2)

    w_raw_real = sum(float((weights or {}).get(r.get("algorithm", ""), 1.0)) for r in executed if r.get("rawPrediction", r.get("predictedLabel")) == "Likely Real")
    w_raw_fake = sum(float((weights or {}).get(r.get("algorithm", ""), 1.0)) for r in executed if r.get("rawPrediction", r.get("predictedLabel")) == "Potentially Fake")

    if w_raw_real > w_raw_fake:
        raw_prediction = "Likely Real"
    elif w_raw_fake > w_raw_real:
        raw_prediction = "Potentially Fake"
    else:
        raw_prediction = "Uncertain"

    w_acc_real = sum(float((weights or {}).get(r.get("algorithm", ""), 1.0)) for r in executed if r.get("acceptedPrediction", r.get("predictedLabel")) == "Likely Real")
    w_acc_fake = sum(float((weights or {}).get(r.get("algorithm", ""), 1.0)) for r in executed if r.get("acceptedPrediction", r.get("predictedLabel")) == "Potentially Fake")
    total_w = sum(float((weights or {}).get(r.get("algorithm", ""), 1.0)) for r in executed) or 1.0

    min_reliable_votes = 2 if len(executed) >= 2 else 1

    if accepted_real >= min_reliable_votes and w_acc_real > w_acc_fake and (w_acc_real / total_w) >= 0.5:
        accepted_label = "Likely Real"
        conf_status = "Accepted"
        note = None
    elif accepted_fake >= min_reliable_votes and w_acc_fake > w_acc_real and (w_acc_fake / total_w) >= 0.5:
        accepted_label = "Potentially Fake"
        conf_status = "Accepted"
        note = None
    elif accepted_real > 0 and accepted_fake > 0:
        accepted_label = "Uncertain"
        conf_status = "Low confidence"
        note = (
            f"Conflicting accepted model predictions ({accepted_real} Likely Real vs {accepted_fake} Potentially Fake)."
        )
    else:
        accepted_label = "Uncertain"
        conf_status = "Low confidence"
        tendency_clause = f" Raw model tendency leans {raw_prediction}." if raw_prediction != "Uncertain" else ""
        note = (
            f"Insufficient confident predictions ({accepted_real} accepted Real, {accepted_fake} accepted Fake, "
            f"{low_conf} low-confidence).{tendency_clause}"
        )

    return {
        "algorithm": "ensemble",
        "displayName": ALGO_DISPLAY_NAMES["ensemble"],
        "modelVersion": version or None,
        "rawPrediction": raw_prediction,
        "acceptedPrediction": accepted_label,
        "predictedLabel": accepted_label,
        "confidenceStatus": conf_status,
        "confidenceThreshold": None,
        "executionStatus": "Executed" if executed else "Failed",
        "modelProbability": None,
        "predictedClassProbability": None,
        "fakeProbability": None,
        "realProbability": None,
        "decisionMargin": None,
        "supportsProbability": False,
        "latencyMs": total_latency,
        "uncertaintyNote": note,
    }


def analyze_news_article(
    user_id: ObjectId,
    registry: ModelRegistryManager,
    payload: dict,
) -> tuple[bool, dict | str, int]:
    """Run NLP preprocessing, ML classification/ensemble, comparison, and optional verification."""
    headline = sanitize_text(payload.get("headline", ""))
    article_text = sanitize_text(payload.get("articleText", ""))
    source_url = sanitize_text(payload.get("sourceUrl", ""))
    source_name = sanitize_text(payload.get("sourceName", ""))
    publication_date = sanitize_text(payload.get("publicationDate", ""))
    algorithm = (payload.get("algorithm") or "best").strip()
    enable_verification = bool(payload.get("enableVerification", False))
    include_comparison = bool(payload.get("includeComparison", True))

    if algorithm not in ALLOWED_ALGORITHMS:
        return False, "Unsupported algorithm selection.", 400

    valid_url, url_err = validate_optional_reference_url(source_url)
    if not valid_url:
        return False, url_err, 400

    combined_raw = f"{headline} {article_text}".strip()
    valid_text, text_err = validate_english_news_text(combined_raw, min_chars=15, max_chars=50000)
    if not valid_text:
        return False, text_err, 400

    processed_text = preprocess_text(combined_raw)
    if len(processed_text.split()) < 3:
        return False, "Article contains insufficient meaningful tokens after preprocessing.", 400

    t_start = time.perf_counter()
    try:
        pipeline, resolved_algo, resolved_version, supports_prob = registry.get_pipeline(algorithm)
    except RuntimeError as exc:
        return False, str(exc), 503

    # Vocabulary coverage check
    vocab = None
    try:
        tfidf_step = pipeline.named_steps.get("tfidf")
        if tfidf_step is not None and hasattr(tfidf_step, "vocabulary_"):
            vocab = set(tfidf_step.vocabulary_.keys())
    except Exception:
        vocab = None

    input_quality_warnings = assess_input_quality(combined_raw, processed_text, vocabulary=vocab)

    comparison_results = []
    if include_comparison or algorithm == "ensemble":
        for c_algo, c_pipe, c_prob, c_name in registry.get_all_loaded_for_comparison(resolved_version):
            try:
                comparison_results.append(
                    _run_single_pipeline(
                        c_pipe, c_algo, c_prob, processed_text, version=resolved_version, vocab=vocab
                    )
                )
            except Exception:
                comparison_results.append(
                    {
                        "algorithm": c_algo,
                        "displayName": ALGO_DISPLAY_NAMES.get(c_algo, c_name),
                        "modelVersion": resolved_version or None,
                        "rawPrediction": "Failed",
                        "acceptedPrediction": "Failed",
                        "predictedLabel": "Failed",
                        "confidenceStatus": "Failed",
                        "confidenceThreshold": None,
                        "executionStatus": "Failed",
                        "modelProbability": None,
                        "predictedClassProbability": None,
                        "fakeProbability": None,
                        "realProbability": None,
                        "decisionMargin": None,
                        "supportsProbability": c_prob,
                        "latencyMs": 0.0,
                        "uncertaintyNote": "Model execution failed for this input.",
                    }
                )

    if algorithm == "ensemble":
        ens_weights = (
            (registry.registry.get("versions") or {})
            .get(resolved_version, {})
            .get("ensembleMetrics", {})
            .get("weights")
        )
        primary_result = _compute_ensemble_result(
            comparison_results, version=resolved_version, weights=ens_weights
        )
        resolved_algo = "ensemble"
    else:
        primary_result = _run_single_pipeline(
            pipeline, resolved_algo, supports_prob, processed_text, version=resolved_version, vocab=vocab
        )

    nlp_insights = analyze_nlp_features(combined_raw, processed_text)
    nlp_insights["modelFeatureSignals"] = _extract_model_signals(pipeline, processed_text)

    db = get_db()
    verification_doc = None
    verification_status = "Not Requested"
    verification_oid = None

    if enable_verification:
        verification_doc = run_verification(
            user_id=user_id,
            headline=headline,
            article_text=article_text,
            prediction_id=None,
        )
        verification_status = verification_doc.get("status", "Insufficient Evidence")
        verification_oid = ObjectId(verification_doc["id"])

    processing_ms = round((time.perf_counter() - t_start) * 1000.0, 2)

    assessment = build_assessment(
        primary_result=primary_result,
        comparison_results=comparison_results,
        verification_doc=verification_doc,
        verification_status=verification_status,
        enable_verification=enable_verification,
        include_comparison=include_comparison or (algorithm == "ensemble"),
        selected_algorithm=algorithm,
        input_quality_warnings=input_quality_warnings,
    )

    pred_doc = {
        "userId": user_id,
        "headline": headline or (article_text[:120] + ("..." if len(article_text) > 120 else "")),
        "articleText": article_text,
        "sourceUrl": source_url or None,
        "sourceName": source_name or None,
        "publicationDate": publication_date or None,
        "predictedLabel": primary_result["predictedLabel"],
        "modelProbability": primary_result["modelProbability"],
        "fakeProbability": primary_result["fakeProbability"],
        "realProbability": primary_result["realProbability"],
        "decisionMargin": primary_result["decisionMargin"],
        "supportsProbability": primary_result["supportsProbability"],
        "uncertaintyNote": primary_result["uncertaintyNote"],
        "algorithm": resolved_algo,
        "selectedAlgorithm": algorithm,
        "modelVersion": resolved_version,
        "includeComparison": include_comparison,
        "enableVerification": enable_verification,
        "inputCharCount": len(combined_raw),
        "inputWordCount": len(combined_raw.split()),
        "inputQualityWarnings": input_quality_warnings,
        "processingTimeMs": processing_ms,
        "nlpInsights": nlp_insights,
        "comparisonResults": comparison_results,
        "verificationStatus": verification_status,
        "verificationId": verification_oid,
        "assessment": assessment,
        "createdAt": utc_now(),
    }

    insert_res = db.predictions.insert_one(pred_doc)
    pred_id = insert_res.inserted_id
    pred_doc["_id"] = pred_id

    if verification_oid is not None:
        db.verifications.update_one(
            {"_id": verification_oid},
            {"$set": {"predictionId": pred_id}},
        )
        if verification_status == "Verification Service Unavailable":
            create_notification(
                user_id,
                "verification_unavailable",
                "Verification Service Unavailable",
                "External fact-check and RSS sources could not be reached for your recent analysis.",
            )

    create_notification(
        user_id,
        "analysis_completed",
        "News Analysis Completed",
        f"Analysis finished: {assessment['overallAssessment']}.",
    )

    serialized = serialize_doc(pred_doc)
    serialized["verification"] = verification_doc
    return True, serialized, 201


def compare_only(registry: ModelRegistryManager, payload: dict) -> tuple[bool, dict | str, int]:
    """Compare all available algorithms on submitted news text without saving a full record."""
    headline = sanitize_text(payload.get("headline", ""))
    article_text = sanitize_text(payload.get("articleText", ""))
    combined_raw = f"{headline} {article_text}".strip()
    valid_text, text_err = validate_english_news_text(combined_raw, min_chars=15, max_chars=50000)
    if not valid_text:
        return False, text_err, 400

    processed_text = preprocess_text(combined_raw)
    models = registry.get_all_loaded_for_comparison()
    if not models:
        return False, "No trained ML models are currently available.", 503

    active_info = registry.get_active_info() or {}
    version = active_info.get("version", "")

    results = []
    for algo_key, pipe, supports_prob, _ in models:
        results.append(
            _run_single_pipeline(pipe, algo_key, supports_prob, processed_text, version=version)
        )

    labels = {r["predictedLabel"] for r in results}
    agreement = "Unanimous Agreement" if len(labels) == 1 else "Models Disagree"
    return True, {"results": results, "agreement": agreement}, 200
