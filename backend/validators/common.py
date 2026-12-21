"""Shared input validators for VerifiAI."""

import re
from typing import Tuple

EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
ASCII_LETTER_REGEX = re.compile(r"[A-Za-z]")


def validate_email(email: str) -> Tuple[bool, str]:
    """Validate and normalize email format."""
    if not email or not isinstance(email, str):
        return False, "Email is required."
    normalized = email.strip().lower()
    if len(normalized) > 254 or not EMAIL_REGEX.match(normalized):
        return False, "Please provide a valid email address."
    return True, normalized


def validate_password_strength(password: str) -> Tuple[bool, str]:
    """Validate password complexity (>= 8 chars, upper, lower, digit)."""
    if not password or not isinstance(password, str):
        return False, "Password is required."
    if len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must not exceed 128 characters."
    if not re.search(r"[A-Z]", password):
        return False, "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return False, "Password must contain at least one lowercase letter."
    if not re.search(r"[0-9]", password):
        return False, "Password must contain at least one number."
    return True, ""


def validate_english_news_text(text: str, min_chars: int = 15, max_chars: int = 50000) -> Tuple[bool, str]:
    """
    Validate news text length and basic English character ratio.
    Rejects empty, too short, oversized, or non-Latin script inputs clearly.
    """
    if not text or not isinstance(text, str):
        return False, "News content is required."
    cleaned = text.strip()
    if len(cleaned) < min_chars:
        return False, f"News content must be at least {min_chars} characters long."
    if len(cleaned) > max_chars:
        return False, f"News content must not exceed {max_chars} characters."

    letters = [ch for ch in cleaned if ch.isalpha()]
    if len(letters) < 5:
        return False, "News content must contain readable alphabetic text."
    ascii_letters = ASCII_LETTER_REGEX.findall(cleaned)
    ratio = len(ascii_letters) / max(1, len(letters))
    if ratio < 0.70:
        return (
            False,
            "The current models are trained on English-language news. This input is outside the validated model scope.",
        )
    return True, ""


def assess_input_quality(raw_text: str, processed_text: str, vocabulary: set[str] | None = None) -> list[str]:
    """
    Evaluate submitted article quality (length, repetition, numbers-only, vocabulary coverage)
    and return transparent user-facing warnings without blocking valid analysis.
    """
    warnings: list[str] = []
    raw_words = [w for w in (raw_text or "").strip().split() if w]
    proc_tokens = [t for t in (processed_text or "").split() if t]

    if len(raw_words) < 25:
        warnings.append(
            "This article contains limited text. AI prediction reliability may be reduced."
        )

    if proc_tokens:
        unique_ratio = len(set(proc_tokens)) / len(proc_tokens)
        if len(proc_tokens) >= 10 and unique_ratio < 0.30:
            warnings.append(
                "Input contains excessive repeated words, which may distort TF-IDF classification."
            )

        alpha_tokens = [t for t in proc_tokens if any(c.isalpha() for c in t)]
        if not alpha_tokens:
            warnings.append("Input contains primarily numbers without descriptive text.")

        if vocabulary:
            known = sum(1 for t in set(proc_tokens) if t in vocabulary)
            coverage = known / max(1, len(set(proc_tokens)))
            if coverage < 0.25:
                warnings.append(
                    "The submitted news differs substantially from the model's training vocabulary."
                )

    return warnings


def parse_pagination_args(args, default_limit: int = 10, max_limit: int = 100) -> Tuple[int, int]:
    """Extract safe page and limit query parameters."""
    try:
        page = max(1, int(args.get("page", 1)))
    except (TypeError, ValueError):
        page = 1
    try:
        limit = min(max_limit, max(1, int(args.get("limit", default_limit))))
    except (TypeError, ValueError):
        limit = default_limit
    return page, limit
