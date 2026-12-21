"""
Controlled CLI training script for VerifiAI.
Trains Logistic Regression, Multinomial Naive Bayes, and Passive Aggressive Classifier,
evaluates each model plus Ensemble (Majority Voting) on validation and test splits,
selects the best individual model by validation Macro F1, and persists complete
Scikit-learn pipelines locally via Joblib.

Usage:
    python -m ml.train_model
"""

import argparse
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
try:
    from sklearn.linear_model import PassiveAggressiveClassifier
except ImportError:
    PassiveAggressiveClassifier = None
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline

from config import Config
from database import init_db
from ml.dataset_loader import DatasetMissingError, _TOPIC_KEYWORDS, load_and_prepare_dataset
from ml.evaluate_model import evaluate_classifier


def compute_file_sha256(path: Path) -> str:
    """Return SHA-256 hex digest of a saved model file."""
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def build_pipelines(
    lr_c: float = 1.5,
    nb_alpha: float = 0.5,
    pa_c: float = 0.5,
) -> dict[str, dict]:
    """Define the three supervised NLP classification pipelines with balanced regularization."""
    tfidf_params = {
        "ngram_range": (1, 2),
        "max_features": 40000,
        "min_df": 2,
        "max_df": 0.95,
        "sublinear_tf": True,
        "norm": "l2",
    }
    return {
        "logistic_regression": {
            "displayName": "Logistic Regression",
            "supportsProbability": True,
            "confidenceThreshold": 0.60,
            "config": {
                "C": lr_c,
                "class_weight": "balanced",
                "max_iter": 1000,
                "random_state": 42,
                "tfidf": tfidf_params,
            },
            "pipeline": Pipeline(
                [
                    ("tfidf", TfidfVectorizer(**tfidf_params)),
                    (
                        "clf",
                        LogisticRegression(
                            C=lr_c,
                            class_weight="balanced",
                            max_iter=1000,
                            random_state=42,
                        ),
                    ),
                ]
            ),
        },
        "naive_bayes": {
            "displayName": "Multinomial Naive Bayes",
            "supportsProbability": True,
            "confidenceThreshold": 0.60,
            "config": {"alpha": nb_alpha, "fit_prior": True, "tfidf": tfidf_params},
            "pipeline": Pipeline(
                [
                    ("tfidf", TfidfVectorizer(**tfidf_params)),
                    ("clf", MultinomialNB(alpha=nb_alpha, fit_prior=True)),
                ]
            ),
        },
        "passive_aggressive": {
            "displayName": "Passive Aggressive Classifier",
            "supportsProbability": False,
            "confidenceThreshold": 0.50,
            "config": {
                "C": pa_c,
                "class_weight": "balanced",
                "max_iter": 1000,
                "random_state": 42,
                "tfidf": tfidf_params,
            },
            "pipeline": Pipeline(
                [
                    ("tfidf", TfidfVectorizer(**tfidf_params)),
                    (
                        "clf",
                        PassiveAggressiveClassifier(
                            C=pa_c, class_weight="balanced", max_iter=1000, random_state=42
                        )
                        if PassiveAggressiveClassifier is not None
                        else SGDClassifier(
                            loss="hinge",
                            penalty=None,
                            learning_rate="pa1",
                            eta0=pa_c,
                            class_weight="balanced",
                            max_iter=1000,
                            random_state=42,
                        ),
                    ),
                ]
            ),
        },
    }


