"""Offline classification of labelled report records."""

def classify(row):
    """Return 'invalid', 'inconclusive', 'unscored', or 'scored'."""
    if row.get("verdict") not in {"chain", "single-gadget", "no-chain", "no-flow"}:
        return "invalid"
    if str(row["returncode"]) != "0":
        return "invalid"
    if not {"baseline", "full-set"}.issubset(row.get("rounds", "").split("|")):
        return "invalid"
    if row["verdict"] == "no-flow" and row["coverage_gaps"]:
        return "inconclusive"
    if (row.get("expected") not in ("positive", "negative")
            or not all(row.get(k, "").strip() for k in ("reviewer", "evidence"))):
        return "unscored"
    return "scored"


def outcome(row):
    """For a scored row, return 'tp', 'fp', 'fn', or 'tn'. Otherwise None."""
    if classify(row) != "scored":
        return None
    predicted_chain = row["verdict"] == "chain"
    if row["expected"] == "positive":
        return "tp" if predicted_chain else "fn"
    return "fp" if predicted_chain else "tn"


def score(rows):
    """Aggregate rows into the scorecard counts.

    Returns per-category totals, a confusion matrix, and precision/recall.
    Recall is None (unavailable) when there are no scored positives, never
    silently 0. Duplicate (mode, fixture) pairs are reported and excluded after the first row.
    """
    counts = {"invalid": 0, "inconclusive": 0, "unscored": 0, "scored": 0}
    matrix = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    duplicates = []
    false_positives = []
    seen = set()
    for row in rows:
        key = (row["mode"], row["fixture"])
        if key in seen:
            duplicates.append(key)
            continue
        seen.add(key)
        category = classify(row)
        counts[category] += 1
        result = outcome(row)
        if result:
            matrix[result] += 1
            if result == "fp":
                false_positives.append(key)
    scored_total = sum(matrix.values())
    precision = None
    recall = None
    if matrix["tp"] + matrix["fp"] > 0:
        precision = matrix["tp"] / (matrix["tp"] + matrix["fp"])
    if matrix["tp"] + matrix["fn"] > 0:
        recall = matrix["tp"] / (matrix["tp"] + matrix["fn"])
    negatives = matrix["fp"] + matrix["tn"]
    return {
        "false_positive_rate": matrix["fp"] / negatives if negatives else None,
        "false_positives": false_positives,
        "counts": counts,
        "matrix": matrix,
        "scored_total": scored_total,
        "precision": precision,
        "recall": recall,
        "duplicates": duplicates,
    }
