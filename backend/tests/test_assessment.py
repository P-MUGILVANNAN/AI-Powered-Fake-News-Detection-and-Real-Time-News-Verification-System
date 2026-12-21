"""Tests for 5-status assessment logic, ensemble vote tracking, failure handling, and historical compatibility."""

from bson import ObjectId
from services.assessment_service import build_assessment, build_verification_only_assessment
from services.claim_service import generate_search_queries
from validators.common import assess_input_quality
from tests.conftest import auth_headers


def test_two_real_one_fake_majority_with_ensemble():
    lr = {"algorithm": "logistic_regression", "predictedLabel": "Likely Real", "executionStatus": "Executed", "modelProbability": 0.78, "supportsProbability": True}
    nb = {"algorithm": "naive_bayes", "predictedLabel": "Likely Real", "executionStatus": "Executed", "modelProbability": 0.72, "supportsProbability": True}
    pa = {"algorithm": "passive_aggressive", "predictedLabel": "Potentially Fake", "executionStatus": "Executed", "modelProbability": None, "decisionMargin": -0.35, "supportsProbability": False}
    ensemble = {"algorithm": "ensemble", "predictedLabel": "Likely Real", "executionStatus": "Executed", "supportsProbability": False}

    verif = {
        "status": "Related News Found",
        "factCheckResults": [],
        "relatedArticles": [{"title": f"Art {i}"} for i in range(8)],
    }

    res = build_assessment(
        primary_result=ensemble,
        comparison_results=[lr, nb, pa],
        verification_doc=verif,
        verification_status="Related News Found",
        enable_verification=True,
        include_comparison=True,
        selected_algorithm="ensemble",
    )

    assert res["overallAssessment"] == "Likely Real — Not Independently Verified"
    assert res["aiPredictionStatus"] == "Likely Real"
    assert res["evidenceVerificationStatus"] == "Related News Found"
    assert res["modelAgreement"]["summary"] == "2 of 3 models"
    assert "2 models met the confidence threshold for Real" in res["modelAgreement"]["voteSummarySentence"]
    # Ensemble must NOT trigger Passive Aggressive linear margin warning
    assert res["technicalWarnings"] == []


def test_one_real_one_fake_one_uncertain_unable_to_confirm():
    lr = {"algorithm": "logistic_regression", "predictedLabel": "Likely Real", "executionStatus": "Executed", "modelProbability": 0.65, "supportsProbability": True}
    nb = {"algorithm": "naive_bayes", "predictedLabel": "Uncertain", "executionStatus": "Executed", "modelProbability": 0.51, "supportsProbability": True}
    pa = {"algorithm": "passive_aggressive", "predictedLabel": "Potentially Fake", "executionStatus": "Executed", "supportsProbability": False}
    ensemble = {"algorithm": "ensemble", "predictedLabel": "Uncertain", "executionStatus": "Executed", "supportsProbability": False}

    res = build_assessment(
        primary_result=ensemble,
        comparison_results=[lr, nb, pa],
        verification_doc={"status": "Related News Found", "factCheckResults": [], "relatedArticles": [{"title": "A"}]},
        verification_status="Related News Found",
        enable_verification=True,
        include_comparison=True,
        selected_algorithm="ensemble",
    )

    assert res["overallAssessment"] == "Unable to Confirm"
    assert res["aiPredictionStatus"] == "Conflicting Predictions"
    assert "1 model met the confidence threshold for Real" in res["modelAgreement"]["voteSummarySentence"]
    assert "1 returned low-confidence predictions" in res["modelAgreement"]["voteSummarySentence"]


