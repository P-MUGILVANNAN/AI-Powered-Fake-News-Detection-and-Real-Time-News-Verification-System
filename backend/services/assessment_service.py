"""
Centralized, deterministic assessment, plain-language explanation,
and user recommendation engine for VerifiAI.
Uses 5 clear user-facing final statuses while keeping technical details separated.
"""

from typing import Optional

ALGO_HUMAN_NAMES = {
    "ensemble": "Ensemble — Majority Voting",
    "logistic_regression": "Logistic Regression",
    "naive_bayes": "Multinomial Naive Bayes",
    "passive_aggressive": "Passive Aggressive Classifier",
}


def _build_vote_sentence(
    accepted_real: int,
    accepted_fake: int,
    low_conf: int,
    fail_c: int,
    raw_real: int = 0,
    raw_fake: int = 0,
) -> str:
    """Generate a natural-language sentence describing accepted vs low-confidence model votes."""
    parts = []
    if accepted_real:
        parts.append(f"{accepted_real} {'model' if accepted_real == 1 else 'models'} met the confidence threshold for Real")
    if accepted_fake:
        parts.append(f"{accepted_fake} {'model' if accepted_fake == 1 else 'models'} met the confidence threshold for Fake")
    if low_conf:
        parts.append(f"{low_conf} returned low-confidence predictions")
    if fail_c:
        parts.append(f"{fail_c} failed to execute")
    if not parts:
        return "No AI models were executed."
    if len(parts) == 1:
        sentence = parts[0] + "."
    elif len(parts) == 2:
        sentence = f"{parts[0]} and {parts[1]}."
    else:
        sentence = f"{parts[0]}, {', '.join(parts[1:-1])}, and {parts[-1]}."

    if low_conf > 0 and (raw_real > 0 or raw_fake > 0):
        sentence += f" Across raw outputs, {raw_real} leaned Real and {raw_fake} leaned Fake."
    return sentence


