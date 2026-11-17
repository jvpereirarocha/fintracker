import unicodedata


def normalize_search_text(text: str) -> str:
    """Lowercase, accent-free, single-spaced text, so "ITAÚ" and "itau" compare equal"""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(without_accents.lower().split())
