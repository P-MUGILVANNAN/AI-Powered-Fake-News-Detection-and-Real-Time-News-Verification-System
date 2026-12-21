"""
Local Joblib model registry loader with SHA-256 integrity verification.
Loads trusted trained pipelines into memory at startup; never trains per request.
"""

import hashlib
import json
import logging
from pathlib import Path
from typing import Any, Optional

import joblib

logger = logging.getLogger(__name__)


def _sha256_file(path: Path) -> str:
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


class ModelRegistryManager:
    """Manages loading, querying, and switching versioned Joblib models."""

    def __init__(self, model_dir: str | Path):
        self.model_dir = Path(model_dir)
        self.registry_path = self.model_dir / "registry.json"
        self.registry: dict = {"activeVersion": None, "activeAlgorithm": None, "versions": {}}
        self.loaded_models: dict[str, dict[str, Any]] = {}
        self.load_registry()

    def load_registry(self) -> None:
        """Read registry.json and load active version pipelines into memory."""
        self.loaded_models = {}
        if not self.registry_path.exists():
            logger.info("No model registry found at %s. Models unavailable until trained.", self.registry_path)
            self.registry = {"activeVersion": None, "activeAlgorithm": None, "versions": {}}
            return

        try:
            with open(self.registry_path, "r", encoding="utf-8") as f:
                self.registry = json.load(f)
        except Exception as exc:
            logger.error("Failed to read model registry: %s", exc)
            self.registry = {"activeVersion": None, "activeAlgorithm": None, "versions": {}}
            return

        active_version = self.registry.get("activeVersion")
        if active_version:
            self._load_version_models(active_version)

    def _load_version_models(self, version: str) -> None:
        version_meta = (self.registry.get("versions") or {}).get(version)
        if not version_meta:
            return
        self.loaded_models[version] = {}
        for algo_key, model_info in (version_meta.get("models") or {}).items():
            artifact_rel = model_info.get("artifactPath")
            if not artifact_rel:
                continue
            artifact_path = (self.model_dir / artifact_rel).resolve()
            if not artifact_path.exists():
                logger.warning("Missing model artifact: %s", artifact_path)
                continue
            expected_checksum = model_info.get("checksum")
            if expected_checksum and _sha256_file(artifact_path) != expected_checksum:
                logger.error("Checksum mismatch for %s! Refusing to load untrusted artifact.", artifact_path)
                continue
            try:
                self.loaded_models[version][algo_key] = joblib.load(artifact_path)
            except Exception as exc:
                logger.error("Failed loading %s: %s", artifact_path, exc)

    def is_available(self) -> bool:
        """Return True if at least one trained model in active version is loaded."""
        active_v = self.registry.get("activeVersion")
        if not active_v:
            return False
        return bool(self.loaded_models.get(active_v))

    def get_active_info(self) -> Optional[dict]:
        """Return active version and algorithm metadata."""
        active_v = self.registry.get("activeVersion")
        if not active_v:
            return None
        v_meta = (self.registry.get("versions") or {}).get(active_v)
        if not v_meta:
            return None
        return {
            "version": active_v,
            "activeAlgorithm": self.registry.get("activeAlgorithm"),
            "trainedAt": v_meta.get("trainedAt"),
            "datasetVersion": v_meta.get("datasetVersion"),
            "availableAlgorithms": list((self.loaded_models.get(active_v) or {}).keys()),
        }

    def get_pipeline(self, algorithm: str = "best", version: Optional[str] = None) -> tuple[Any, str, str, bool]:
        """
        Return (pipeline, resolved_algorithm, resolved_version, supports_probability).
        Raises RuntimeError if no trained models are available.
        """
        target_version = version or self.registry.get("activeVersion")
        if not target_version:
            raise RuntimeError("No trained ML models are currently available.")

        if target_version not in self.loaded_models:
            self._load_version_models(target_version)

        version_models = self.loaded_models.get(target_version) or {}
        if not version_models:
            raise RuntimeError(f"Model artifacts for version '{target_version}' are unavailable.")

        resolved_algo = (
            self.registry.get("activeAlgorithm")
            if algorithm in {"best", "ensemble"}
            else algorithm
        )
        if resolved_algo not in version_models:
            raise RuntimeError(f"Algorithm '{resolved_algo}' is not available in version '{target_version}'.")

        v_meta = self.registry["versions"][target_version]
        supports_prob = bool(
            v_meta.get("models", {}).get(resolved_algo, {}).get("supportsProbability", False)
        )
        return version_models[resolved_algo], resolved_algo, target_version, supports_prob

    def get_all_loaded_for_comparison(self, version: Optional[str] = None) -> list[tuple[str, Any, bool, str]]:
        """Return list of (algo_key, pipeline, supports_prob, display_name) for active version."""
        target_version = version or self.registry.get("activeVersion")
        if not target_version:
            return []
        if target_version not in self.loaded_models:
            self._load_version_models(target_version)
        version_models = self.loaded_models.get(target_version) or {}
        v_meta = (self.registry.get("versions") or {}).get(target_version, {})
        results = []
        for algo_key, pipeline in version_models.items():
            m_info = (v_meta.get("models") or {}).get(algo_key, {})
            results.append(
                (
                    algo_key,
                    pipeline,
                    bool(m_info.get("supportsProbability", False)),
                    m_info.get("modelName", algo_key),
                )
            )
        return results

    def get_metrics_summary(self) -> Optional[dict]:
        """Return evaluation metrics for the active version."""
        active_v = self.registry.get("activeVersion")
        if not active_v:
            return None
        v_meta = (self.registry.get("versions") or {}).get(active_v)
        if not v_meta:
            return None
        return {
            "version": active_v,
            "activeAlgorithm": self.registry.get("activeAlgorithm"),
            "trainedAt": v_meta.get("trainedAt"),
            "datasetVersion": v_meta.get("datasetVersion"),
            "metrics": v_meta.get("metrics", {}),
            "ensembleMetrics": v_meta.get("ensembleMetrics"),
        }

    def list_versions(self) -> list[dict]:
        """Return all registered model versions with file availability checks."""
        active_v = self.registry.get("activeVersion")
        active_algo = self.registry.get("activeAlgorithm")
        items = []
        for v_name, v_meta in (self.registry.get("versions") or {}).items():
            for algo_key, m_info in (v_meta.get("models") or {}).items():
                artifact_path = self.model_dir / m_info.get("artifactPath", "")
                items.append(
                    {
                        "id": f"{v_name}:{algo_key}",
                        "version": v_name,
                        "algorithm": algo_key,
                        "modelName": m_info.get("modelName", algo_key),
                        "datasetVersion": v_meta.get("datasetVersion"),
                        "trainedAt": v_meta.get("trainedAt"),
                        "isActive": (v_name == active_v and algo_key == active_algo),
                        "fileAvailable": artifact_path.exists(),
                        "supportsProbability": m_info.get("supportsProbability", False),
                        "metrics": (v_meta.get("metrics") or {}).get(algo_key, {}),
                    }
                )
        return items

    def activate_version(self, version: str, algorithm: Optional[str] = None) -> tuple[bool, str]:
        """Activate an existing validated model version (and optional algorithm)."""
        v_meta = (self.registry.get("versions") or {}).get(version)
        if not v_meta:
            return False, f"Model version '{version}' does not exist."
        target_algo = algorithm or v_meta.get("bestAlgorithm") or "logistic_regression"
        if target_algo not in (v_meta.get("models") or {}):
            return False, f"Algorithm '{target_algo}' not found in version '{version}'."

        artifact_path = self.model_dir / v_meta["models"][target_algo]["artifactPath"]
        if not artifact_path.exists():
            return False, f"Model artifact file is missing for {version}/{target_algo}."

        self.registry["activeVersion"] = version
        self.registry["activeAlgorithm"] = target_algo
        with open(self.registry_path, "w", encoding="utf-8") as f:
            json.dump(self.registry, f, indent=2)
        self._load_version_models(version)
        return True, f"Activated {target_algo} ({version})."
