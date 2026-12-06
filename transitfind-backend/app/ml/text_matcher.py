import re

KNOWN_COLORS = ["black", "white", "silver", "blue", "red", "green", "brown", "grey", "gray", "yellow"]
CATEGORY_KEYWORDS = {
    "Bags": ["backpack", "bag", "laptop bag", "tote", "purse", "luggage", "suitcase", "pouch"],
    "Electronics": ["phone", "mobile", "earbuds", "airpods", "headphones", "laptop", "charger", "watch", "powerbank"],
    "Accessories": ["umbrella", "wallet", "glasses", "sunglasses", "keys", "keychain", "id card"],
    "Bottles": ["bottle", "flask", "thermos", "tumbler", "sipper"],
}

def parse_lost_description(text: str) -> dict:
    lowered = (text or "").lower()
    tokens = set(re.findall(r"\w+", lowered))
    detected_color = ""
    for color in KNOWN_COLORS:
        if color in tokens:
            detected_color = "Silver" if color in ("grey", "gray") else color.capitalize()
            break
    detected_category = ""
    for cat, kws in CATEGORY_KEYWORDS.items():
        if any(kw in lowered for kw in kws):
            detected_category = cat
            break
    return {"color": detected_color, "category": detected_category, "tokens": tokens}
