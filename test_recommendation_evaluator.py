"""Unit tests for RecommendationEvaluator. Run from the project folder: python -m unittest test_recommendation_evaluator -v

The small data set below has answers worked out by hand:
  Training (before 2015-02-01): {a, b} twice, {a, c}, {d}  -> baskets with a: 3, b: 2, c: 1, d: 1 (4 baskets)
  Testing (from 2015-02-01):    {a, b}, {c} (one item: skipped), {a, e} (e never seen before: skipped)
  Test cases: ([b], hidden a), ([a], hidden b), ([e], hidden a)
"""

import unittest

from co_occurrence_graph import CoOccurrenceGraph
from data_cleaner import DataCleaner
from data_loader import DataLoader
from recommendation_evaluator import EvaluationError, RecommendationEvaluator


def record(member: int, date: str, item: str) -> dict:
    """One cleaned record, as DataCleaner.clean() returns it."""
    return {"basket_id": f"{member}_{date}", "member_number": member, "date": date, "item": item, "quantity": 1}


RECORDS = [record(1, "2015-01-01", "a"), record(1, "2015-01-01", "b"),
           record(1, "2015-01-02", "a"), record(1, "2015-01-02", "b"),
           record(2, "2015-01-03", "a"), record(2, "2015-01-03", "c"),
           record(3, "2015-01-04", "d"),
           record(1, "2015-02-01", "a"), record(1, "2015-02-01", "b"),
           record(2, "2015-02-02", "c"),
           record(3, "2015-02-03", "a"), record(3, "2015-02-03", "e")]
CUTOFF = "2015-02-01"
EVALUATOR = RecommendationEvaluator(RECORDS)
SMALL = EVALUATOR.evaluate(CUTOFF, min_together=1)

FULL_EVALUATOR = RecommendationEvaluator(DataCleaner().clean(DataLoader("data/Supermarket_dataset_PAI.csv").load()))
FULL = FULL_EVALUATOR.evaluate()  # cutoff 2015-07-01, at least 20 shared baskets


def training_graph() -> CoOccurrenceGraph:
    """The graph of the small data set's training baskets."""
    graph = CoOccurrenceGraph()
    graph.add_records(EVALUATOR.split(CUTOFF)[0])
    return graph


class EvaluatorTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises EvaluationError with the expected message."""

    def assert_evaluation_error(self, action, expected_text: str):
        """Calls action() and asserts it raises EvaluationError whose message contains expected_text."""
        message = ""
        try:
            action()
        except EvaluationError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestSplit(EvaluatorTestCase):
    """The date split: nothing from the cutoff on is learned from."""

    def test_records_before_and_from_the_cutoff(self):
        training, testing = EVALUATOR.split(CUTOFF)
        self.assertEqual(len(training), 7)
        self.assertEqual(len(testing), 5)
        self.assertTrue(all(r["date"] < CUTOFF for r in training))
        self.assertTrue(all(r["date"] >= CUTOFF for r in testing))

    def test_a_basket_on_the_cutoff_date_is_tested_not_learned(self):
        training, testing = EVALUATOR.split("2015-01-04")
        self.assertNotIn("3_2015-01-04", [r["basket_id"] for r in training])
        self.assertIn("3_2015-01-04", [r["basket_id"] for r in testing])

    def test_cutoff_before_all_data_has_nothing_to_learn_from(self):
        self.assert_evaluation_error(lambda: EVALUATOR.split("2014-12-31"), "no baskets before 2014-12-31")

    def test_cutoff_after_all_data_has_nothing_to_test(self):
        self.assert_evaluation_error(lambda: EVALUATOR.split("2015-02-04"), "no baskets on or after 2015-02-04")

    def test_cutoff_must_be_a_real_yyyy_mm_dd_date(self):
        for cutoff in ("01-02-2015", "2015-02-30", "", "February", None):
            self.assert_evaluation_error(lambda: EVALUATOR.split(cutoff), "real date written as YYYY-MM-DD")


class TestCases(EvaluatorTestCase):
    """Turning test baskets into hide-one-item cases."""

    def test_each_item_hidden_in_turn_and_skips_counted(self):
        cases, skipped = EVALUATOR.test_cases(training_graph(), EVALUATOR.split(CUTOFF)[1])
        self.assertEqual(sorted(cases), [(["a"], "b"), (["b"], "a"), (["e"], "a")])
        self.assertEqual(skipped, {"single_item_baskets": 1, "unseen_items": 1})

    def test_no_testable_basket_is_refused(self):
        only_single = RecommendationEvaluator(RECORDS[:7] + [record(2, "2015-02-02", "c")])
        self.assert_evaluation_error(lambda: only_single.evaluate(CUTOFF, 1), "nothing to test")


class TestMethods(unittest.TestCase):
    """The three suggestion methods and the random-guess chance, on the small training graph."""

    def test_popular_leaves_out_basket_items_and_breaks_ties_alphabetically(self):
        graph = training_graph()
        self.assertEqual(EVALUATOR.popular_ranking(graph, ["b"], 10), ["a", "c", "d"])
        self.assertEqual(EVALUATOR.popular_ranking(graph, ["e"], 2), ["a", "b"])

    def test_popular_first_k_match_a_longer_ranking(self):
        graph = training_graph()
        self.assertEqual(EVALUATOR.popular_ranking(graph, [], 2), EVALUATOR.popular_ranking(graph, [], 10)[:2])

    def test_together_adds_up_shared_baskets_over_the_basket(self):
        graph = training_graph()
        self.assertEqual(EVALUATOR.together_ranking(graph, ["a"], 10), ["b", "c"])  # 2, then 1
        self.assertEqual(EVALUATOR.together_ranking(graph, ["b", "c"], 10), ["a"])  # 2 + 1, the only candidate

    def test_together_with_unseen_items_suggests_nothing(self):
        self.assertEqual(EVALUATOR.together_ranking(training_graph(), ["e"], 10), [])

    def test_lift_uses_the_dashboards_suggestions_and_minimum(self):
        graph = training_graph()
        self.assertEqual(EVALUATOR.lift_ranking(graph, ["a"], 10, 1), ["b", "c"])  # both lift 4/3, tie by name
        self.assertEqual(EVALUATOR.lift_ranking(graph, ["a"], 10, 2), ["b"])  # c shares only 1 basket with a

    def test_random_chance_is_k_over_the_candidates(self):
        graph = training_graph()
        self.assertAlmostEqual(EVALUATOR.random_chance(graph, ["b"], 1), 1 / 3)
        self.assertAlmostEqual(EVALUATOR.random_chance(graph, ["e"], 3), 3 / 4)
        self.assertEqual(EVALUATOR.random_chance(graph, ["b"], 5), 1.0)  # more picks than candidates

    def test_random_chance_with_no_candidates_is_zero(self):
        self.assertEqual(EVALUATOR.random_chance(training_graph(), ["a", "b", "c", "d"], 1), 0.0)


class TestEvaluateSmall(EvaluatorTestCase):
    """The whole test on the small data set, against the hand-worked answers."""

    def test_sizes(self):
        self.assertEqual((SMALL["training_baskets"], SMALL["test_baskets"], SMALL["cases"]), (4, 3, 3))
        self.assertEqual(SMALL["skipped"], {"single_item_baskets": 1, "unseen_items": 1})

    def test_hit_rates(self):
        rates = SMALL["hit_rates"]
        for k in RecommendationEvaluator.K_VALUES:
            self.assertAlmostEqual(rates[RecommendationEvaluator.POPULAR][k], 100.0)  # always first
            self.assertAlmostEqual(rates[RecommendationEvaluator.TOGETHER][k], 200 / 3)  # [e] gets nothing
            self.assertAlmostEqual(rates[RecommendationEvaluator.LIFT][k], 200 / 3)

    def test_random_guess_rates(self):
        random = SMALL["hit_rates"][RecommendationEvaluator.RANDOM]
        self.assertAlmostEqual(random[1], 100 * (1 / 3 + 1 / 3 + 1 / 4) / 3)
        self.assertAlmostEqual(random[3], 100 * (1 + 1 + 3 / 4) / 3)
        self.assertAlmostEqual(random[5], 100.0)

    def test_average_number_of_suggestions(self):
        given = SMALL["average_given"]
        self.assertAlmostEqual(given[RecommendationEvaluator.POPULAR], 10 / 3)  # 3 + 3 + 4 candidates
        self.assertAlmostEqual(given[RecommendationEvaluator.TOGETHER], 1.0)  # 1 + 2 + 0
        self.assertAlmostEqual(given[RecommendationEvaluator.LIFT], 1.0)

    def test_minimum_shared_baskets_must_be_a_whole_number_of_one_or_more(self):
        for minimum in (0, -1, "5", 2.5):
            self.assert_evaluation_error(lambda: EVALUATOR.evaluate(CUTOFF, minimum), "must be 1 or more")


class TestEvaluateFull(unittest.TestCase):
    """The whole test on the real data (cutoff 1 July 2015), checked against an independent first version."""

    def test_sizes(self):
        self.assertEqual((FULL["training_baskets"], FULL["test_baskets"], FULL["cases"]), (11484, 3479, 9929))
        self.assertEqual(FULL["skipped"], {"single_item_baskets": 43, "unseen_items": 0})
        self.assertEqual(FULL["training_baskets"] + FULL["test_baskets"], 14963)  # every basket used once

    def test_hit_rates_at_five(self):
        rates = FULL["hit_rates"]
        self.assertEqual(round(rates[RecommendationEvaluator.POPULAR][5], 1), 24.6)
        self.assertEqual(round(rates[RecommendationEvaluator.TOGETHER][5], 1), 23.6)
        self.assertEqual(round(rates[RecommendationEvaluator.LIFT][5], 1), 4.7)

    def test_hit_rates_never_fall_as_k_grows(self):
        for method, rates in FULL["hit_rates"].items():
            values = [rates[k] for k in RecommendationEvaluator.K_VALUES]
            self.assertEqual(values, sorted(values), method)

    def test_every_method_beats_random_at_one(self):
        rates = FULL["hit_rates"]
        for method in RecommendationEvaluator.METHODS:
            self.assertGreater(rates[method][1], rates[RecommendationEvaluator.RANDOM][1], method)


class TestFindings(EvaluatorTestCase):
    """The plain-English findings follow the numbers."""

    def result(self, popular: float, together: float, lift: float, random: float, lift_given: float) -> dict:
        """A made-up result with the same rate at every k."""
        rates = {RecommendationEvaluator.POPULAR: popular, RecommendationEvaluator.TOGETHER: together,
                 RecommendationEvaluator.LIFT: lift, RecommendationEvaluator.RANDOM: random}
        return {"min_together": 20, "hit_rates": {method: {k: rate for k in RecommendationEvaluator.K_VALUES}
                                                  for method, rate in rates.items()},
                "average_given": {RecommendationEvaluator.POPULAR: 10, RecommendationEvaluator.TOGETHER: 10,
                                  RecommendationEvaluator.LIFT: lift_given}}

    def test_real_data_findings(self):
        text = "\n".join(FULL_EVALUATOR.findings(FULL, 10))
        self.assertIn("Best at 10: **Most popular items**", text)
        self.assertIn("does not help here", text)
        self.assertIn("2.1 suggestions on average", text)
        self.assertIn("worse than a random guess at 10", text)

    def test_basket_method_winning_is_reported(self):
        text = "\n".join(EVALUATOR.findings(self.result(20, 30, 10, 3, 10), 5))
        self.assertIn("Best at 5: **Bought together most**", text)
        self.assertIn("Using the basket helps", text)
        self.assertNotIn("suggestions on average", text)  # the lift method gave a full list
        self.assertNotIn("random guess at", text)

    def test_tie_goes_to_the_first_method(self):
        lines = EVALUATOR.findings(self.result(20, 20, 20, 3, 10), 1)
        self.assertIn("**Most popular items**", lines[0])
        self.assertIn("does not help here", lines[1])  # equal is not better

    def test_findings_only_for_tested_k(self):
        self.assert_evaluation_error(lambda: EVALUATOR.findings(SMALL, 2), "Findings are given for k in")


if __name__ == "__main__":
    unittest.main()
