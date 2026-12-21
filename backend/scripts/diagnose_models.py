"""
Standalone diagnostic script for VerifiAI ML models (runs without React frontend).
Inspects loaded model artifacts, vocabulary coverage, class mappings, raw/mapped predictions,
probabilities, decision margins, top TF-IDF feature signals, and ensemble votes.

Usage:
    cd backend
    .\\venv\\Scripts\\python.exe -m scripts.diagnose_models
"""

import hashlib
import json
import sys
from pathlib import Path

import joblib
import sklearn

from config import Config
from ml.model_registry import ModelRegistryManager
from ml.preprocess import preprocess_text
from services.prediction_service import (
    _compute_ensemble_result,
    _extract_model_signals,
    _run_single_pipeline,
)

TEST_CASES = [
    {
        "name": "Mars Orbiter Mission (headline only)",
        "expected": "Real",
        "category": "Science/Space",
        "headline": "India Successfully Launches Mars Orbiter Mission",
        "articleText": "",
    },
    {
        "name": "Mars Orbiter Mission (headline + short body)",
        "expected": "Real",
        "category": "Science/Space",
        "headline": "India Successfully Launches Mars Orbiter Mission",
        "articleText": (
            "The Indian Space Research Organisation launched the Mars Orbiter Mission, "
            "also known as Mangalyaan, from Sriharikota on November 5, 2013 aboard a PSLV rocket."
        ),
    },
    {
        "name": "Chandrayaan-2 launch",
        "expected": "Real",
        "category": "Science/Space",
        "headline": "ISRO successfully launches Chandrayaan-2 lunar mission",
        "articleText": (
            "India's space agency ISRO launched the Chandrayaan-2 spacecraft aboard a GSLV Mk-III rocket "
            "from the Satish Dhawan Space Centre in Sriharikota."
        ),
    },
    {
        "name": "Chandrayaan-3 Moon landing",
        "expected": "Real",
        "category": "Science/Space",
        "headline": "India's Chandrayaan-3 makes historic landing near Moon's south pole",
        "articleText": (
            "ISRO's Chandrayaan-3 Vikram lander touched down safely on the lunar south pole region "
            "on August 23, 2023, making India the fourth country to achieve a soft lunar landing."
        ),
    },
    {
        "name": "Aditya-L1 solar mission",
        "expected": "Real",
        "category": "Science/Space",
        "headline": "ISRO launches Aditya-L1 mission to study the Sun",
        "articleText": (
            "The Indian Space Research Organisation launched the Aditya-L1 solar observatory "
            "toward the Sun-Earth Lagrange point L1 to study solar wind and coronal mass ejections."
        ),
    },
    {
        "name": "SpaDeX satellite docking",
        "expected": "Real",
        "category": "Science/Space",
        "headline": "India achieves historic SpaDeX satellite docking in space",
        "articleText": (
            "ISRO completed the Space Docking Experiment (SpaDeX) autonomous rendezvous and docking "
            "between two small satellites in low Earth orbit."
        ),
    },
    {
        "name": "India ICC Champions Trophy 2025",
        "expected": "Real",
        "category": "Sports",
        "headline": "India wins ICC Champions Trophy 2025 final against New Zealand",
        "articleText": (
            "India defeated New Zealand in the ICC Champions Trophy 2025 final in Dubai to clinch "
            "the tournament title."
        ),
    },
    {
        "name": "Control Real - Science/Tech",
        "expected": "Real",
        "category": "Technology",
        "headline": "Microsoft announces new quarterly cloud revenue growth",
        "articleText": (
            "Microsoft Corp reported higher-than-expected quarterly revenue on Tuesday, driven by "
            "strong demand for its Azure cloud computing services and enterprise software."
        ),
    },
    {
        "name": "Control Fake - Sensationalist",
        "expected": "Fake",
        "category": "Science/Hoax",
        "headline": "NASA scientists admit Earth will go completely dark for 15 days in November",
        "articleText": (
            "BREAKING: Secret leaked NASA documents prove the sun will shut down for 15 days! "
            "Share this before the mainstream media deletes it!"
        ),
    },
]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def inspect_loaded_models(registry: ModelRegistryManager) -> None:
    print("=" * 80)
    print("1. LOADED MODEL ARTIFACT INSPECTION")
    print("=" * 80)
    print(f"Registry path: {registry.registry_path.resolve()}")
    print(f"Runtime scikit-learn version: {sklearn.__version__}")
    active_v = registry.registry.get("activeVersion")
    active_algo = registry.registry.get("activeAlgorithm")
    print(f"Active version: {active_v} | Active algorithm: {active_algo}")

    if not registry.is_available():
        print("ERROR: No models loaded!")
        return

    v_meta = (registry.registry.get("versions") or {}).get(active_v, {})
    print(f"Dataset version: {v_meta.get('datasetVersion')} | Trained at: {v_meta.get('trainedAt')}")
    ds_meta = v_meta.get("dataset") or {}
    if ds_meta:
        split_info = ds_meta.get("splitInformation") or {}
        print(
            f"Training samples: {split_info.get('trainSize')} | "
            f"Val: {split_info.get('validationSize')} | Test: {split_info.get('testSize')}"
        )

    for algo_key, pipe, supports_prob, display_name in registry.get_all_loaded_for_comparison(active_v):
        m_info = (v_meta.get("models") or {}).get(algo_key, {})
        art_path = (registry.model_dir / m_info.get("artifactPath", "")).resolve()
        tfidf = pipe.named_steps.get("tfidf")
        clf = pipe.named_steps.get("clf")
        vocab_size = len(getattr(tfidf, "vocabulary_", {}) or {})
        classes = getattr(clf, "classes_", None)
        n_features = getattr(clf, "n_features_in_", None)
        intercept = getattr(clf, "intercept_", None)
        print(f"\n--- {display_name} ({algo_key}) ---")
        print(f"  Path: {art_path}")
        print(f"  SHA-256: {_sha256(art_path) if art_path.exists() else 'missing'}")
        print(f"  supportsProbability: {supports_prob} | classes_: {classes}")
        print(f"  Vectorizer vocab size: {vocab_size} | Classifier n_features_in_: {n_features}")
        if intercept is not None:
            print(f"  Classifier intercept_: {intercept}")


