"""
Independent benchmark for the Evidence Verification + Semantic Retrieval + NLI engine.
Tests the 9 previously failed topics plus false, modified-date, reversed, and unknown claims.

Usage:
    cd backend
    .\\venv\\Scripts\\python.exe -m scripts.evaluate_verification_benchmark
"""

import time
import mongomock
from bson import ObjectId

import database
from services.verification_service import run_verification

BENCHMARK_CLAIMS = [
    # True / Genuine claims (9 topics from Section 19)
    ("India gained independence on August 15, 1947", "Supported"),
    ("India Successfully Launches Mars Orbiter Mission", "Supported"),
    ("India's Chandrayaan-3 landed near the Moon's south pole on August 23, 2023", "Supported"),
    ("ISRO launched the Aditya-L1 mission to study the Sun", "Supported"),
    ("ISRO completed the SpaDeX satellite docking mission", "Supported"),
    ("India won the ICC Champions Trophy 2025", "Supported"),
    ("Apple introduced the first iPhone in 2007", "Supported"),
    ("Microsoft released Windows 11 in October 2021", "Supported"),
    ("Canberra is the capital of Australia", "Supported"),
    # False / Modified / Reversed claims
    ("Sydney is the capital of Australia", "Contradicted"),
    ("India never launched the Mars Orbiter Mission", "Contradicted"),
    ("Apple introduced the first iPhone in 1995", "Contradicted"),
    ("Chandrayaan-3 discovered living plants on the Moon", "NotSupported"),
    # Unknown / Insufficient evidence
    ("Zorblaxians signed a peace treaty on Neptune in 2024", "UnableToConfirm"),
]


def main() -> None:
    database._db = mongomock.MongoClient()["verifiai_eval"]
    uid = ObjectId()

    tp_sup = fp_sup = fn_sup = 0
    tp_con = fp_con = fn_con = 0
    retrieved_ok = 0
    conclusive_total = 0
    conclusive_correct = 0
    latencies = []

    print("=" * 90)
    print("EVIDENCE VERIFICATION + SEMANTIC RETRIEVAL + NLI BENCHMARK")
    print("=" * 90)

    for claim, expected in BENCHMARK_CLAIMS:
        t0 = time.perf_counter()
        res = run_verification(uid, headline=claim, bypass_cache=True)
        ms = round((time.perf_counter() - t0) * 1000.0, 1)
        latencies.append(ms)

        conclusion = res["assessment"]["conclusion"]
        raw_cnt = res.get("diagnostics", {}).get("retrievedRawCount", 0)
        if raw_cnt > 0:
            retrieved_ok += 1

        is_sup = conclusion == "Supported by Evidence"
        is_con = conclusion == "Contradicted by Evidence"

        if is_sup or is_con:
            conclusive_total += 1
            if (expected == "Supported" and is_sup) or (expected == "Contradicted" and is_con):
                conclusive_correct += 1

        if expected == "Supported":
            if is_sup:
                tp_sup += 1
            else:
                fn_sup += 1
                if is_con:
                    fp_con += 1
        elif expected == "Contradicted":
            if is_con:
                tp_con += 1
            else:
                fn_con += 1
                if is_sup:
                    fp_sup += 1
        elif expected in {"NotSupported", "UnableToConfirm"}:
            if is_sup:
                fp_sup += 1
            if is_con and expected == "UnableToConfirm":
                fp_con += 1

        print(
            f"[{expected:15s}] -> {conclusion:24s} | {ms:7.1f}ms | "
            f"sup={len(res['supportingEvidence'])} con={len(res['contradictingEvidence'])} "
            f"rel={len(res['relatedInformation'])} | {claim}"
        )

    sup_prec = tp_sup / max(1, tp_sup + fp_sup)
    sup_rec = tp_sup / max(1, tp_sup + fn_sup)
    con_prec = tp_con / max(1, tp_con + fp_con)
    con_rec = tp_con / max(1, tp_con + fn_con)
    false_contradiction_rate = fp_con / max(1, sum(1 for _, e in BENCHMARK_CLAIMS if e == "Supported"))
    retrieval_rate = retrieved_ok / len(BENCHMARK_CLAIMS)
    coverage = conclusive_total / len(BENCHMARK_CLAIMS)
    conclusive_acc = conclusive_correct / max(1, conclusive_total)

    print("\n" + "=" * 90)
    print(f"Supporting Precision: {sup_prec:.4f} | Supporting Recall: {sup_rec:.4f}")
    print(f"Contradicting Precision: {con_prec:.4f} | Contradicting Recall: {con_rec:.4f}")
    print(f"False Contradiction Rate on True Claims: {false_contradiction_rate:.4f}")
    print(f"Retrieval Success Rate: {retrieval_rate:.4f} | Verification Coverage: {coverage:.4f}")
    print(f"Accuracy Among Conclusively Verified Claims: {conclusive_acc:.4f}")
    print(f"Mean Latency: {sum(latencies)/len(latencies):.1f} ms")
    print("=" * 90)


if __name__ == "__main__":
    main()
