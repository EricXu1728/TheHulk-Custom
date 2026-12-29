"""Offline classification of labelled report records."""

import math


def wilson_interval(successes, total, z=1.96):
    """Wilson score interval for a binomial proportion.

    Returns ``(low, high)`` or ``None`` when ``total`` is zero, so an
    unavailable rate stays unavailable instead of collapsing to 0. Used for
    every reported percentage so the small sample sizes are visible.
    """
    if total == 0:
        return None
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    spread = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return (max(0.0, centre - spread), min(1.0, centre + spread))


def classify(row):
    """Return 'invalid', 'inconclusive', 'unscored', or 'scored'."""
    if row.get("verdict") not in {"chain", "single-gadget", "no-chain", "no-flow"}:
        return "invalid"
    if str(row["returncode"]) != "0":
        return "invalid"
    if not {"baseline", "full-set"}.issubset(row.get("rounds", "").split("|")):
        return "invalid"
    if row.get("validity", "valid") != "valid":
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

    Returns per-category totals, a confusion matrix, precision/recall, the
    false-positive rate, and — for every reported percentage — its denominator
    and a Wilson 95% confidence interval. Recall and the false-positive rate
    are None (unavailable) when their denominator is zero, never silently 0.
    Duplicate (mode, fixture) pairs are reported and excluded after the first
    row. A row whose ``validity`` is not ``"valid"`` is invalid, so a
    malformed experiment is never counted as a successful negative.
    """
    counts = {"invalid": 0, "inconclusive": 0, "unscored": 0, "scored": 0}
    matrix = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    duplicates = []
    false_positives = []
    false_negatives = []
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
            elif result == "fn":
                false_negatives.append(key)
    scored_total = sum(matrix.values())

    def ratio(numerator, denominator):
        return (numerator / denominator) if denominator else None

    precision = ratio(matrix["tp"], matrix["tp"] + matrix["fp"])
    recall = ratio(matrix["tp"], matrix["tp"] + matrix["fn"])
    negatives = matrix["fp"] + matrix["tn"]
    false_positive_rate = ratio(matrix["fp"], negatives)

    return {
        "false_positive_rate": false_positive_rate,
        "false_positive_rate_denominator": negatives,
        "false_positive_rate_ci95": wilson_interval(matrix["fp"], negatives),
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "precision": precision,
        "precision_denominator": matrix["tp"] + matrix["fp"],
        "precision_ci95": wilson_interval(matrix["tp"], matrix["tp"] + matrix["fp"]),
        "recall": recall,
        "recall_denominator": matrix["tp"] + matrix["fn"],
        "recall_ci95": wilson_interval(matrix["tp"], matrix["tp"] + matrix["fn"]),
        "counts": counts,
        "matrix": matrix,
        "scored_total": scored_total,
        "duplicates": duplicates,
    }