def run_diagnostics(registry: ModelRegistryManager) -> None:
    print("\n" + "=" * 80)
    print("2. STANDALONE PREDICTION DIAGNOSTICS")
    print("=" * 80)
    active_v = registry.registry.get("activeVersion", "")
    models = registry.get_all_loaded_for_comparison(active_v)
    if not models:
        print("No models loaded.")
        return

    # Use first model's vectorizer for vocab coverage stats
    first_tfidf = models[0][1].named_steps.get("tfidf")
    vocab = getattr(first_tfidf, "vocabulary_", {}) or {}

    real_total = 0
    real_flagged_fake = 0

    for idx, tc in enumerate(TEST_CASES, 1):
        combined = f"{tc['headline']} {tc['articleText']}".strip()
        proc = preprocess_text(combined)
        tokens = proc.split()
        recognized = [t for t in tokens if t in vocab]
        oov_ratio = 1.0 - (len(recognized) / len(tokens)) if tokens else 1.0

        print(f"\n[{idx}] {tc['name']} (Expected: {tc['expected']} | Category: {tc['category']})")
        print(f"  Original: {combined[:160]}{'...' if len(combined) > 160 else ''}")
        print(f"  Preprocessed ({len(tokens)} tokens): {proc[:140]}{'...' if len(proc) > 140 else ''}")
        print(f"  Recognized vocab terms: {len(recognized)}/{len(tokens)} | OOV ratio: {oov_ratio:.2%}")

        comp_results = []
        for algo_key, pipe, supports_prob, _ in models:
            res = _run_single_pipeline(pipe, algo_key, supports_prob, proc, version=active_v)
            comp_results.append(res)
            clf = pipe.named_steps.get("clf")
            classes = list(getattr(clf, "classes_", []))
            raw_cls = int(pipe.predict([proc])[0])
            print(
                f"    - {algo_key:20s} | classes_={classes} | raw_cls={raw_cls} "
                f"| rawPred={res['rawPrediction']:16s} | accepted={res['acceptedPrediction']:16s} "
                f"| fakeP={res['fakeProbability']} realP={res['realProbability']} margin={res['decisionMargin']}"
            )
            signals = _extract_model_signals(pipe, proc, top_k=5)
            if signals:
                sig_str = ", ".join(f"{s['term']}({s['direction'][0].upper()}:{s['impact']})" for s in signals)
                print(f"      Top signals: {sig_str}")

        ens = _compute_ensemble_result(comp_results, version=active_v)
        print(
            f"  => Ensemble: raw={ens['rawPrediction']} | accepted={ens['acceptedPrediction']} "
            f"| note={ens['uncertaintyNote']}"
        )

        if tc["expected"] == "Real":
            real_total += 1
            if ens["rawPrediction"] == "Potentially Fake" or ens["acceptedPrediction"] == "Potentially Fake":
                real_flagged_fake += 1

    print("\n" + "=" * 80)
    print(f"SUMMARY: Genuine test cases flagged as Fake (raw or accepted): {real_flagged_fake}/{real_total}")
    print("=" * 80)


if __name__ == "__main__":
    mgr = ModelRegistryManager(Config.MODEL_DIR)
    inspect_loaded_models(mgr)
    run_diagnostics(mgr)
