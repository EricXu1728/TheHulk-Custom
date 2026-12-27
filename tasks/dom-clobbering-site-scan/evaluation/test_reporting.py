#!/usr/bin/env python3
"""Independent tests for the evaluation reporting rules.

Synthetic records only: no browser, no proxy, no saved reports. Each test is
one assertion about how a row is classified and how the resulting totals are
computed, following the table in ../EVALUATION.md section 2.

Classification priority (first match wins):

    invalid        missing round, missing verdict, or failed process
    inconclusive   no-flow verdict carrying a coverage gap
    unscored       no independent expected label
    scored         everything else -> true/false positive/negative

Run with:

    python3 -m unittest discover -s evaluation -p 'test_*.py'
"""

import csv
import io
import unittest

CONCLUSIVE_NEGATIVES = {"no-chain", "single-gadget"}
ALL_NEGATIVES = CONCLUSIVE_NEGATIVES | {"no-flow"}


def record(mode="seeded", fixture="chain_x.html", verdict="chain",
           rounds=("baseline", "full-set"), returncode=0,
           coverage_gaps=(), expected=None, evidence="manual source reading",
           reviewer="reviewer"):
    """Build one synthetic report row. Override fields via keyword args."""
    return {
        "mode": mode,
        "fixture": fixture,
        "verdict": verdict or "",
        "returncode": str(returncode),
        "rounds": "|".join(rounds),
        "coverage_gaps": "|".join(coverage_gaps),
        "expected": expected or "",
        "evidence": evidence,
        "reviewer": reviewer,
    }