def _compute_model_agreement(
    primary_result: Optional[dict],
    comparison_results: list[dict],
    include_comparison: bool,
) -> dict:
    """Compute agreement strictly across successfully executed individual models, separating raw vs accepted."""
    all_individual = [
        r
        for r in (comparison_results or [])
        if r and r.get("algorithm") != "ensemble"
    ]
    failed_count = sum(1 for r in all_individual if r.get("executionStatus") == "Failed")
    executed = [
        r
        for r in all_individual
        if r.get("executionStatus", "Executed") != "Failed"
        and (r.get("acceptedPrediction") or r.get("predictedLabel"))
    ]
    if not executed and primary_result and (primary_result.get("acceptedPrediction") or primary_result.get("predictedLabel")):
        if primary_result.get("algorithm") != "ensemble":
            executed = [primary_result]

    if not executed:
        return {
            "executedCount": 0,
            "failedCount": failed_count,
            "fakeCount": 0,
            "realCount": 0,
            "uncertainCount": 0,
            "acceptedFakeCount": 0,
            "acceptedRealCount": 0,
            "lowConfidenceCount": 0,
            "rawFakeCount": 0,
            "rawRealCount": 0,
            "agreedCount": 0,
            "majorityLabel": None,
            "minorityLabel": None,
            "predictionTendency": None,
            "overallConfidenceStatus": "Low",
            "status": "Unavailable",
            "summary": "No models executed",
            "voteSummarySentence": "No AI models were executed.",
        }

    accepted_fake = sum(
        1 for r in executed if (r.get("acceptedPrediction") or r.get("predictedLabel")) == "Potentially Fake"
    )
    accepted_real = sum(
        1 for r in executed if (r.get("acceptedPrediction") or r.get("predictedLabel")) == "Likely Real"
    )
    low_conf_count = sum(
        1
        for r in executed
        if r.get("confidenceStatus") == "Low confidence"
        or (r.get("acceptedPrediction") or r.get("predictedLabel")) == "Uncertain"
    )
    raw_fake = sum(
        1 for r in executed if (r.get("rawPrediction") or r.get("predictedLabel")) == "Potentially Fake"
    )
    raw_real = sum(
        1 for r in executed if (r.get("rawPrediction") or r.get("predictedLabel")) == "Likely Real"
    )
    total = len(executed)
    vote_sentence = _build_vote_sentence(
        accepted_real, accepted_fake, low_conf_count, failed_count, raw_real, raw_fake
    )

    tendency = "Likely Real" if raw_real > raw_fake else ("Potentially Fake" if raw_fake > raw_real else None)

    if not include_comparison or total == 1:
        single_label = executed[0].get("acceptedPrediction") or executed[0].get("predictedLabel")
        single_conf = "Moderate" if single_label in {"Likely Real", "Potentially Fake"} else "Low"
        return {
            "executedCount": total,
            "failedCount": failed_count,
            "fakeCount": accepted_fake,
            "realCount": accepted_real,
            "uncertainCount": low_conf_count,
            "acceptedFakeCount": accepted_fake,
            "acceptedRealCount": accepted_real,
            "lowConfidenceCount": low_conf_count,
            "rawFakeCount": raw_fake,
            "rawRealCount": raw_real,
            "agreedCount": 1 if single_label in {"Likely Real", "Potentially Fake"} else 0,
            "majorityLabel": single_label,
            "minorityLabel": None,
            "predictionTendency": tendency,
            "overallConfidenceStatus": single_conf,
            "status": "Single Model",
            "summary": "Single model analyzed",
            "voteSummarySentence": vote_sentence,
        }

    min_reliable = 2 if total >= 2 else 1

    if accepted_real >= min_reliable and accepted_real > accepted_fake:
        majority_label = "Likely Real"
        agreed = accepted_real
        minority = "Potentially Fake" if accepted_fake > 0 else ("Low confidence" if low_conf_count > 0 else None)
    elif accepted_fake >= min_reliable and accepted_fake > accepted_real:
        majority_label = "Potentially Fake"
        agreed = accepted_fake
        minority = "Likely Real" if accepted_real > 0 else ("Low confidence" if low_conf_count > 0 else None)
    else:
        majority_label = None
        agreed = max(accepted_fake, accepted_real)
        minority = None

    if agreed == total and low_conf_count == 0:
        status = "Unanimous Agreement"
        overall_conf = "High"
    elif majority_label in {"Likely Real", "Potentially Fake"}:
        status = "Majority Agreement"
        overall_conf = "Moderate"
    elif accepted_real > 0 and accepted_fake > 0:
        status = "Conflicting Predictions"
        overall_conf = "Low"
    else:
        status = "Insufficient Confident Predictions"
        overall_conf = "Low"

    return {
        "executedCount": total,
        "failedCount": failed_count,
        "fakeCount": accepted_fake,
        "realCount": accepted_real,
        "uncertainCount": low_conf_count,
        "acceptedFakeCount": accepted_fake,
        "acceptedRealCount": accepted_real,
        "lowConfidenceCount": low_conf_count,
        "rawFakeCount": raw_fake,
        "rawRealCount": raw_real,
        "agreedCount": agreed,
        "majorityLabel": majority_label,
        "minorityLabel": minority,
        "predictionTendency": tendency,
        "overallConfidenceStatus": overall_conf,
        "status": status,
        "summary": f"{agreed} of {total} models",
        "voteSummarySentence": vote_sentence,
    }


def _derive_ai_prediction_status(primary_result: Optional[dict], agreement: dict) -> str:
    if not primary_result or agreement["executedCount"] == 0:
        return "Unavailable"

    if agreement["status"] in {"Unanimous Agreement", "Majority Agreement"}:
        if agreement["majorityLabel"] == "Potentially Fake":
            return "Likely Fake"
        if agreement["majorityLabel"] == "Likely Real":
            return "Likely Real"

    if agreement["status"] == "Conflicting Predictions":
        return "Conflicting Predictions"

    if agreement["status"] == "Insufficient Confident Predictions":
        return "Insufficient confident predictions"

    label = primary_result.get("acceptedPrediction") or primary_result.get("predictedLabel")
    if label == "Potentially Fake":
        return "Likely Fake"
    if label == "Likely Real":
        return "Likely Real"
    if label == "Uncertain":
        return "Insufficient confident predictions"
    return "Unavailable"