def _tune_hyperparameters_on_validation(splits: dict) -> dict[str, float]:
    """Lightweight validation-set hyperparameter selection (never touches test set)."""
    print("[VerifiAI ML] Running lightweight validation hyperparameter tuning...")
    best_params = {"lr_c": 1.5, "nb_alpha": 0.5, "pa_c": 0.5}

    # Tune Logistic Regression C
    best_lr_f1 = -1.0
    for c_val in (0.5, 1.5, 3.0):
        pipe = build_pipelines(lr_c=c_val)["logistic_regression"]["pipeline"]
        pipe.fit(splits["X_train"], splits["y_train"])
        score = f1_score(splits["y_val"], pipe.predict(splits["X_val"]), average="macro")
        if score > best_lr_f1:
            best_lr_f1 = score
            best_params["lr_c"] = c_val

    # Tune Multinomial Naive Bayes alpha
    best_nb_f1 = -1.0
    for alpha_val in (0.1, 0.5, 1.0):
        pipe = build_pipelines(nb_alpha=alpha_val)["naive_bayes"]["pipeline"]
        pipe.fit(splits["X_train"], splits["y_train"])
        score = f1_score(splits["y_val"], pipe.predict(splits["X_val"]), average="macro")
        if score > best_nb_f1:
            best_nb_f1 = score
            best_params["nb_alpha"] = alpha_val

    # Tune Passive Aggressive C / eta0
    best_pa_f1 = -1.0
    for pa_val in (0.25, 0.5, 1.0):
        pipe = build_pipelines(pa_c=pa_val)["passive_aggressive"]["pipeline"]
        pipe.fit(splits["X_train"], splits["y_train"])
        score = f1_score(splits["y_val"], pipe.predict(splits["X_val"]), average="macro")
        if score > best_pa_f1:
            best_pa_f1 = score
            best_params["pa_c"] = pa_val

    print(
        f"[VerifiAI ML] Tuned params: LR C={best_params['lr_c']} (Val F1={best_lr_f1:.4f}), "
        f"NB alpha={best_params['nb_alpha']} (Val F1={best_nb_f1:.4f}), "
        f"PA C={best_params['pa_c']} (Val F1={best_pa_f1:.4f})"
    )
    return best_params


