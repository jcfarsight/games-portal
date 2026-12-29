"""Turns the official age ratings Steam holds into a few plain lines."""

# In the order they matter to someone in New Zealand.
BOARDS = (
    ("nzoflc", "New Zealand"),
    ("oflc", "Australia"),
    ("steam_australia", "Australia (Steam's own)"),
    ("pegi", "Europe (PEGI)"),
    ("esrb", "North America (ESRB)"),
)

_ESRB = {
    "e": "Everyone",
    "e10": "Everyone 10+",
    "e10+": "Everyone 10+",
    "t": "Teen",
    "m": "Mature 17+",
    "ao": "Adults only 18+",
    "rp": "Rating pending",
}


def summarise(ratings):
    lines = []
    for board, label in BOARDS:
        entry = ratings.get(board)
        if not isinstance(entry, dict) or not entry.get("rating"):
            continue
        rating = str(entry["rating"]).strip()[:20]
        if board == "esrb":
            rating = _ESRB.get(rating.lower(), rating.upper())
        else:
            rating = rating.upper()
        reasons = [
            " ".join(reason.split())[:80]
            for reason in str(entry.get("descriptors") or "").replace(";", "\n").splitlines()
            if reason.strip()
        ]
        lines.append({"board": label, "rating": rating, "reasons": reasons[:12]})
    return lines
