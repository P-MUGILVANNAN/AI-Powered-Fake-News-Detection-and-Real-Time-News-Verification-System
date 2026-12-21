"""
Optional DistilBERT (distilbert/distilbert-base-uncased) fine-tuning script for VerifiAI.
Note: The pretrained base model alone is NOT a fake news classifier and is never used
untrained. Fine-tuning on full WELFake (44k+ articles) requires a CUDA GPU (~15-25 min)
or substantial CPU time. If hardware cannot support fine-tuning, keep DistilBERT optional
and rely on the validated TF-IDF + LR/NB/PA + NLI pipeline.

Usage (GPU recommended):
    cd backend
    .\\venv\\Scripts\\python.exe -m ml.train_distilbert --version v2 --epochs 2 --batch-size 16
"""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import torch
from sklearn.metrics import accuracy_score, f1_score
from torch.utils.data import DataLoader, Dataset
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from config import Config
from ml.dataset_loader import load_and_prepare_dataset

BASE_MODEL = "distilbert/distilbert-base-uncased"


class NewsTextDataset(Dataset):
    def __init__(self, texts: list[str], labels: list[int], tokenizer, max_length: int = 256):
        self.texts = texts
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_length = max_length

    def __len__(self) -> int:
        return len(self.texts)

    def __getitem__(self, idx: int) -> dict:
        enc = self.tokenizer(
            self.texts[idx],
            truncation=True,
            padding="max_length",
            max_length=self.max_length,
            return_tensors="pt",
        )
        return {
            "input_ids": enc["input_ids"].squeeze(0),
            "attention_mask": enc["attention_mask"].squeeze(0),
            "labels": torch.tensor(int(self.labels[idx]), dtype=torch.long),
        }


def train_distilbert(
    dataset_dir: str | Path,
    model_dir: str | Path,
    version: str = "v2",
    epochs: int = 2,
    batch_size: int = 16,
    lr: float = 2e-5,
    max_rows: int | None = None,
    patience: int = 1,
) -> dict:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[VerifiAI DistilBERT] Device={device} (CUDA available: {torch.cuda.is_available()})")
    if device.type == "cpu":
        print(
            "[VerifiAI DistilBERT] WARNING: Training DistilBERT on CPU is slow for full datasets. "
            "Use --max-rows or run on a CUDA GPU for full-corpus fine-tuning."
        )

    splits, ds_meta = load_and_prepare_dataset(dataset_dir, random_seed=42, max_rows=max_rows)
    tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL)
    model = AutoModelForSequenceClassification.from_pretrained(
        BASE_MODEL,
        num_labels=2,
        id2label={0: "Fake", 1: "Real"},
        label2id={"Fake": 0, "Real": 1},
    ).to(device)

    train_ds = NewsTextDataset(splits["X_train"], list(splits["y_train"]), tokenizer)
    val_ds = NewsTextDataset(splits["X_val"], list(splits["y_val"]), tokenizer)
    test_ds = NewsTextDataset(splits["X_test"], list(splits["y_test"]), tokenizer)

    train_loader = DataLoader(train_ds, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=batch_size)
    test_loader = DataLoader(test_ds, batch_size=batch_size)

    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=0.01)
    out_dir = Path(model_dir) / version / "distilbert"
    out_dir.mkdir(parents=True, exist_ok=True)

    best_val_f1 = -1.0
    no_improve = 0

    for epoch in range(1, epochs + 1):
        model.train()
        for batch in train_loader:
            optimizer.zero_grad()
            outputs = model(
                input_ids=batch["input_ids"].to(device),
                attention_mask=batch["attention_mask"].to(device),
                labels=batch["labels"].to(device),
            )
            outputs.loss.backward()
            optimizer.step()

        model.eval()
        val_preds, val_true = [], []
        with torch.no_grad():
            for batch in val_loader:
                logits = model(
                    input_ids=batch["input_ids"].to(device),
                    attention_mask=batch["attention_mask"].to(device),
                ).logits
                val_preds.extend(torch.argmax(logits, dim=-1).cpu().tolist())
                val_true.extend(batch["labels"].tolist())

        val_f1 = float(f1_score(val_true, val_preds, average="macro"))
        print(f"  Epoch {epoch}/{epochs} -> Val Macro-F1: {val_f1:.4f}")
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            no_improve = 0
            model.save_pretrained(out_dir)
            tokenizer.save_pretrained(out_dir)
        else:
            no_improve += 1
            if no_improve >= patience:
                print("  Early stopping triggered.")
                break

    # Evaluate best checkpoint on independent test set
    best_model = AutoModelForSequenceClassification.from_pretrained(out_dir).to(device)
    best_model.eval()
    test_preds, test_true = [], []
    with torch.no_grad():
        for batch in test_loader:
            logits = best_model(
                input_ids=batch["input_ids"].to(device),
                attention_mask=batch["attention_mask"].to(device),
            ).logits
            test_preds.extend(torch.argmax(logits, dim=-1).cpu().tolist())
            test_true.extend(batch["labels"].tolist())

    meta = {
        "baseModel": BASE_MODEL,
        "trainedAt": datetime.now(timezone.utc).isoformat(),
        "device": str(device),
        "datasetVersion": ds_meta["version"],
        "bestValMacroF1": round(best_val_f1, 4),
        "testAccuracy": round(float(accuracy_score(test_true, test_preds)), 4),
        "testMacroF1": round(float(f1_score(test_true, test_preds, average="macro")), 4),
    }
    with open(out_dir / "distilbert_metadata.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)
    print(f"[VerifiAI DistilBERT] Saved checkpoint to {out_dir} | Test Acc: {meta['testAccuracy']}")
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Optional DistilBERT fine-tuning for VerifiAI.")
    parser.add_argument("--version", default="v2")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--max-rows", type=int, default=None)
    args = parser.parse_args()
    train_distilbert(
        Config.DATASET_DIR,
        Config.MODEL_DIR,
        version=args.version,
        epochs=args.epochs,
        batch_size=args.batch_size,
        max_rows=args.max_rows,
    )
