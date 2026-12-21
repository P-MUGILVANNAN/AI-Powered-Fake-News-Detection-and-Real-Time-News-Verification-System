"""
Reproducible dataset preparation CLI for VerifiAI.
Preserves raw datasets, validates labels, cleans & deduplicates articles,
writes processed/split artifacts and metadata JSON under backend/datasets/.

Usage:
    cd backend
    .\\venv\\Scripts\\python.exe -m ml.prepare_dataset --dataset welfake
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from config import Config
from ml.dataset_loader import DatasetMissingError, load_and_prepare_dataset


def prepare_dataset_artifacts(dataset_dir: str | Path, dataset: str = "auto") -> dict:
    base = Path(dataset_dir)
    raw_dir = base / "raw"
    processed_dir = base / "processed"
    splits_dir = base / "splits"
    metadata_dir = base / "metadata"
    for d in (raw_dir, processed_dir, splits_dir, metadata_dir):
        d.mkdir(parents=True, exist_ok=True)

    # Support datasets placed in either datasets/ or datasets/raw/
    effective_dir = base
    if not (base / "WELFake_Dataset.csv").exists() and (raw_dir / "WELFake_Dataset.csv").exists():
        effective_dir = raw_dir

    splits, metadata = load_and_prepare_dataset(effective_dir, random_seed=42, dataset=dataset)
    metadata["preparedAt"] = datetime.now(timezone.utc).isoformat()
    metadata["directories"] = {
        "raw": str(raw_dir.resolve()),
        "processed": str(processed_dir.resolve()),
        "splits": str(splits_dir.resolve()),
        "metadata": str(metadata_dir.resolve()),
    }

    slug = "welfake" if "WELFake" in metadata.get("name", "") else "isot"
    for split_name, x_key, y_key in [
        ("train", "X_train", "y_train"),
        ("val", "X_val", "y_val"),
        ("test", "X_test", "y_test"),
    ]:
        pd.DataFrame({"processed_text": splits[x_key], "label": splits[y_key]}).to_csv(
            splits_dir / f"{slug}_{split_name}.csv", index=False, encoding="utf-8"
        )

    cleaned_src = effective_dir / "WELFake_cleaned.csv"
    if cleaned_src.exists():
        df_clean = pd.read_csv(cleaned_src)
        df_clean.to_csv(processed_dir / "WELFake_cleaned.csv", index=False, encoding="utf-8")

    meta_path = metadata_dir / f"{slug}_metadata.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    print(f"[VerifiAI Dataset] Prepared {metadata['name']} ({metadata['totalRecords']} records)")
    print(f"[VerifiAI Dataset] Metadata saved to {meta_path}")
    print(f"[VerifiAI Dataset] Splits saved to {splits_dir}")
    return metadata


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare and validate VerifiAI datasets.")
    parser.add_argument("--dataset", default="auto", choices=["auto", "welfake", "isot"])
    args = parser.parse_args()
    try:
        prepare_dataset_artifacts(Config.DATASET_DIR, dataset=args.dataset)
    except DatasetMissingError as err:
        print(f"ERROR: {err}")
        raise SystemExit(1)