def _derive_evidence_status_and_relationship(
    verification_status: str,
    verification_doc: Optional[dict],
    enable_verification: bool,
) -> tuple[str, str]:
    if not enable_verification and verification_status == "Not Requested":
        return "Verification Disabled", "Insufficient Evidence"

    if verification_status == "Verification Service Unavailable":
        return "Verification Unavailable", "Insufficient Evidence"

    fc_count = len((verification_doc or {}).get("factCheckResults") or [])
    news_count = len((verification_doc or {}).get("relatedArticles") or [])

    if verification_status in {
        "Supporting Fact-Check Evidence Found",
        "Supporting Reference Evidence Found",
    }:
        return "Supporting Evidence", "Supports Claim"
    if verification_status in {
        "Contradictory Fact-Check Evidence Found",
        "Contradictory Reference Evidence Found",
    }:
        return "Contradicting Evidence", "Contradicts Claim"
    if verification_status == "Conflicting Fact-Check Evidence":
        return "Mixed Evidence", "Mixed Evidence"
    if verification_status == "Related News Found" or (fc_count == 0 and news_count > 0):
        return "Related News Found", "Related Information Only"
    return "Insufficient Evidence", "Insufficient Evidence"


def build_assessment(
    primary_result: Optional[dict],
    comparison_results: list[dict],
    verification_doc: Optional[dict],
    verification_status: str,
    enable_verification: bool = True,
    include_comparison: bool = True,
    selected_algorithm: str = "best",
    input_quality_warnings: Optional[list[str]] = None,
) -> dict:
    """
    Centralized assessment engine returning one of 5 simplified user-facing statuses:
      1. Supported by Evidence
      2. Contradicted by Evidence
      3. Likely Real — Not Independently Verified
      4. Likely Fake — Not Independently Verified
      5. Unable to Confirm
    """
    agreement = _compute_model_agreement(primary_result, comparison_results, include_comparison)
    ai_status = _derive_ai_prediction_status(primary_result, agreement)
    ev_status, ev_relationship = _derive_evidence_status_and_relationship(
        verification_status, verification_doc, enable_verification
    )

    fc_list = (verification_doc or {}).get("factCheckResults") or []
    news_list = (verification_doc or {}).get("relatedArticles") or []
    fc_count = len(fc_list)
    news_count = len(news_list)

    warnings: list[str] = list(input_quality_warnings or [])
    technical_warnings: list[str] = []

    if agreement["failedCount"] > 0:
        warnings.append(
            f"{agreement['failedCount']} AI model(s) failed to execute and were excluded from voting."
        )

    # Classifier-specific technical warning ONLY when Passive Aggressive is the primary classifier
    if (
        primary_result
        and primary_result.get("algorithm") == "passive_aggressive"
        and not primary_result.get("supportsProbability", False)
    ):
        technical_warnings.append(
            "Passive Aggressive Classifier uses a linear decision margin and does not output calibrated probabilities."
        )

    if ev_status == "Verification Unavailable":
        warnings.append(
            "External verification services could not be reached. AI prediction results are still shown below."
        )

    # Simplified Primary User-Facing Statuses
    if ev_status == "Supporting Evidence":
        overall = "Supported by Evidence"
        if ai_status == "Likely Fake":
            warnings.append(
                "Note: Our AI text model flagged this writing style as potentially fake, "
                "but retrieved external evidence supports the claim."
            )
    elif ev_status == "Contradicting Evidence":
        overall = "Contradicted by Evidence"
        if ai_status == "Likely Real":
            warnings.append(
                "Note: Our AI text model classified the writing style as likely real, "
                "but retrieved external evidence contradicts the claim."
            )
    elif ev_status == "Mixed Evidence":
        overall = "Mixed Evidence — Review Required"
    elif ai_status == "Likely Real":
        overall = "Likely Real — Not Independently Verified"
    elif ai_status == "Likely Fake":
        overall = "Likely Fake — Not Independently Verified"
    else:
        overall = "Unable to Confirm"

    # Crisp one-sentence summary for ordinary users
    if overall == "Supported by Evidence":
        if fc_count > 0:
            one_sentence = (
                f"Fact-checking evidence supports this claim ({fc_count} fact-check record(s) found)."
            )
        else:
            one_sentence = (
                f"Retrieved official/reference evidence supports the core facts of this claim ({news_count} source(s) reviewed)."
            )
    elif overall == "Contradicted by Evidence":
        if fc_count > 0:
            one_sentence = (
                f"Fact-checking evidence contradicts this claim ({fc_count} fact-check record(s) found)."
            )
        else:
            one_sentence = (
                f"Retrieved external evidence contradicts the core facts of this claim ({news_count} source(s) reviewed)."
            )
    elif overall == "Mixed Evidence — Review Required":
        one_sentence = (
            "Retrieved external sources contain mixed or conflicting findings; review the original sources below."
        )
    elif overall == "Likely Real — Not Independently Verified":
        if news_count > 0:
            one_sentence = (
                f"Our AI predicts this news is likely real and found {news_count} related source(s), "
                "but no formal fact-check record has independently verified it yet."
            )
        else:
            one_sentence = (
                "Our AI predicts this news is likely real based on writing patterns, "
                "but independent fact-check evidence was not found."
            )
    elif overall == "Likely Fake — Not Independently Verified":
        one_sentence = (
            "Our AI flagged this news as potentially fake based on writing patterns, "
            "though no formal fact-check record was found."
        )
    elif ai_status == "Insufficient confident predictions":
        tendency = agreement.get("predictionTendency")
        tendency_note = f" Raw model outputs lean {tendency}." if tendency else ""
        one_sentence = (
            f"AI confidence is too low to confirm ({agreement['acceptedRealCount']} accepted Real, "
            f"{agreement['acceptedFakeCount']} accepted Fake, {agreement['lowConfidenceCount']} low-confidence) "
            f"and independent factual evidence is insufficient.{tendency_note}"
        )
    else:
        one_sentence = (
            "The AI models did not reach a clear consensus and independent fact-check evidence is insufficient."
        )

    # Full plain-language explanation
    explanation_parts = [agreement["voteSummarySentence"]]
    if ev_status == "Verification Disabled":
        explanation_parts.append("External evidence verification was disabled for this check.")
    elif ev_status == "Verification Unavailable":
        explanation_parts.append(
            "External verification services were temporarily unavailable; retry when online."
        )
    elif fc_count > 0:
        explanation_parts.append(
            f"We found {fc_count} fact-check record(s) and {news_count} related news article(s)."
        )
    elif news_count > 0:
        explanation_parts.append(
            f"We found {news_count} related news article(s), but zero formal fact-check records."
        )
    else:
        explanation_parts.append(
            "No matching fact-check records or related news articles were found. Missing evidence does not prove a claim is true or false."
        )

    # Technical reasoning details (for Technical Analysis tab)
    reasoning: list[str] = [
        f"Accepted Votes: {agreement['acceptedRealCount']} Real, {agreement['acceptedFakeCount']} Fake, "
        f"{agreement['lowConfidenceCount']} Low-confidence, {agreement['failedCount']} Failed. "
        f"Raw Votes: {agreement['rawRealCount']} Real, {agreement['rawFakeCount']} Fake.",
    ]
    if primary_result:
        sel_name = ALGO_HUMAN_NAMES.get(primary_result.get("algorithm", ""), selected_algorithm)
        reasoning.append(f"Primary Classifier: {sel_name} (requested: {selected_algorithm}).")
    reasoning.append(
        "Dataset Scope: Trained on English-language historical news corpus; reflects statistical language patterns."
    )

    # Recommended actions
    if overall in {"Contradicted by Evidence", "Likely Fake — Not Independently Verified"}:
        actions = [
            "Do not share this claim as confirmed news until reliable evidence has been reviewed.",
            "Review the retrieved source links and check official announcements.",
        ]
    elif overall == "Supported by Evidence":
        actions = [
            "Review the supporting sources and confirm the publication date and context before sharing.",
        ]
    elif overall == "Likely Real — Not Independently Verified":
        actions = [
            "Review the original news sources before sharing this information as confirmed fact.",
        ]
    else:
        actions = [
            "Wait for confirmation from reputable news organizations or fact-checkers before sharing.",
            "Compare the retrieved articles and check exact dates and details.",
        ]

    if ev_status == "Verification Unavailable":
        actions.insert(0, "Click Retry Verification to re-check external sources.")

    return {
        "overallAssessment": overall,
        "oneSentenceSummary": one_sentence,
        "aiPredictionStatus": ai_status,
        "evidenceVerificationStatus": ev_status,
        "evidenceRelationship": ev_relationship,
        "modelAgreement": agreement,
        "plainLanguageExplanation": " ".join(explanation_parts),
        "reasoningDetails": reasoning,
        "recommendedActions": actions,
        "warnings": warnings,
        "technicalWarnings": technical_warnings,
    }


