"""
Reusable NLP preprocessing pipeline shared across training and inference.
Preserves negation, numbers, and dates while normalizing HTML, URLs, and case.
"""

import html
import re
import unicodedata
from collections import Counter
from typing import List

import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# Negation words preserved to avoid flipping claim polarity
NEGATION_WORDS = {
    "no",
    "not",
    "nor",
    "never",
    "neither",
    "none",
    "nobody",
    "nothing",
    "nowhere",
    "hardly",
    "scarcely",
    "barely",
    "cannot",
    "cant",
    "can't",
    "don't",
    "dont",
    "didn't",
    "didnt",
    "doesn't",
    "doesnt",
    "won't",
    "wont",
    "wouldn't",
    "wouldnt",
    "shouldn't",
    "shouldnt",
    "couldn't",
    "couldnt",
    "isn't",
    "isnt",
    "aren't",
    "arent",
    "wasn't",
    "wasnt",
    "weren't",
    "werent",
    "hasn't",
    "hasnt",
    "haven't",
    "havent",
    "hadn't",
    "hadnt",
}

DEFAULT_ENGLISH_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "by", "for", "from",
    "has", "have", "he", "her", "his", "i", "in", "is", "it", "its", "of",
    "on", "or", "our", "she", "that", "the", "their", "them", "they", "this",
    "to", "was", "we", "were", "will", "with", "you", "your",
}

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_WHITESPACE_RE = re.compile(r"\s+")

_STOPWORDS_CACHE = None
_LEMMATIZER_CACHE = None


def _get_stopwords() -> set[str]:
    global _STOPWORDS_CACHE
    if _STOPWORDS_CACHE is not None:
        return _STOPWORDS_CACHE
    try:
        words = set(stopwords.words("english")) - NEGATION_WORDS
    except Exception:
        words = DEFAULT_ENGLISH_STOPWORDS - NEGATION_WORDS
    _STOPWORDS_CACHE = words
    return _STOPWORDS_CACHE


def _get_lemmatizer():
    global _LEMMATIZER_CACHE
    if _LEMMATIZER_CACHE is not None:
        return _LEMMATIZER_CACHE
    try:
        lemmatizer = WordNetLemmatizer()
        lemmatizer.lemmatize("news")
        _LEMMATIZER_CACHE = lemmatizer
    except Exception:
        _LEMMATIZER_CACHE = False
    return _LEMMATIZER_CACHE


def preprocess_text(text: str) -> str:
    """
    Normalize, tokenize, remove non-negation stopwords, and lemmatize text.
    Reproducible and identical between training and inference.
    """
    if not text or not isinstance(text, str):
        return ""

    # 1. HTML decode & tag removal
    cleaned = html.unescape(text)
    cleaned = _HTML_TAG_RE.sub(" ", cleaned)

    # 2. Unicode normalization & lowercase
    cleaned = unicodedata.normalize("NFKC", cleaned).lower()

    # 3. URL removal
    cleaned = _URL_RE.sub(" ", cleaned)

    # 4. Whitespace normalization
    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()

    # 5. Tokenization preserving alphanumeric tokens, numbers, and contractions
    tokens = _TOKEN_RE.findall(cleaned)

    stop_words = _get_stopwords()
    lemmatizer = _get_lemmatizer()

    processed_tokens: List[str] = []
    for token in tokens:
        if len(token) == 1 and not token.isdigit():
            continue
        if token in stop_words:
            continue
        if lemmatizer and token.isalpha():
            token = lemmatizer.lemmatize(token)
        processed_tokens.append(token)

    return " ".join(processed_tokens)


def analyze_nlp_features(raw_text: str, processed_text: str, top_n: int = 12) -> dict:
    """Extract transparent NLP summary metrics for the analysis result panel."""
    raw_words = [w for w in re.split(r"\s+", (raw_text or "").strip()) if w]
    proc_tokens = [t for t in (processed_text or "").split() if t]
    counts = Counter(proc_tokens)
    important_terms = [
        {"term": term, "frequency": freq}
        for term, freq in counts.most_common(top_n)
    ]
    return {
        "originalWordCount": len(raw_words),
        "processedWordCount": len(proc_tokens),
        "uniqueTermCount": len(counts),
        "importantTerms": important_terms,
        "note": (
            "Extracted terms represent statistical NLP signals used by TF-IDF, "
            "not independent proof that a claim is true or false."
        ),
    }
