"""
Dataset loader, validator, cleaner, and stratified splitter for VerifiAI.
Supports:
  - WELFake Dataset (WELFake_Dataset.csv): CSV 0 = Real -> internal 1, CSV 1 = Fake -> internal 0.
  - ISOT Fake News Dataset (Fake.csv -> internal 0, True.csv -> internal 1).
Internal normalized representation:
  - 0 = FAKE
  - 1 = REAL
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Optional, Tuple

import pandas as pd
from sklearn.model_selection import train_test_split

from ml.preprocess import preprocess_text

ISOT_REQUIRED_COLUMNS = {"title", "text", "subject", "date"}
WELFAKE_REQUIRED_COLUMNS = {"title", "text", "label"}

# Remove dataset-specific publisher/wire markers that leak label identity
_PUBLISHER_MARKER_RE = re.compile(
    r"^([A-Z\s,/.-]{2,40}\(\s*Reuters\s*\)\s*[-–—]?\s*|\bReuters\b\s*[-–—:]?\s*)",
    re.IGNORECASE,
)
_WIRE_MARKER_RE = re.compile(
    r"\b(reuters|getty images|featured image via|pic\.twitter\.com|read more:)\b",
    re.IGNORECASE,
)

_TOPIC_KEYWORDS = {
    "politics": ("election", "president", "senate", "congress", "trump", "obama", "parliament", "government", "minister", "vote"),
    "international": ("china", "russia", "europe", "india", "ukraine", "syria", "united nations", "brexit", "foreign"),
    "business": ("market", "economy", "bank", "stock", "trade", "billion", "company", "tax", "inflation"),
    "technology": ("software", "internet", "cyber", "apple", "google", "facebook", "ai", "smartphone", "tech"),
    "science_space": ("nasa", "space", "climate", "scientist", "research", "study", "moon", "planet", "physics"),
    "sports": ("olympic", "football", "soccer", "nba", "nfl", "championship", "tournament", "match", "athlete"),
    "entertainment": ("movie", "film", "actor", "music", "celebrity", "hollywood", "album", "award"),
    "education": ("university", "school", "college", "student", "teacher", "education"),
}


def normalize_welfake_label(csv_label) -> Optional[int]:
    """
    Explicitly map WELFake CSV labels to VerifiAI's internal binary standard:
      - WELFake CSV 0 (Real journalism, e.g. Reuters) -> internal 1 (REAL)
      - WELFake CSV 1 (Fake / clickbait / fabricated)   -> internal 0 (FAKE)
    Returns None for invalid/unrecognized labels.
    """
    try:
        val = int(float(csv_label))
    except (TypeError, ValueError):
        return None
    if val == 0:
        return 1
    if val == 1:
        return 0
    return None


def map_internal_label_to_name(internal_label: int) -> str:
    return "REAL" if int(internal_label) == 1 else "FAKE"


class DatasetMissingError(FileNotFoundError):
    """Raised when Fake.csv or True.csv is not present in backend/datasets/."""


class DatasetValidationError(ValueError):
    """Raised when dataset columns or contents fail validation."""


def compute_files_checksum(paths: list[Path]) -> str:
    """Compute combined SHA-256 checksum for dataset files."""
    hasher = hashlib.sha256()
    for path in sorted(paths, key=lambda p: p.name):
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
    return hasher.hexdigest()


def strip_publisher_markers(text: str) -> str:
    """Remove obvious wire-service prefixes like 'WASHINGTON (Reuters) -'."""
    if not isinstance(text, str):
        return ""
    cleaned = _PUBLISHER_MARKER_RE.sub("", text.strip())
    cleaned = _WIRE_MARKER_RE.sub("", cleaned)
    return cleaned.strip()


def _estimate_topic_coverage(texts: pd.Series) -> dict[str, int]:
    """Estimate topic distribution using keyword presence on cleaned articles (non-exclusive)."""
    sample = texts.head(15000).str.lower()
    counts: dict[str, int] = {}
    for topic, kws in _TOPIC_KEYWORDS.items():
        pattern = r"\b(?:" + "|".join(re.escape(k) for k in kws) + r")\b"
        counts[topic] = int(sample.str.contains(pattern, regex=True).sum())
    return counts


def _finalize_splits_and_dedup(
    combined: pd.DataFrame,
    random_seed: int,
    max_rows: int | None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    """Deduplicate, drop conflicting labels, optionally cap, and perform stratified 70/15/15 split."""
    combined = combined[combined["raw_combined"].str.len() >= 20].copy()
    empty_removed = 0  # tracked by caller before filtering

    combined["processed_text"] = combined["raw_combined"].map(preprocess_text)
    if "clean_title" in combined.columns:
        combined["processed_title"] = combined["clean_title"].fillna("").astype(str).map(preprocess_text)
    else:
        combined["processed_title"] = ""
    combined = combined[combined["processed_text"].str.len() >= 10].copy()

    label_counts = combined.groupby("processed_text")["label"].nunique()
    conflicting_texts = set(label_counts[label_counts > 1].index)
    conflicting_removed = int(combined["processed_text"].isin(conflicting_texts).sum())
    if conflicting_texts:
        combined = combined[~combined["processed_text"].isin(conflicting_texts)].copy()

    before_exact = len(combined)
    combined = combined.drop_duplicates(subset=["processed_text"]).copy()
    exact_dups_removed = before_exact - len(combined)

    before_near = len(combined)
    combined["near_dup_key"] = combined["processed_text"].map(lambda t: " ".join(t.split()[:12]))
    combined = combined.drop_duplicates(subset=["near_dup_key"]).reset_index(drop=True)
    near_dups_removed = before_near - len(combined)

    if max_rows and len(combined) > max_rows:
        combined, _ = train_test_split(
            combined,
            train_size=max_rows,
            stratify=combined["label"],
            random_state=random_seed,
        )
        combined = combined.reset_index(drop=True)

    train_df, temp_df = train_test_split(
        combined,
        test_size=0.30,
        stratify=combined["label"],
        random_state=random_seed,
    )
    val_df, test_df = train_test_split(
        temp_df,
        test_size=0.50,
        stratify=temp_df["label"],
        random_state=random_seed,
    )

    stats = {
        "conflictingLabelsRemoved": conflicting_removed,
        "exactDuplicatesRemoved": exact_dups_removed,
        "nearDuplicatesRemoved": near_dups_removed,
        "duplicatesRemoved": exact_dups_removed + near_dups_removed,
        "emptyRemoved": empty_removed,
    }
    return combined, train_df, val_df, test_df, stats


def load_and_prepare_welfake(
    dataset_dir: str | Path,
    random_seed: int = 42,
    max_rows: int | None = None,
    save_cleaned: bool = True,
) -> Tuple[dict, dict]:
    """
    Load WELFake_Dataset.csv, verify schema and label mapping (CSV 0=Real -> 1, CSV 1=Fake -> 0),
    audit missing/duplicate/invalid records, clean text, save cleaned CSV separately,
    and return stratified 70/15/15 splits + dataset metadata.
    """
    base = Path(dataset_dir)
    csv_path = base / "WELFake_Dataset.csv"
    if not csv_path.exists():
        raise DatasetMissingError(
            f"WELFake dataset not found at {csv_path.resolve()}. "
            "Place WELFake_Dataset.csv inside backend/datasets/."
        )

    file_size_bytes = csv_path.stat().st_size
    checksum = compute_files_checksum([csv_path])
    df = pd.read_csv(csv_path, encoding="utf-8")

    missing_cols = WELFAKE_REQUIRED_COLUMNS - set(df.columns)
    if missing_cols:
        raise DatasetValidationError(
            f"WELFake_Dataset.csv is missing required columns: {sorted(missing_cols)}"
        )

    raw_total = int(len(df))
    missing_titles = int(df["title"].isna().sum())
    missing_texts = int(df["text"].isna().sum())

    df["mapped_label"] = df["label"].map(normalize_welfake_label)
    invalid_labels_removed = int(df["mapped_label"].isna().sum())
    df = df.dropna(subset=["mapped_label"]).copy()
    df["label"] = df["mapped_label"].astype(int)

    df["title"] = df["title"].fillna("").astype(str)
    df["text"] = df["text"].fillna("").astype(str)

    reuters_in_real = int(df[df["label"] == 1]["text"].str.contains("Reuters", case=False).sum())
    reuters_in_fake = int(df[df["label"] == 0]["text"].str.contains("Reuters", case=False).sum())

    df["clean_title"] = df["title"].map(strip_publisher_markers)
    df["clean_text"] = df["text"].map(strip_publisher_markers)
    df["raw_combined"] = (df["clean_title"] + " " + df["clean_text"]).str.strip()

    before_len_filter = len(df)
    combined, train_df, val_df, test_df, dedup_stats = _finalize_splits_and_dedup(
        df, random_seed=random_seed, max_rows=max_rows
    )
    empty_removed = before_len_filter - (
        len(combined) + dedup_stats["conflictingLabelsRemoved"] + dedup_stats["duplicatesRemoved"]
    )

    if save_cleaned and max_rows is None:
        cleaned_out = base / "WELFake_cleaned.csv"
        combined[["clean_title", "clean_text", "label"]].rename(
            columns={"clean_title": "title", "clean_text": "text"}
        ).to_csv(cleaned_out, index=False, encoding="utf-8")

    fake_count = int((combined["label"] == 0).sum())
    real_count = int((combined["label"] == 1).sum())
    topic_coverage = _estimate_topic_coverage(combined["raw_combined"])

    def _valid_titles(df_split: pd.DataFrame) -> tuple[list[str], list[int]]:
        sub = df_split[df_split["processed_title"].str.split().str.len() >= 3]
        return sub["processed_title"].tolist(), sub["label"].astype(int).tolist()

    tr_titles, tr_t_labels = _valid_titles(train_df)
    va_titles, va_t_labels = _valid_titles(val_df)
    te_titles, te_t_labels = _valid_titles(test_df)

    splits = {
        "X_train": train_df["processed_text"].tolist(),
        "y_train": train_df["label"].to_numpy(),
        "X_val": val_df["processed_text"].tolist(),
        "y_val": val_df["label"].to_numpy(),
        "X_test": test_df["processed_text"].tolist(),
        "y_test": test_df["label"].to_numpy(),
        "X_train_titles": tr_titles,
        "y_train_titles": tr_t_labels,
        "X_val_titles": va_titles,
        "y_val_titles": va_t_labels,
        "X_test_titles": te_titles,
        "y_test_titles": te_t_labels,
        "raw_test": test_df["raw_combined"].tolist(),
    }

    metadata = {
        "name": "WELFake Dataset",
        "version": f"welfake-{checksum[:8]}",
        "source": "WELFake (Word Embedding over Linguistic Features for Fake News Detection) — Zenodo / Kaggle",
        "license": "CC BY 4.0 / Academic Research Use",
        "publicationPeriod": "Multi-source historical corpus (Kaggle, McIntire, Reuters, BuzzFeed ~2015–2020)",
        "checksum": checksum,
        "fileSizeBytes": int(file_size_bytes),
        "rawRecords": raw_total,
        "totalRecords": int(len(combined)),
        "missingValues": {"title": missing_titles, "text": missing_texts},
        "invalidLabelsRemoved": invalid_labels_removed,
        "emptyOrShortRemoved": max(0, int(empty_removed)),
        "exactDuplicatesRemoved": dedup_stats["exactDuplicatesRemoved"],
        "nearDuplicatesRemoved": dedup_stats["nearDuplicatesRemoved"],
        "duplicatesRemoved": dedup_stats["duplicatesRemoved"],
        "conflictingLabelsRemoved": dedup_stats["conflictingLabelsRemoved"],
        "classDistribution": {"fake": fake_count, "real": real_count},
        "labelMapping": {"0": "Fake (CSV label=1)", "1": "Real (CSV label=0)"},
        "publisherMarkerAudit": {
            "reutersMentionsInRealBeforeStrip": reuters_in_real,
            "reutersMentionsInFakeBeforeStrip": reuters_in_fake,
            "wireMarkersStripped": True,
        },
        "topicCoverageSample15k": topic_coverage,
        "splitInformation": {
            "randomSeed": random_seed,
            "trainSize": int(len(train_df)),
            "validationSize": int(len(val_df)),
            "testSize": int(len(test_df)),
            "ratios": {"train": 0.70, "validation": 0.15, "test": 0.15},
        },
        "limitations": (
            "WELFake is an English-language historical corpus (~2015–2020) combining multiple datasets "
            "(including Reuters-heavy true articles and political clickbait). It does not contain current events "
            "after its collection window and cannot independently verify breaking news without real-time evidence."
        ),
    }

    audit_path = base / "welfake_audit_report.json"
    if max_rows is None:
        with open(audit_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)

    return splits, metadata


def load_and_prepare_dataset(
    dataset_dir: str | Path,
    random_seed: int = 42,
    max_rows: int | None = None,
    dataset: str = "auto",
) -> Tuple[dict, dict]:
    """
    Load either WELFake_Dataset.csv or ISOT (Fake.csv + True.csv), validate schema,
    deduplicate, remove conflicting labels, apply consistent NLP preprocessing,
    and perform stratified 70/15/15 split.
    """
    base = Path(dataset_dir)
    welfake_path = base / "WELFake_Dataset.csv"
    fake_path = base / "Fake.csv"
    true_path = base / "True.csv"

    if dataset == "welfake" or (dataset == "auto" and welfake_path.exists()):
        return load_and_prepare_welfake(base, random_seed=random_seed, max_rows=max_rows)

    if not fake_path.exists() or not true_path.exists():
        raise DatasetMissingError(
            "No supported dataset found. Place WELFake_Dataset.csv or ISOT (Fake.csv & True.csv) "
            f"inside: {base.resolve()}"
        )

    checksum = compute_files_checksum([fake_path, true_path])

    fake_df = pd.read_csv(fake_path)
    true_df = pd.read_csv(true_path)

    for name, df in [("Fake.csv", fake_df), ("True.csv", true_df)]:
        missing_cols = ISOT_REQUIRED_COLUMNS - set(df.columns)
        if missing_cols:
            raise DatasetValidationError(
                f"{name} is missing required columns: {sorted(missing_cols)}"
            )

    fake_df["label"] = 0
    true_df["label"] = 1

    raw_total = len(fake_df) + len(true_df)
    combined = pd.concat([fake_df, true_df], ignore_index=True)

    # Handle missing values
    combined["title"] = combined["title"].fillna("").astype(str)
    combined["text"] = combined["text"].fillna("").astype(str)
    combined["subject"] = combined["subject"].fillna("unknown").astype(str)
    combined["date"] = combined["date"].fillna("").astype(str)

    # Clean publisher markers and combine title + text
    combined["clean_title"] = combined["title"].map(strip_publisher_markers)
    combined["clean_text"] = combined["text"].map(strip_publisher_markers)
    combined["raw_combined"] = (combined["clean_title"] + " " + combined["clean_text"]).str.strip()

    # Drop empty rows
    combined = combined[combined["raw_combined"].str.len() >= 20].copy()

    # Normalize text for deduplication and conflict detection
    combined["processed_text"] = combined["raw_combined"].map(preprocess_text)
    if "clean_title" in combined.columns:
        combined["processed_title"] = combined["clean_title"].fillna("").astype(str).map(preprocess_text)
    else:
        combined["processed_title"] = ""
    combined = combined[combined["processed_text"].str.len() >= 10].copy()

    # Detect and drop conflicting labels (same processed text with both 0 and 1)
    label_counts = combined.groupby("processed_text")["label"].nunique()
    conflicting_texts = set(label_counts[label_counts > 1].index)
    conflicting_removed = int(combined["processed_text"].isin(conflicting_texts).sum())
    if conflicting_texts:
        combined = combined[~combined["processed_text"].isin(conflicting_texts)].copy()

    # Remove exact duplicate articles and near-duplicate fingerprints (first 12 words)
    before_dedup = len(combined)
    combined["near_dup_key"] = combined["processed_text"].map(
        lambda t: " ".join(t.split()[:12])
    )
    combined = combined.drop_duplicates(subset=["processed_text"]).drop_duplicates(
        subset=["near_dup_key"]
    ).reset_index(drop=True)
    duplicates_removed = before_dedup - len(combined)

    subject_distribution = {
        str(k): int(v) for k, v in combined["subject"].value_counts().to_dict().items()
    }

    if max_rows and len(combined) > max_rows:
        combined, _ = train_test_split(
            combined,
            train_size=max_rows,
            stratify=combined["label"],
            random_state=random_seed,
        )
        combined = combined.reset_index(drop=True)

    # Stratified 70% train, 15% validation, 15% test
    train_df, temp_df = train_test_split(
        combined,
        test_size=0.30,
        stratify=combined["label"],
        random_state=random_seed,
    )
    val_df, test_df = train_test_split(
        temp_df,
        test_size=0.50,
        stratify=temp_df["label"],
        random_state=random_seed,
    )

    fake_count = int((combined["label"] == 0).sum())
    real_count = int((combined["label"] == 1).sum())

    def _valid_titles(df_split: pd.DataFrame) -> tuple[list[str], list[int]]:
        sub = df_split[df_split["processed_title"].str.split().str.len() >= 3]
        return sub["processed_title"].tolist(), sub["label"].astype(int).tolist()

    tr_titles, tr_t_labels = _valid_titles(train_df)
    va_titles, va_t_labels = _valid_titles(val_df)
    te_titles, te_t_labels = _valid_titles(test_df)

    splits = {
        "X_train": train_df["processed_text"].tolist(),
        "y_train": train_df["label"].to_numpy(),
        "X_val": val_df["processed_text"].tolist(),
        "y_val": val_df["label"].to_numpy(),
        "X_test": test_df["processed_text"].tolist(),
        "y_test": test_df["label"].to_numpy(),
        "X_train_titles": tr_titles,
        "y_train_titles": tr_t_labels,
        "X_val_titles": va_titles,
        "y_val_titles": va_t_labels,
        "X_test_titles": te_titles,
        "y_test_titles": te_t_labels,
        "raw_test": test_df["raw_combined"].tolist(),
    }

    metadata = {
        "name": "ISOT Fake News Dataset",
        "version": f"isot-{checksum[:8]}",
        "source": "University of Victoria ISOT Research Lab (Fake.csv & True.csv)",
        "license": "Academic / Research Use",
        "publicationPeriod": "2015 - 2018",
        "checksum": checksum,
        "rawRecords": int(raw_total),
        "totalRecords": int(len(combined)),
        "duplicatesRemoved": int(duplicates_removed),
        "conflictingLabelsRemoved": int(conflicting_removed),
        "classDistribution": {
            "fake": fake_count,
            "real": real_count,
        },
        "labelMapping": {"0": "Fake", "1": "Real"},
        "subjectDistribution": subject_distribution,
        "splitInformation": {
            "randomSeed": random_seed,
            "trainSize": int(len(train_df)),
            "validationSize": int(len(val_df)),
            "testSize": int(len(test_df)),
            "ratios": {"train": 0.70, "validation": 0.15, "test": 0.15},
        },
        "limitations": (
            "Dataset consists primarily of English-language US political news from 2015-2018. "
            "Models trained on this corpus may not generalize equally to non-English articles, "
            "newer slang, or domain shifts outside political/world news."
        ),
    }
    return splits, metadata
