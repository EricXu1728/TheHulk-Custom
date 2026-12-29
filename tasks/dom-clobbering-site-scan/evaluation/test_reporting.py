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

if __package__:
    from .reporting import classify, outcome, score
else:
    from reporting import classify, outcome, score


def record(mode="seeded", fixture="chain_x.html", verdict="chain",
           rounds=("baseline", "full-set"), returncode=0,
           coverage_gaps=(), expected=None, evidence="manual source reading",
           reviewer="reviewer", validity="valid"):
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
        "validity": validity,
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
        rows = [record(fixture="other.html", verdict="no-chain", expected="negative"),
                record(verdict="chain", expected="negative")]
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

    def test_invalid_validity_is_excluded_from_accuracy(self):
        # A malformed experiment (e.g. strip_payload removed a required
        # component) is invalid even with a good verdict, rounds and label:
        # it must never be counted as a successful negative.
        row = record(verdict="no-chain", expected="positive", validity="invalid")
        self.assertEqual(classify(row), "invalid")
        self.assertIsNone(outcome(row))
        result = score([row])
        self.assertEqual(result["counts"]["invalid"], 1)
        self.assertEqual(result["scored_total"], 0)

    def test_validity_defaults_to_valid(self):
        # A row without a validity field is valid (back-compatible).
        row = record(verdict="chain", expected="positive")
        del row["validity"]
        self.assertEqual(classify(row), "scored")


class TestConfidenceIntervals(unittest.TestCase):
    """Every reported percentage carries a denominator and a Wilson CI."""

    def test_wilson_interval_is_none_for_zero_denominator(self):
        from reporting import wilson_interval
        self.assertIsNone(wilson_interval(0, 0))

    def test_wilson_interval_brackets_the_point_estimate(self):
        from reporting import wilson_interval
        low, high = wilson_interval(1, 2)
        self.assertLessEqual(low, 0.5)
        self.assertGreaterEqual(high, 0.5)
        self.assertLess(low, high)

    def test_wilson_interval_of_zero_is_wide_not_tight(self):
        # 0/2 must NOT produce a tight [0,0] interval: the small sample has
        # to be visible. The upper bound is well above zero.
        from reporting import wilson_interval
        low, high = wilson_interval(0, 2)
        self.assertEqual(low, 0.0)
        self.assertGreater(high, 0.3)

    def test_score_reports_denominators_and_intervals(self):
        rows = [
            record(fixture="tp.html", verdict="chain", expected="positive"),
            record(fixture="tn.html", verdict="no-chain", expected="negative"),
        ]
        result = score(rows)
        self.assertEqual(result["false_positive_rate_denominator"], 1)
        self.assertEqual(result["precision_denominator"], 1)
        self.assertEqual(result["recall_denominator"], 1)
        self.assertIsNotNone(result["false_positive_rate_ci95"])
        self.assertIsNotNone(result["precision_ci95"])
        self.assertIsNotNone(result["recall_ci95"])

    def test_score_lists_false_negatives_by_name(self):
        rows = [
            record(fixture="fn.html", verdict="no-chain", expected="positive"),
            record(fixture="tn.html", verdict="no-chain", expected="negative"),
        ]
        result = score(rows)
        self.assertEqual(result["false_negatives"], [("seeded", "fn.html")])
        self.assertEqual(result["false_positives"], [])

    def test_unavailable_rates_stay_none_with_zero_denominator(self):
        # No negatives scored -> FPR unavailable, never silently 0.
        rows = [record(fixture="tp.html", verdict="chain", expected="positive")]
        result = score(rows)
        self.assertIsNone(result["false_positive_rate"])
        self.assertEqual(result["false_positive_rate_denominator"], 0)
        self.assertIsNone(result["false_positive_rate_ci95"])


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