def classify(row):
    """Return 'invalid', 'inconclusive', 'unscored', or 'scored'."""
    if not row["verdict"]:
        return "invalid"
    if str(row["returncode"]) != "0":
        return "invalid"
    if not row["rounds"]:
        return "invalid"
    if row["verdict"] == "no-flow" and row["coverage_gaps"]:
        return "inconclusive"
    if row["expected"] not in ("positive", "negative"):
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
    silently 0. Duplicate (mode, fixture) pairs are reported, not dropped.
    """
    counts = {"invalid": 0, "inconclusive": 0, "unscored": 0, "scored": 0}
    matrix = {"tp": 0, "fp": 0, "fn": 0, "tn": 0}
    duplicates = []
    seen = set()
    for row in rows:
        key = (row["mode"], row["fixture"])
        if key in seen:
            duplicates.append(key)
        seen.add(key)
        category = classify(row)
        counts[category] += 1
        result = outcome(row)
        if result:
            matrix[result] += 1
    scored_total = sum(matrix.values())
    precision = None
    recall = None
    if matrix["tp"] + matrix["fp"] > 0:
        precision = matrix["tp"] / (matrix["tp"] + matrix["fp"])
    if matrix["tp"] + matrix["fn"] > 0:
        recall = matrix["tp"] / (matrix["tp"] + matrix["fn"])
    return {
        "counts": counts,
        "matrix": matrix,
        "scored_total": scored_total,
        "precision": precision,
        "recall": recall,
        "duplicates": duplicates,
    }


def load_rows(csv_text):
    """Parse report CSV text into row dicts."""
    reader = csv.DictReader(io.StringIO(csv_text))
    return [dict(row) for row in reader]


CSV_HEADER = ("mode,fixture,verdict,returncode,rounds,coverage_gaps,"
              "expected,evidence,reviewer")


def to_csv(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()
def to_csv(rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


class TestClassification(unittest.TestCase):
    """The ten scenarios from EVALUATION.md section 2."""

    def test_reviewed_positive_chain_verdict_is_true_positive(self):
        row = record(verdict="chain", expected="positive")
        self.assertEqual(outcome(row), "tp")

    def test_reviewed_negative_chain_verdict_is_false_positive(self):
        row = record(verdict="chain", expected="negative")
        self.assertEqual(outcome(row), "fp")

    def test_reviewed_positive_conclusive_negative_is_false_negative(self):
        row = record(verdict="single-gadget", expected="positive")
        self.assertEqual(outcome(row), "fn")
        row2 = record(verdict="no-chain", expected="positive")
        self.assertEqual(outcome(row2), "fn")

    def test_reviewed_negative_conclusive_negative_is_true_negative(self):
        row = record(verdict="no-chain", expected="negative")
        self.assertEqual(outcome(row), "tn")
        row2 = record(verdict="single-gadget", expected="negative")
        self.assertEqual(outcome(row2), "tn")

    def test_no_flow_with_coverage_gap_is_inconclusive(self):
        row = record(verdict="no-flow", coverage_gaps=("stageC.path",),
                     expected="positive")
        self.assertEqual(classify(row), "inconclusive")
        self.assertIsNone(outcome(row))

    def test_missing_round_verdict_or_failed_process_is_invalid(self):
        self.assertEqual(classify(record(rounds=())), "invalid")
        self.assertEqual(classify(record(verdict="")), "invalid")
        self.assertEqual(classify(record(returncode=1)), "invalid")
        # Invalid outranks everything: even a labelled positive is invalid.
        self.assertEqual(classify(record(verdict="", expected="positive")),
                         "invalid")

    def test_no_label_is_unscored_but_retained(self):
        row = record(verdict="chain", expected="")
        self.assertEqual(classify(row), "unscored")
        self.assertIsNone(outcome(row))
        result = score([row])
        self.assertEqual(result["counts"]["unscored"], 1)
        self.assertEqual(result["scored_total"], 0)

    def test_duplicate_mode_fixture_is_rejected_and_identified(self):
        rows = [record(fixture="a.html"), record(fixture="a.html")]
        result = score(rows)
        self.assertEqual(result["duplicates"], [("seeded", "a.html")])

    def test_same_fixture_in_two_modes_is_retained_separately(self):
        rows = [record(mode="seeded", fixture="a.html"),
                record(mode="stripped", fixture="a.html")]
        result = score(rows)
        self.assertEqual(result["duplicates"], [])
        self.assertEqual(result["counts"]["unscored"], 2)

    def test_no_scored_positives_makes_recall_unavailable(self):
        rows = [record(verdict="no-chain", expected="negative"),
                record(verdict="chain", expected="negative")]
        result = score(rows)
        self.assertIsNone(result["recall"])
        self.assertIsNotNone(result["precision"])
        result = score(rows)
        self.assertIsNone(result["recall"])
        self.assertIsNotNone(result["precision"])


class TestScorecardArithmetic(unittest.TestCase):
    """The four scored examples must yield 50% precision and 50% recall."""

    def test_four_scored_examples_yield_fifty_percent(self):
        rows = [
            record(fixture="tp.html", verdict="chain", expected="positive"),
            record(fixture="fp.html", verdict="chain", expected="negative"),
            record(fixture="fn.html", verdict="no-chain", expected="positive"),
            record(fixture="tn.html", verdict="no-chain", expected="negative"),
        ]
        result = score(rows)
        self.assertEqual(result["counts"]["scored"], 4)
        self.assertEqual(result["scored_total"], 4)
        self.assertEqual(result["matrix"],
                         {"tp": 1, "fp": 1, "fn": 1, "tn": 1})
        self.assertAlmostEqual(result["precision"], 0.5)
        self.assertAlmostEqual(result["recall"], 0.5)

    def test_categories_sum_to_row_total(self):
        rows = [
            record(fixture="a.html", verdict="chain", expected="positive"),
            record(fixture="b.html", verdict="", expected="positive"),
            record(fixture="c.html", verdict="no-flow",
                   coverage_gaps=("x.y",), expected="positive"),
            record(fixture="d.html", verdict="chain", expected=""),
        ]
        result = score(rows)
        counts = result["counts"]
        self.assertEqual(counts["invalid"] + counts["inconclusive"]
                         + counts["unscored"] + counts["scored"], len(rows))

    def test_confusion_matrix_sums_to_scored_total(self):
        rows = [
            record(fixture="a.html", verdict="chain", expected="positive"),
            record(fixture="b.html", verdict="chain", expected="negative"),
            record(fixture="c.html", verdict="no-chain", expected="positive"),
            record(fixture="d.html", verdict="no-chain", expected="negative"),
            record(fixture="e.html", verdict="single-gadget",
                   expected="negative"),
        ]
        result = score(rows)
        matrix = result["matrix"]
        self.assertEqual(matrix["tp"] + matrix["fp"] + matrix["fn"]
                         + matrix["tn"], result["scored_total"])

    def test_invalid_outranks_inconclusive_and_unscored(self):
        # Failed process AND coverage gap AND no label: invalid wins.
        row = record(verdict="no-flow", returncode=1,
                     coverage_gaps=("x.y",), expected="")
        self.assertEqual(classify(row), "invalid")

    def test_no_flow_without_gap_is_scored_not_inconclusive(self):
        # A plain no-flow with a label is conclusive: it counts as a
        # negative prediction.
        row = record(verdict="no-flow", expected="negative")
        self.assertEqual(classify(row), "scored")
        self.assertEqual(outcome(row), "tn")


class TestCsvRoundTrip(unittest.TestCase):
    """Labels and rows survive a CSV round trip unchanged."""

    def test_round_trip_preserves_fields(self):
        rows = [record(fixture="a.html", verdict="chain",
                       expected="positive", evidence="fixture header",
                       reviewer="cline")]
        parsed = load_rows(to_csv(rows))
        self.assertEqual(parsed, rows)

    def test_empty_fields_parse_as_empty_strings(self):
        rows = [record(expected="", verdict="")]
        parsed = load_rows(to_csv(rows))
        self.assertEqual(parsed[0]["expected"], "")
        # Empty verdict is invalid, which outranks the missing label.
        self.assertEqual(classify(parsed[0]), "invalid")
        rows2 = [record(expected="", verdict="chain")]
        parsed2 = load_rows(to_csv(rows2))
        self.assertEqual(parsed2[0]["expected"], "")
        self.assertEqual(classify(parsed2[0]), "unscored")


if __name__ == "__main__":
    unittest.main()