def build_verification_only_assessment(verification_doc: dict) -> dict:
    """Build plain-language assessment for standalone Claim Verification (/app/verify)."""
    status = verification_doc.get("status", "Insufficient Evidence")
    ev_status, ev_relationship = _derive_evidence_status_and_relationship(
        status, verification_doc, enable_verification=True
    )
    fc_list = verification_doc.get("factCheckResults") or []
    art_list = verification_doc.get("relatedArticles") or []
    all_ev = fc_list + art_list
    sup_count = sum(1 for e in all_ev if e.get("evidenceRelationship") == "Supports This News")
    con_count = sum(1 for e in all_ev if e.get("evidenceRelationship") == "Contradicts This News")
    rel_count = sum(
        1 for e in all_ev if e.get("evidenceRelationship") not in {"Supports This News", "Contradicts This News"}
    )
    fc_count = len(fc_list)

    if ev_status == "Supporting Evidence":
        conclusion = "Supported by Evidence"
        explanation = (
            f"Retrieved evidence supports the central claim ({sup_count} supporting source(s), "
            f"{fc_count} formal fact-check record(s), {rel_count} related item(s)). "
            "Review the original source links below to confirm full context."
        )
        actions = ["Review the supporting source links and publication dates before sharing."]
    elif ev_status == "Contradicting Evidence":
        conclusion = "Contradicted by Evidence"
        explanation = (
            f"Retrieved evidence contradicts this claim ({con_count} contradicting source(s), "
            f"{fc_count} formal fact-check record(s)). "
            "Avoid sharing this statement as factual without checking the debunking sources."
        )
        actions = ["Avoid sharing this claim as accurate and read the contradicting source links."]
    elif ev_status == "Mixed Evidence":
        subclaims = verification_doc.get("subclaimAssessments") or []
        if subclaims:
            conclusion = "Misleading or Partially False"
            supported_subs = [s["subclaim"] for s in subclaims if s.get("verdict") == "Supported"]
            other_subs = [s["subclaim"] for s in subclaims if s.get("verdict") != "Supported"]
            explanation = (
                f"Part of this compound claim is supported ({len(supported_subs)} subclaim(s)), "
                f"while {len(other_subs)} subclaim(s) could not be confirmed or were contradicted."
            )
            actions = ["Verify each part of the statement separately before sharing."]
        else:
            conclusion = "Conflicting Evidence"
            explanation = (
                f"Retrieved sources disagree ({sup_count} supporting, {con_count} contradicting). "
                "Compare the original publications and dates carefully."
            )
            actions = ["Compare the supporting and contradicting sources and publication dates."]
    elif ev_status == "Related News Found":
        conclusion = "Unable to Confirm"
        explanation = (
            f"Found {rel_count} related source(s) mentioning similar topics or entities, "
            "but none conclusively confirm or refute the exact claim, and zero formal fact-check records were found."
        )
        actions = ["Read the full retrieved articles rather than relying on headlines alone."]
    elif ev_status == "Verification Unavailable":
        conclusion = "Verification Unavailable"
        explanation = "External fact-check, news RSS, and reference providers could not be reached."
        actions = ["Check your internet connection and click Retry Verification."]
    else:
        conclusion = "Unable to Confirm"
        explanation = "No matching fact-check records or supporting external sources were found."
        actions = ["Try rephrasing the claim with specific names, dates, or keywords."]

    return {
        "conclusion": conclusion,
        "evidenceVerificationStatus": ev_status,
        "evidenceRelationship": ev_relationship,
        "supportingCount": sup_count,
        "contradictingCount": con_count,
        "relatedCount": rel_count,
        "factCheckCount": fc_count,
        "plainLanguageExplanation": explanation,
        "recommendedActions": actions,
    }