def _evaluate_ensemble_voting(
    trained_pipelines: dict[str, Pipeline],
    x_data: list[str],
    y_true: np.ndarray,
    split_name: str,
    weights: dict[str, float] | None = None,
) -> dict:
    """Evaluate hard majority or validation-weighted voting ensemble across the three trained classifiers."""
    t0 = time.perf_counter()
    algo_keys = list(trained_pipelines.keys())
    preds_matrix = np.column_stack([trained_pipelines[k].predict(x_data) for k in algo_keys])
    if weights:
        w_vec = np.array([float(weights.get(k, 1.0)) for k in algo_keys], dtype=float)
        w_sum = float(np.sum(w_vec)) or 1.0
        y_pred = ((preds_matrix @ w_vec) >= (0.5 * w_sum)).astype(int)
    else:
        y_pred = (np.sum(preds_matrix, axis=1) >= 2).astype(int)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    return {
        "split": split_name,
        "sampleCount": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balancedAccuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1Score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "macroF1Score": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "realRecall": round(float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
        "fakeRecall": round(float(recall_score(y_true, y_pred, pos_label=0, zero_division=0)), 4),
        "confusionMatrix": {"labels": ["Fake (0)", "Real (1)"], "matrix": cm},
        "avgPredictionLatencyMs": round(elapsed_ms / max(1, len(x_data)), 4),
    }


def _evaluate_per_category(
    pipeline: Pipeline,
    x_test: list[str],
    y_test: np.ndarray,
    raw_test: list[str],
) -> dict[str, dict]:
    """Evaluate classifier accuracy and recall across topic categories on the independent test set."""
    if not raw_test or len(raw_test) != len(x_test):
        return {}
    y_pred = pipeline.predict(x_test)
    raw_lower = [r.lower() for r in raw_test]
    results: dict[str, dict] = {}
    for topic, kws in _TOPIC_KEYWORDS.items():
        idxs = [i for i, txt in enumerate(raw_lower) if any(k in txt for k in kws)]
        if len(idxs) < 10:
            continue
        yt = y_test[idxs]
        yp = y_pred[idxs]
        results[topic] = {
            "sampleCount": int(len(idxs)),
            "accuracy": round(float(accuracy_score(yt, yp)), 4),
            "realRecall": round(float(recall_score(yt, yp, pos_label=1, zero_division=0)), 4),
            "fakeRecall": round(float(recall_score(yt, yp, pos_label=0, zero_division=0)), 4),
        }
    return results


def _next_version_name(model_dir: Path, requested_version: str | None = None) -> str:
    if requested_version:
        return requested_version
    existing = [
        p.name
        for p in model_dir.iterdir()
        if p.is_dir() and p.name.startswith("v") and p.name[1:].isdigit()
    ]
    if not existing:
        return "v1"
    max_num = max(int(v[1:]) for v in existing)
    return f"v{max_num + 1}"


def train_all_models(
    dataset_dir: str | Path,
    model_dir: str | Path,
    version: str | None = None,
    max_rows: int | None = None,
    sync_db: bool = True,
    dataset: str = "auto",
    tune: bool = False,
    activate: bool = True,
) -> dict:
    """Train, evaluate, save, and register all three ML models + Ensemble metrics."""
    model_root = Path(model_dir)
    model_root.mkdir(parents=True, exist_ok=True)
    version_name = _next_version_name(model_root, version)
    version_dir = model_root / version_name
    version_dir.mkdir(parents=True, exist_ok=True)

    print(f"[VerifiAI ML] Loading dataset ({dataset}) from {dataset_dir}...")
    splits, dataset_meta = load_and_prepare_dataset(
        dataset_dir, random_seed=42, max_rows=max_rows, dataset=dataset
    )
    print(
        f"[VerifiAI ML] Dataset '{dataset_meta['name']}' ready: {dataset_meta['totalRecords']} records "
        f"(Train={dataset_meta['splitInformation']['trainSize']}, "
        f"Val={dataset_meta['splitInformation']['validationSize']}, "
        f"Test={dataset_meta['splitInformation']['testSize']})"
    )

    if tune:
        tuned = _tune_hyperparameters_on_validation(splits)
        pipelines = build_pipelines(**tuned)
    else:
        pipelines = build_pipelines()
    trained_at = datetime.now(timezone.utc).isoformat()
    all_metrics = {}
    model_entries = {}
    trained_pipes = {}

    best_algo = None
    best_val_f1 = -1.0

    # Augment training set ONLY with training-split headlines so classifiers generalize
    # to both full-length articles and short headlines without leaking validation/test data.
    x_train_fit = list(splits["X_train"])
    y_train_fit = list(splits["y_train"])
    if splits.get("X_train_titles"):
        x_train_fit.extend(splits["X_train_titles"])
        y_train_fit.extend(splits["y_train_titles"])
    y_train_fit_arr = np.array(y_train_fit, dtype=int)

    for algo_key, spec in pipelines.items():
        print(f"[VerifiAI ML] Training {spec['displayName']} (samples={len(x_train_fit)})...")
        t0 = time.perf_counter()
        pipeline = spec["pipeline"]
        pipeline.fit(x_train_fit, y_train_fit_arr)
        train_duration = round(time.perf_counter() - t0, 3)
        trained_pipes[algo_key] = pipeline

        val_metrics = evaluate_classifier(
            pipeline,
            splits["X_val"],
            splits["y_val"],
            split_name="validation",
            supports_probability=spec["supportsProbability"],
        )
        test_metrics = evaluate_classifier(
            pipeline,
            splits["X_test"],
            splits["y_test"],
            split_name="test",
            supports_probability=spec["supportsProbability"],
        )
        title_val_metrics = None
        title_test_metrics = None
        if splits.get("X_val_titles"):
            title_val_metrics = evaluate_classifier(
                pipeline,
                splits["X_val_titles"],
                np.array(splits["y_val_titles"], dtype=int),
                split_name="validation_titles",
                supports_probability=spec["supportsProbability"],
            )
        if splits.get("X_test_titles"):
            title_test_metrics = evaluate_classifier(
                pipeline,
                splits["X_test_titles"],
                np.array(splits["y_test_titles"], dtype=int),
                split_name="test_titles",
                supports_probability=spec["supportsProbability"],
            )
        per_category = _evaluate_per_category(
            pipeline, splits["X_test"], splits["y_test"], splits.get("raw_test", [])
        )

        artifact_path = version_dir / f"{algo_key}.joblib"
        joblib.dump(pipeline, artifact_path, compress=3)
        checksum = compute_file_sha256(artifact_path)

        all_metrics[algo_key] = {
            "algorithm": algo_key,
            "displayName": spec["displayName"],
            "supportsProbability": spec["supportsProbability"],
            "trainingDurationSec": train_duration,
            "validation": val_metrics,
            "test": test_metrics,
            "validationTitles": title_val_metrics,
            "testTitles": title_test_metrics,
            "perCategoryTest": per_category,
        }

        combined_val_f1 = (
            0.5 * (val_metrics["macroF1Score"] + title_val_metrics["macroF1Score"])
            if title_val_metrics
            else val_metrics["macroF1Score"]
        )

        model_entries[algo_key] = {
            "modelName": spec["displayName"],
            "algorithm": algo_key,
            "version": version_name,
            "supportsProbability": spec["supportsProbability"],
            "confidenceThreshold": spec["confidenceThreshold"],
            "artifactPath": f"{version_name}/{algo_key}.joblib",
            "checksum": checksum,
            "config": spec["config"],
            "labelMapping": {"0": "Fake", "1": "Real"},
            "trainingDurationSec": train_duration,
            "validationCombinedMacroF1": round(combined_val_f1, 4),
        }

        if combined_val_f1 > best_val_f1:
            best_val_f1 = combined_val_f1
            best_algo = algo_key

        t_real_rec = title_test_metrics["classMetrics"]["real"]["recall"] if title_test_metrics else 0.0
        print(
            f"  -> Val Macro-F1: {val_metrics['macroF1Score']:.4f} | "
            f"Test Acc: {test_metrics['accuracy']:.4f} | "
            f"Test RealRec: {test_metrics['classMetrics']['real']['recall']:.4f} | "
            f"Title Test RealRec: {t_real_rec:.4f} | "
            f"Duration: {train_duration}s"
        )

    # Validation-based ensemble weights (using combined full + title validation Macro-F1)
    raw_weights = {
        k: max(0.1, float(model_entries[k]["validationCombinedMacroF1"]) ** 2)
        for k in trained_pipes
    }
    w_total = sum(raw_weights.values()) or 1.0
    ensemble_weights = {k: round(v / w_total, 4) for k, v in raw_weights.items()}

    ensemble_val_hard = _evaluate_ensemble_voting(
        trained_pipes, splits["X_val"], splits["y_val"], "validation_hard"
    )
    ensemble_val_weighted = _evaluate_ensemble_voting(
        trained_pipes, splits["X_val"], splits["y_val"], "validation", weights=ensemble_weights
    )
    ensemble_test_hard = _evaluate_ensemble_voting(
        trained_pipes, splits["X_test"], splits["y_test"], "test_hard"
    )
    ensemble_test_weighted = _evaluate_ensemble_voting(
        trained_pipes, splits["X_test"], splits["y_test"], "test", weights=ensemble_weights
    )
    ensemble_test_titles = (
        _evaluate_ensemble_voting(
            trained_pipes,
            splits["X_test_titles"],
            np.array(splits["y_test_titles"], dtype=int),
            "test_titles",
            weights=ensemble_weights,
        )
        if splits.get("X_test_titles")
        else None
    )
    ensemble_metrics = {
        "algorithm": "ensemble",
        "displayName": "Ensemble — Validation-Weighted Voting",
        "weights": ensemble_weights,
        "validation": ensemble_val_weighted,
        "test": ensemble_test_weighted,
        "validationHardVoting": ensemble_val_hard,
        "testHardVoting": ensemble_test_hard,
        "testTitles": ensemble_test_titles,
    }
    print(
        f"  -> Ensemble (Weighted {ensemble_weights}) Test Acc: {ensemble_test_weighted['accuracy']:.4f} "
        f"| RealRec: {ensemble_test_weighted['realRecall']:.4f} "
        f"| Title Test Acc: {ensemble_test_titles['accuracy'] if ensemble_test_titles else 0.0:.4f}"
    )

    metadata = {
        "version": version_name,
        "trainedAt": trained_at,
        "bestAlgorithm": best_algo,
        "selectionCriterion": "validation.macroF1Score",
        "labelMapping": {"0": "Fake", "1": "Real"},
        "dataset": dataset_meta,
        "ensembleMetrics": ensemble_metrics,
        "dependencies": {
            "python": sys.version.split()[0],
            "scikit_learn": sklearn.__version__,
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "joblib": joblib.__version__,
        },
        "models": model_entries,
    }

    with open(version_dir / "metrics.json", "w", encoding="utf-8") as f:
        json.dump(all_metrics, f, indent=2)
    with open(version_dir / "metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    registry_path = model_root / "registry.json"
    if registry_path.exists():
        with open(registry_path, "r", encoding="utf-8") as f:
            registry = json.load(f)
    else:
        registry = {"activeVersion": None, "activeAlgorithm": None, "versions": {}}

    if activate or not registry.get("activeVersion"):
        registry["activeVersion"] = version_name
        registry["activeAlgorithm"] = best_algo
    registry["versions"][version_name] = {
        "version": version_name,
        "trainedAt": trained_at,
        "bestAlgorithm": best_algo,
        "datasetName": dataset_meta["name"],
        "datasetVersion": dataset_meta["version"],
        "datasetChecksum": dataset_meta["checksum"],
        "dataset": dataset_meta,
        "labelMapping": {"0": "Fake", "1": "Real"},
        "models": model_entries,
        "metrics": all_metrics,
        "ensembleMetrics": ensemble_metrics,
    }

    with open(registry_path, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)

    if sync_db:
        try:
            db = init_db(Config.MONGO_URI, Config.MONGO_DB_NAME)
            now_dt = datetime.now(timezone.utc)
            db.dataset_metadata.update_one(
                {"version": dataset_meta["version"]},
                {"$set": {**dataset_meta, "createdAt": now_dt}},
                upsert=True,
            )
            db.model_registry.update_many({}, {"$set": {"isActive": False}})
            for algo_key, entry in model_entries.items():
                is_active = algo_key == best_algo
                db.model_registry.update_one(
                    {"version": version_name, "algorithm": algo_key},
                    {
                        "$set": {
                            "modelName": entry["modelName"],
                            "algorithm": algo_key,
                            "version": version_name,
                            "datasetVersion": dataset_meta["version"],
                            "metrics": all_metrics[algo_key],
                            "artifactReference": entry["artifactPath"],
                            "checksum": entry["checksum"],
                            "isActive": is_active,
                            "trainedAt": now_dt,
                            "activatedAt": now_dt if is_active else None,
                        }
                    },
                    upsert=True,
                )
            print("[VerifiAI ML] Synced model & dataset metadata to MongoDB.")
        except Exception as exc:
            print(f"[VerifiAI ML] Warning: MongoDB sync skipped ({exc.__class__.__name__}).")

    print(
        f"[VerifiAI ML] Completed! Active version={version_name}, "
        f"bestAlgorithm={best_algo} (Val Macro-F1={best_val_f1:.4f})"
    )
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train VerifiAI NLP classification models.")
    parser.add_argument("--version", default=None, help="Optional version tag (e.g. v7)")
    parser.add_argument("--dataset", default="auto", choices=["auto", "welfake", "isot"], help="Dataset source")
    parser.add_argument("--tune", action="store_true", help="Run validation hyperparameter tuning")
    parser.add_argument("--no-activate", action="store_true", help="Save candidate without activating")
    parser.add_argument("--activate-version", default=None, help="Activate or rollback to an existing version")
    parser.add_argument("--max-rows", type=int, default=None, help="Optional row cap for testing")
    parser.add_argument("--no-db", action="store_true", help="Skip MongoDB metadata sync")
    args = parser.parse_args()

    if args.activate_version:
        from ml.model_registry import ModelRegistryManager
        mgr = ModelRegistryManager(Config.MODEL_DIR)
        ok, msg = mgr.activate_version(args.activate_version)
        print(msg)
        sys.exit(0 if ok else 1)

    try:
        train_all_models(
            dataset_dir=Config.DATASET_DIR,
            model_dir=Config.MODEL_DIR,
            version=args.version,
            max_rows=args.max_rows,
            sync_db=not args.no_db,
            dataset=args.dataset,
            tune=args.tune,
            activate=not args.no_activate,
        )
    except DatasetMissingError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        sys.exit(1)
