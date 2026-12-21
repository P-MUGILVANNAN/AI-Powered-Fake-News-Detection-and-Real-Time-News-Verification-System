"""Model evaluation utilities for classification metrics and latency measurement."""

import time
from typing import Any
import numpy as np
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)


def _compute_calibration_and_thresholds(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    prob_matrix: np.ndarray,
    classes: np.ndarray,
) -> tuple[float | None, float | None, list[dict]]:
    """Compute Brier score, Expected Calibration Error, and threshold coverage/accuracy."""
    class_list = list(classes)
    if 1 not in class_list:
        return None, None, []
    pos_idx = class_list.index(1)
    prob_pos = prob_matrix[:, pos_idx]

    brier = round(float(brier_score_loss(y_true, prob_pos)), 4)

    # Expected Calibration Error (10 uniform bins)
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    total = max(1, len(y_true))
    for i in range(10):
        lo, hi = bins[i], bins[i + 1]
        mask = (prob_pos >= lo) & (prob_pos <= hi if i == 9 else prob_pos < hi)
        if np.any(mask):
            bin_acc = float(np.mean(y_true[mask] == 1))
            bin_conf = float(np.mean(prob_pos[mask]))
            ece += (np.sum(mask) / total) * abs(bin_acc - bin_conf)
    ece = round(float(ece), 4)

    pred_conf = np.max(prob_matrix, axis=1)
    threshold_results = []
    for thr in (0.55, 0.60, 0.65, 0.70):
        accepted_mask = pred_conf >= thr
        accepted_count = int(np.sum(accepted_mask))
        coverage = round(float(accepted_count / total), 4)
        abstention_rate = round(float(1.0 - coverage), 4)
        accepted_acc = (
            round(float(accuracy_score(y_true[accepted_mask], y_pred[accepted_mask])), 4)
            if accepted_count > 0
            else None
        )
        threshold_results.append(
            {
                "threshold": thr,
                "acceptedCount": accepted_count,
                "totalCount": int(total),
                "coverage": coverage,
                "abstentionRate": abstention_rate,
                "acceptedAccuracy": accepted_acc,
            }
        )
    return brier, ece, threshold_results


def evaluate_classifier(
    pipeline: Any,
    x_data: list[str],
    y_true: np.ndarray,
    split_name: str,
    supports_probability: bool,
) -> dict:
    """
    Evaluate a trained Scikit-learn pipeline on a specified dataset split.
    Returns genuine accuracy, precision, recall, F1, confusion matrix, ROC-AUC, and latency.
    """
    start = time.perf_counter()
    y_pred = pipeline.predict(x_data)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    avg_latency_ms = round(elapsed_ms / max(1, len(x_data)), 4)

    roc_auc = None
    brier_score = None
    ece = None
    threshold_analysis: list[dict] = []
    try:
        if supports_probability and hasattr(pipeline, "predict_proba"):
            prob_matrix = pipeline.predict_proba(x_data)
            classes = getattr(pipeline, "classes_", np.array([0, 1]))
            pos_idx = list(classes).index(1) if 1 in list(classes) else 1
            y_score = prob_matrix[:, pos_idx]
            roc_auc = round(float(roc_auc_score(y_true, y_score)), 4)
            brier_score, ece, threshold_analysis = _compute_calibration_and_thresholds(
                y_true, y_pred, prob_matrix, classes
            )
        elif hasattr(pipeline, "decision_function"):
            y_score = pipeline.decision_function(x_data)
            roc_auc = round(float(roc_auc_score(y_true, y_score)), 4)
    except Exception:
        roc_auc = None

    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    tn, fp, fn, tp = cm[0][0], cm[0][1], cm[1][0], cm[1][1]
    fpr = round(float(fp / max(1, fp + tn)), 4)
    fnr = round(float(fn / max(1, fn + tp)), 4)
    report = classification_report(
        y_true,
        y_pred,
        labels=[0, 1],
        target_names=["Fake", "Real"],
        output_dict=True,
        zero_division=0,
    )

    return {
        "split": split_name,
        "sampleCount": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balancedAccuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1Score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "macroF1Score": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "falsePositiveRate": fpr,
        "falseNegativeRate": fnr,
        "rocAuc": roc_auc,
        "brierScore": brier_score,
        "expectedCalibrationError": ece,
        "recommendedConfidenceThreshold": 0.60 if supports_probability else 0.50,
        "thresholdAnalysis": threshold_analysis,
        "confusionMatrix": {
            "labels": ["Fake (0)", "Real (1)"],
            "matrix": cm,
        },
        "classMetrics": {
            "fake": {
                "precision": round(float(report["Fake"]["precision"]), 4),
                "recall": round(float(report["Fake"]["recall"]), 4),
                "f1Score": round(float(report["Fake"]["f1-score"]), 4),
                "support": int(report["Fake"]["support"]),
            },
            "real": {
                "precision": round(float(report["Real"]["precision"]), 4),
                "recall": round(float(report["Real"]["recall"]), 4),
                "f1Score": round(float(report["Real"]["f1-score"]), 4),
                "support": int(report["Real"]["support"]),
            },
        },
        "avgPredictionLatencyMs": avg_latency_ms,
    }
