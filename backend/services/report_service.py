"""PDF (ReportLab) and CSV report generation services."""

import csv
import io
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import Config
from services.assessment_service import ALGO_HUMAN_NAMES, build_assessment


def _add_page_number(canvas, doc):
    """Draw footer page number on each PDF page."""
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"Page {doc.page}  •  {Config.APP_NAME}")
    canvas.restoreState()


def generate_prediction_pdf(prediction: dict, verification: dict | None = None) -> bytes:
    """Generate a structured, multi-page-safe PDF analysis report using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "VerifiTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "VerifiSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "VerifiSection",
        parent=styles["Heading2"],
        fontSize=11.5,
        textColor=colors.HexColor("#2563EB"),
        spaceBefore=10,
        spaceAfter=5,
    )
    body_style = ParagraphStyle(
        "VerifiBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#0F172A"),
    )

    assessment = prediction.get("assessment") or build_assessment(
        primary_result={
            "algorithm": prediction.get("algorithm"),
            "predictedLabel": prediction.get("predictedLabel"),
            "modelProbability": prediction.get("modelProbability"),
            "decisionMargin": prediction.get("decisionMargin"),
            "supportsProbability": prediction.get(
                "supportsProbability", prediction.get("modelProbability") is not None
            ),
        },
        comparison_results=prediction.get("comparisonResults") or [],
        verification_doc=verification,
        verification_status=prediction.get("verificationStatus", "Not Requested"),
        enable_verification=prediction.get("verificationStatus", "Not Requested") != "Not Requested",
        include_comparison=bool(prediction.get("comparisonResults")),
        selected_algorithm=prediction.get("selectedAlgorithm", prediction.get("algorithm", "best")),
    )

    elements = [
        Paragraph(escape(Config.FULL_PRODUCT_NAME), title_style),
        Paragraph(escape(Config.ACADEMIC_TITLE), subtitle_style),
        Paragraph("Overall Assessment & Summary", section_style),
    ]

    prob_display = (
        f"{round(prediction['modelProbability'] * 100, 1)}%"
        if prediction.get("modelProbability") is not None
        else (
            f"Probability unavailable (margin: {prediction.get('decisionMargin')})"
            if prediction.get("decisionMargin") is not None
            else "Probability unavailable (linear decision margin)"
        )
    )

    algo_human = ALGO_HUMAN_NAMES.get(prediction.get("algorithm", ""), prediction.get("algorithm", "N/A"))
    agreement = assessment.get("modelAgreement") or {}

    summary_rows = [
        ["Analysis Reference ID", escape(str(prediction.get("id", "N/A")))],
        ["Analysis Date (UTC)", escape(str(prediction.get("createdAt", "N/A")))],
        ["Overall Assessment", escape(str(assessment.get("overallAssessment", "N/A")))],
        ["AI Prediction", escape(str(assessment.get("aiPredictionStatus", prediction.get("predictedLabel", "N/A"))))],
        ["Evidence Verification", escape(str(assessment.get("evidenceVerificationStatus", "N/A")))],
        ["Model Agreement", escape(str(agreement.get("summary", "N/A")))],
        ["Primary Classifier", escape(f"{algo_human} ({prediction.get('modelVersion', 'N/A')})")],
        ["Model Probability", escape(prob_display)],
        ["Processing Time", escape(f"{prediction.get('processingTimeMs', 'N/A')} ms")],
    ]

    table = Table(summary_rows, colWidths=[52 * mm, 120 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F8FAFC")),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#0F172A")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(table)
    elements.append(Spacer(1, 6))

    if assessment.get("plainLanguageExplanation"):
        elements.append(Paragraph("What Does This Result Mean?", section_style))
        elements.append(Paragraph(escape(assessment["plainLanguageExplanation"]), body_style))

    elements.append(Paragraph("Submitted Headline & Content", section_style))
    elements.append(Paragraph(f"<b>{escape(prediction.get('headline') or 'No headline provided')}</b>", body_style))
    article_excerpt = (prediction.get("articleText") or "")[:1500]
    if article_excerpt:
        elements.append(Spacer(1, 3))
        elements.append(Paragraph(escape(article_excerpt), body_style))

    comp = prediction.get("comparisonResults") or []
    if comp:
        elements.append(Paragraph("AI Model Comparison", section_style))
        comp_rows = [["Classifier", "Prediction", "Probability / Margin", "Latency"]]
        for c in comp:
            c_name = ALGO_HUMAN_NAMES.get(c.get("algorithm", ""), c.get("displayName", ""))
            if c.get("supportsProbability") and c.get("modelProbability") is not None:
                c_conf = f"{round(c['modelProbability'] * 100, 1)}%"
            elif c.get("decisionMargin") is not None:
                c_conf = f"Margin: {c['decisionMargin']}"
            else:
                c_conf = "Probability unavailable"
            comp_rows.append(
                [
                    escape(str(c_name)),
                    escape(str(c.get("predictedLabel", ""))),
                    escape(c_conf),
                    escape(f"{c.get('latencyMs', 'N/A')} ms"),
                ]
            )
        comp_table = Table(comp_rows, colWidths=[52 * mm, 40 * mm, 50 * mm, 30 * mm])
        comp_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                    ("PADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        elements.append(comp_table)

    elements.append(Paragraph("External Evidence Verification", section_style))
    if verification:
        fc_list = verification.get("factCheckResults") or []
        news_list = verification.get("relatedArticles") or []

        if fc_list:
            elements.append(Paragraph("<b>Fact-Check Records:</b>", body_style))
            for fc in fc_list[:5]:
                line = (
                    f"• [{escape(str(fc.get('publisher', 'Unknown')))}] "
                    f"Rating: <b>{escape(str(fc.get('rating', 'N/A')))}</b> — "
                    f"{escape(str(fc.get('title', '')))} "
                    f"({escape(str(fc.get('url') or ''))})"
                )
                elements.append(Paragraph(line, body_style))
        else:
            elements.append(
                Paragraph(
                    "No matching fact-check records were found. This does not mean the claim is true or false.",
                    body_style,
                )
            )
        if news_list:
            elements.append(Spacer(1, 4))
            elements.append(Paragraph("<b>Related News Articles:</b>", body_style))
            for art in news_list[:6]:
                line = (
                    f"• [{escape(str(art.get('publisher', 'Unknown')))}] "
                    f"{escape(str(art.get('title', '')))} "
                    f"(Search Relevance: {round(float(art.get('relevanceScore', 0)) * 100, 1)}%) — "
                    f"{escape(str(art.get('url') or ''))}"
                )
                elements.append(Paragraph(line, body_style))
    else:
        elements.append(Paragraph("Real-time external verification was not requested or unavailable.", body_style))

    actions = assessment.get("recommendedActions") or []
    if actions:
        elements.append(Paragraph("Recommended User Actions", section_style))
        for act in actions:
            elements.append(Paragraph(f"• {escape(act)}", body_style))

    elements.append(Paragraph("Technical Details & Responsible AI Disclaimer", section_style))
    elements.append(
        Paragraph(
            f"Word Count: {prediction.get('inputWordCount', 'N/A')} | "
            f"Character Count: {prediction.get('inputCharCount', 'N/A')} | "
            f"Model Version: {escape(str(prediction.get('modelVersion', 'N/A')))}",
            body_style,
        )
    )
    elements.append(Spacer(1, 3))
    elements.append(
        Paragraph(
            "Machine learning predictions identify statistical text patterns learned from historical "
            "English-language training data (ISOT dataset, 2015–2018). They do not independently establish whether "
            "a news claim is factually true or false. Always review original fact-check sources and "
            "reputable journalism before drawing conclusions.",
            body_style,
        )
    )

    doc.build(elements, onFirstPage=_add_page_number, onLaterPages=_add_page_number)
    return buffer.getvalue()


def _sanitize_csv_cell(value) -> str:
    """Prevent CSV / spreadsheet formula injection (CWE-1236)."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def generate_predictions_csv(records: list[dict]) -> str:
    """Export prediction records to CSV string with formula injection protection."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Analysis ID",
            "Headline",
            "Predicted Label",
            "Model Probability",
            "Algorithm",
            "Model Version",
            "Verification Status",
            "Processing Time (ms)",
            "Created At (UTC)",
        ]
    )
    for rec in records:
        prob = rec.get("modelProbability")
        row = [
            rec.get("id", ""),
            rec.get("headline", ""),
            rec.get("predictedLabel", ""),
            f"{round(prob * 100, 2)}%" if prob is not None else "N/A",
            rec.get("algorithm", ""),
            rec.get("modelVersion", ""),
            rec.get("verificationStatus", ""),
            rec.get("processingTimeMs", ""),
            rec.get("createdAt", ""),
        ]
        writer.writerow([_sanitize_csv_cell(cell) for cell in row])
    return output.getvalue()


def generate_model_metrics_csv(metrics_summary: dict) -> str:
    """Export active trained model evaluation metrics to CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Model Version",
            "Algorithm",
            "Display Name",
            "Split",
            "Accuracy",
            "Precision",
            "Recall",
            "F1 Score",
            "Macro F1 Score",
            "ROC AUC",
            "Avg Latency (ms)",
            "Training Duration (s)",
        ]
    )
    version = metrics_summary.get("version", "")
    for algo_key, info in (metrics_summary.get("metrics") or {}).items():
        for split_key in ("validation", "test"):
            split = info.get(split_key) or {}
            row = [
                version,
                algo_key,
                info.get("displayName", algo_key),
                split_key,
                split.get("accuracy", ""),
                split.get("precision", ""),
                split.get("recall", ""),
                split.get("f1Score", ""),
                split.get("macroF1Score", ""),
                split.get("rocAuc", "N/A"),
                split.get("avgPredictionLatencyMs", ""),
                info.get("trainingDurationSec", ""),
            ]
            writer.writerow([_sanitize_csv_cell(cell) for cell in row])
    return output.getvalue()