def test_partial_model_failure_excluded_from_denominator():
    lr = {"algorithm": "logistic_regression", "predictedLabel": "Likely Real", "executionStatus": "Executed", "modelProbability": 0.85, "supportsProbability": True}
    nb = {"algorithm": "naive_bayes", "predictedLabel": "Likely Real", "executionStatus": "Executed", "modelProbability": 0.81, "supportsProbability": True}
    pa = {"algorithm": "passive_aggressive", "predictedLabel": "Failed", "executionStatus": "Failed", "supportsProbability": False}

    res = build_assessment(
        primary_result=lr,
        comparison_results=[lr, nb, pa],
        verification_doc=None,
        verification_status="Not Requested",
        enable_verification=False,
        include_comparison=True,
        selected_algorithm="ensemble",
    )

    assert res["modelAgreement"]["executedCount"] == 2
    assert res["modelAgreement"]["failedCount"] == 1
    assert res["modelAgreement"]["summary"] == "2 of 2 models"
    assert res["overallAssessment"] == "Likely Real — Not Independently Verified"


def test_passive_aggressive_technical_warning_only_when_primary():
    pa = {"algorithm": "passive_aggressive", "predictedLabel": "Potentially Fake", "executionStatus": "Executed", "decisionMargin": -1.2, "supportsProbability": False}
    res = build_assessment(pa, [pa], None, "Not Requested", False, False, "passive_aggressive")
    assert res["overallAssessment"] == "Likely Fake — Not Independently Verified"
    assert len(res["technicalWarnings"]) == 1


def test_assessment_cases_supported_contradicted_unavailable():
    primary_fake = {"algorithm": "logistic_regression", "predictedLabel": "Potentially Fake", "executionStatus": "Executed", "supportsProbability": True, "modelProbability": 0.9}
    primary_real = {"algorithm": "logistic_regression", "predictedLabel": "Likely Real", "executionStatus": "Executed", "supportsProbability": True, "modelProbability": 0.9}

    a = build_assessment(primary_fake, [primary_fake], {"factCheckResults": [{"rating": "False"}], "relatedArticles": []}, "Contradictory Fact-Check Evidence Found", True, False)
    assert a["overallAssessment"] == "Contradicted by Evidence"

    b = build_assessment(primary_real, [primary_real], {"factCheckResults": [{"rating": "True"}], "relatedArticles": []}, "Supporting Fact-Check Evidence Found", True, False)
    assert b["overallAssessment"] == "Supported by Evidence"

    h = build_assessment(primary_real, [primary_real], None, "Verification Service Unavailable", True, False)
    assert h["evidenceVerificationStatus"] == "Verification Unavailable"
    assert h["overallAssessment"] == "Likely Real — Not Independently Verified"

    j = build_assessment(None, [], None, "Insufficient Evidence", True, True)
    assert j["overallAssessment"] == "Unable to Confirm"


def test_claim_extraction_and_input_quality():
    queries = generate_search_queries(
        headline="ISRO did not delay Chandrayaan-3 launch in August 2023"
    )
    assert len(queries) >= 2
    assert any("not" in q.lower() for q in queries)

    warnings = assess_input_quality("Short news text.", "short news text", vocabulary={"senate", "bill"})
    assert any("limited text" in w.lower() for w in warnings)
    assert any("training vocabulary" in w.lower() for w in warnings)


def test_ensemble_prediction_endpoint(client):
    headers = auth_headers(client, "user@test.local", "UserPass123")
    res = client.post(
        "/api/v1/predictions/analyze",
        headers=headers,
        json={
            "headline": "Senate committee approves annual budget bill",
            "articleText": "Lawmakers voted in Washington on Tuesday to pass the bipartisan infrastructure measure.",
            "algorithm": "ensemble",
            "enableVerification": False,
            "includeComparison": True,
        },
    )
    assert res.status_code == 201
    data = res.json()["data"]
    assert data["algorithm"] == "ensemble"
    assert data["assessment"]["technicalWarnings"] == []
    assert len(data["comparisonResults"]) == 3


def test_verification_only_assessment_never_fabricates_ml():
    res = build_verification_only_assessment(
        {"status": "Related News Found", "factCheckResults": [], "relatedArticles": [{"title": "x"}]}
    )
    assert res["evidenceVerificationStatus"] == "Related News Found"
    assert res["conclusion"] == "Unable to Confirm"
    assert "aiPredictionStatus" not in res


