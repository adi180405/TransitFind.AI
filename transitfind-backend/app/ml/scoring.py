import re
from datetime import datetime

STOPWORDS = {
    "the", "and", "with", "for", "from", "that", "this", "have", "has", "had", "was", "were",
    "are", "but", "not", "you", "your", "can", "its", "near", "left", "lost", "found", "item",
}


def _tokens(text: str) -> set:
    return {t for t in re.findall(r"\w+", text.lower()) if len(t) > 2 and t not in STOPWORDS}


def compute_text_similarity(query_text: str, item_text: str) -> float:
    if not query_text or not item_text:
        return 0.0
    q_tokens = _tokens(query_text)
    i_tokens = _tokens(item_text)
    if not q_tokens or not i_tokens:
        return 0.0
    return len(q_tokens.intersection(i_tokens)) / max(len(q_tokens), 1)

def compute_hybrid_score(
    visual_sim: float = 0.0,
    text_sim: float = 0.0,
    station_match: bool = False,
    mode_match: bool = False,
    color_match: bool = False,
    date_str: str = ""
) -> int:
    content_score = max(visual_sim, text_sim) if visual_sim > 0 else text_sim
    if visual_sim > 0 and text_sim > 0:
        content_score = (0.70 * visual_sim) + (0.30 * text_sim)

    context_score = (0.55 if station_match else 0.0) + (0.25 if mode_match else 0.0) + (0.20 if color_match else 0.0)
    time_score = 0.75
    if date_str:
        try:
            dt = datetime.strptime(date_str, "%Y-%m-%d")
            days_diff = abs((datetime.utcnow() - dt).days)
            time_score = max(0.2, 1.0 - (days_diff * 0.08))
        except ValueError:
            pass

    total = (0.50 * content_score) + (0.30 * context_score) + (0.20 * time_score)
    return int(round(max(5, min(99, total * 100))))
