"""Simple keyword-based sentiment detection for Reddit mentions."""

NEGATIVE_WORDS: list[str] = [
    "scam", "terrible", "worst", "horrible", "rip off", "ripoff",
    "never buy", "avoid", "complaint", "lawsuit", "refund",
    "damaged", "broken", "disappointed", "false advertising",
]

POSITIVE_WORDS: list[str] = [
    "love", "amazing", "great", "recommend", "best",
    "excellent", "happy", "perfect", "thank",
]


def analyze_sentiment(text: str) -> str:
    """Return 'urgent', 'positive', or 'neutral' based on keyword matching."""
    lower = text.lower()
    for word in NEGATIVE_WORDS:
        if word in lower:
            return "urgent"
    for word in POSITIVE_WORDS:
        if word in lower:
            return "positive"
    return "neutral"