def test_historical_prediction_backward_compatibility(client, app_and_db):
    _, db = app_and_db
    headers = auth_headers(client, "user@test.local", "UserPass123")
    user_doc = db.users.find_one({"email": "user@test.local"})

    legacy_id = ObjectId()
    db.predictions.insert_one(
        {
            "_id": legacy_id,
            "userId": user_doc["_id"],
            "headline": "Legacy historical headline",
            "articleText": "Historical article text stored before upgrade.",
            "predictedLabel": "Likely Real",
            "modelProbability": 0.85,
            "algorithm": "logistic_regression",
            "modelVersion": "v1",
            "processingTimeMs": 10.0,
            "verificationStatus": "Not Requested",
        }
    )

    res = client.get(f"/api/v1/predictions/{legacy_id}", headers=headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["assessment"]["overallAssessment"] == "Likely Real — Not Independently Verified"


def test_one_accepted_real_two_low_confidence_not_conflicting():
    lr = {
        "algorithm": "logistic_regression",
        "rawPrediction": "Likely Real",
        "acceptedPrediction": "Uncertain",
        "predictedLabel": "Uncertain",
        "confidenceStatus": "Low confidence",
        "confidenceThreshold": 0.60,
        "executionStatus": "Executed",
        "modelProbability": 0.597,
        "supportsProbability": True,
    }
    nb = {
        "algorithm": "naive_bayes",
        "rawPrediction": "Likely Real",
        "acceptedPrediction": "Likely Real",
        "predictedLabel": "Likely Real",
        "confidenceStatus": "Accepted",
        "confidenceThreshold": 0.60,
        "executionStatus": "Executed",
        "modelProbability": 0.66,
        "supportsProbability": True,
    }
    pa = {
        "algorithm": "passive_aggressive",
        "rawPrediction": "Likely Real",
        "acceptedPrediction": "Uncertain",
        "predictedLabel": "Uncertain",
        "confidenceStatus": "Low confidence",
        "confidenceThreshold": 0.50,
        "executionStatus": "Executed",
        "decisionMargin": 0.12,
        "supportsProbability": False,
    }
    ensemble = {
        "algorithm": "ensemble",
        "rawPrediction": "Likely Real",
        "acceptedPrediction": "Uncertain",
        "predictedLabel": "Uncertain",
        "confidenceStatus": "Low confidence",
        "executionStatus": "Executed",
        "supportsProbability": False,
    }

    res = build_assessment(
        primary_result=ensemble,
        comparison_results=[lr, nb, pa],
        verification_doc={"status": "Related News Found", "factCheckResults": [], "relatedArticles": [{"title": "X"}]},
        verification_status="Related News Found",
        enable_verification=True,
        include_comparison=True,
        selected_algorithm="ensemble",
    )
    assert res["aiPredictionStatus"] == "Insufficient confident predictions"
    assert res["modelAgreement"]["predictionTendency"] == "Likely Real"
    assert res["modelAgreement"]["overallConfidenceStatus"] == "Low"
    assert res["modelAgreement"]["acceptedRealCount"] == 1
    assert res["modelAgreement"]["acceptedFakeCount"] == 0
    assert res["modelAgreement"]["lowConfidenceCount"] == 2
    assert res["modelAgreement"]["rawRealCount"] == 3
    assert res["overallAssessment"] == "Unable to Confirm"


def test_raw_prediction_separated_from_confidence_and_classes_reversal():
    from services.prediction_service import _evaluate_prediction_confidence, _run_single_pipeline

    c = _evaluate_prediction_confidence(1, 0.597, None, True)
    assert c["rawPrediction"] == "Likely Real"
    assert c["acceptedPrediction"] == "Uncertain"
    assert c["confidenceStatus"] == "Low confidence"
    assert c["confidenceThreshold"] == 0.60

    c_ok = _evaluate_prediction_confidence(0, 0.61, None, True)
    assert c_ok["rawPrediction"] == "Potentially Fake"
    assert c_ok["acceptedPrediction"] == "Potentially Fake"
    assert c_ok["confidenceStatus"] == "Accepted"

    class ReversedClf:
        classes_ = [1, 0]

    class ReversedPipeline:
        named_steps = {"clf": ReversedClf()}

        def predict(self, x):
            return [1]

        def predict_proba(self, x):
            # index 0 is class 1 (Real) = 0.72, index 1 is class 0 (Fake) = 0.28
            return [[0.72, 0.28]]

    out = _run_single_pipeline(ReversedPipeline(), "logistic_regression", True, "sample text", "v1")
    assert out["rawPrediction"] == "Likely Real"
    assert out["realProbability"] == 0.72
    assert out["fakeProbability"] == 0.28
    assert out["modelProbability"] == 0.72


def test_reference_record_supports_or_contradicts_with_zero_fact_checks():
    from services.evidence_service import (
        determine_evidence_relationship,
        determine_verification_status,
        rank_evidence_by_relevance,
    )

    items = [
        {
            "evidenceType": "reference_record",
            "title": "Chandrayaan-3",
            "summary": "Chandrayaan-3 is a lunar mission by ISRO that successfully landed near the lunar south pole on August 23, 2023.",
            "publisher": "Wikipedia Reference",
            "url": "https://en.wikipedia.org/wiki/Chandrayaan-3",
        }
    ]
    ranked = rank_evidence_by_relevance("ISRO Chandrayaan-3 Moon landing August 2023", items)
    assert len(ranked) == 1
    assert ranked[0]["evidenceRelationship"] == "Supports This News"
    status = determine_verification_status([], ranked, True)
    assert status == "Supporting Reference Evidence Found"
    assert determine_evidence_relationship(status) == "Supports Claim"

    hoax_items = [
        {
            "evidenceType": "reference_record",
            "title": "15 Days of Darkness hoax",
            "summary": "The 15 days of darkness claim is a recurring internet hoax and conspiracy theory debunked by NASA.",
            "publisher": "Wikipedia Reference",
            "url": "https://en.wikipedia.org/wiki/Example_hoax",
        }
    ]
    hoax_ranked = rank_evidence_by_relevance("NASA announces 15 days of complete darkness", hoax_items)
    assert len(hoax_ranked) == 1
    assert hoax_ranked[0]["evidenceRelationship"] == "Contradicts This News"
    hoax_status = determine_verification_status([], hoax_ranked, True)
    assert hoax_status == "Contradictory Reference Evidence Found"
    assert determine_evidence_relationship(hoax_status) == "Contradicts Claim"


def test_welfake_label_mapping_and_verify_claim_html_cleaning():
    from ml.dataset_loader import normalize_welfake_label, map_internal_label_to_name
    from services.verification_service import _clean_html_text, _clean_url
    from services.evidence_service import rank_evidence_by_relevance

    # WELFake CSV 0 = Real -> internal 1 (REAL); CSV 1 = Fake -> internal 0 (FAKE)
    assert normalize_welfake_label(0) == 1
    assert normalize_welfake_label(1) == 0
    assert map_internal_label_to_name(1) == "REAL"
    assert map_internal_label_to_name(0) == "FAKE"
    assert normalize_welfake_label(99) is None

    # HTML stripping and tracking parameter removal
    cleaned = _clean_html_text('<a href="https://x.com">India&nbsp;lands</a> <font color="#666">ISRO</font>')
    assert "<" not in cleaned
    assert "India lands ISRO" == cleaned
    assert _clean_url("https://example.com/news?id=1&utm_source=rss&oc=5") == "https://example.com/news?id=1"

    # False predicate ("living plants on the Moon") must NOT be marked Supports This News
    items = [
        {
            "evidenceType": "reference_record",
            "title": "Chandrayaan-3",
            "summary": "Chandrayaan-3 is a lunar mission by ISRO that landed near the lunar south pole in August 2023.",
            "publisher": "Wikipedia Reference",
            "url": "https://en.wikipedia.org/wiki/Chandrayaan-3",
        }
    ]
    false_pred = rank_evidence_by_relevance("Chandrayaan-3 discovered living plants on the Moon", items)
    assert false_pred[0]["evidenceRelationship"] == "Related Information"


def test_decision_function_reversal_short_input_abstention_and_weighted_ensemble():
    from services.prediction_service import _compute_ensemble_result, _run_single_pipeline

    class ReversedMarginClf:
        classes_ = [1, 0]

    class ReversedMarginPipeline:
        named_steps = {"clf": ReversedMarginClf()}

        def predict(self, _x):
            return [0]

        def decision_function(self, _x):
            # Positive raw margin when classes_ == [1, 0] means class 0 (Fake),
            # so aligned margin must be negative (-1.25).
            return [1.25]

    long_text = " ".join(["officials", "reported", "annual", "budget", "growth", "tuesday", "statement", "percent", "ministry"])
    res_long = _run_single_pipeline(ReversedMarginPipeline(), "passive_aggressive", False, long_text, version="v2")
    assert res_long["decisionMargin"] == -1.25
    assert res_long["rawPrediction"] == "Potentially Fake"
    assert res_long["acceptedPrediction"] == "Potentially Fake"

    # Short input (< 8 tokens) must abstain to Uncertain
    res_short = _run_single_pipeline(ReversedMarginPipeline(), "passive_aggressive", False, "mars orbiter mission", version="v2")
    assert res_short["acceptedPrediction"] == "Uncertain"
    assert res_short["confidenceStatus"] == "Low confidence"

    # Weighted ensemble: two higher-weighted Real models beat one lower-weighted Fake model
    comp = [
        {"algorithm": "logistic_regression", "rawPrediction": "Likely Real", "acceptedPrediction": "Likely Real", "confidenceStatus": "Accepted", "executionStatus": "Executed", "latencyMs": 1.0},
        {"algorithm": "passive_aggressive", "rawPrediction": "Likely Real", "acceptedPrediction": "Likely Real", "confidenceStatus": "Accepted", "executionStatus": "Executed", "latencyMs": 1.0},
        {"algorithm": "naive_bayes", "rawPrediction": "Potentially Fake", "acceptedPrediction": "Potentially Fake", "confidenceStatus": "Accepted", "executionStatus": "Executed", "latencyMs": 1.0},
    ]
    ens = _compute_ensemble_result(comp, version="v2", weights={"logistic_regression": 0.4, "passive_aggressive": 0.4, "naive_bayes": 0.2})
    assert ens["acceptedPrediction"] == "Likely Real"
    assert ens["confidenceStatus"] == "Accepted"


def test_nli_status_uses_string_keys_and_contradiction_requires_alignment(monkeypatch):
    from services import nli_service
    from services.evidence_service import apply_nli_to_evidence

    monkeypatch.setitem(nli_service._NLI_STATE, "id2label", {0: "contradiction", 1: "entailment", 2: "neutral"})
    status = nli_service.get_nli_status()
    assert all(isinstance(k, str) for k in status["id2label"].keys())

    # Mock NLI returning contradiction on a low-relevance tangential news article
    monkeypatch.setattr(
        nli_service,
        "evaluate_nli_batch",
        lambda pairs, allow_download=True: [
            {
                "available": True,
                "label": "contradiction",
                "scores": {"contradiction": 0.99, "entailment": 0.005, "neutral": 0.005},
                "meetsThreshold": True,
            }
            for _ in pairs
        ],
    )
    items = [
        {
            "evidenceType": "news_rss",
            "title": "Japan launches Mars moon probe",
            "summary": "Japan plans to launch a probe to study Mars moons in 2026.",
            "relevanceScore": 0.20,
            "evidenceRelationship": "Related Information",
        }
    ]
    updated, _ = apply_nli_to_evidence("India Successfully Launches Mars Orbiter Mission", items)
    assert updated[0]["evidenceRelationship"] == "Related Information"
