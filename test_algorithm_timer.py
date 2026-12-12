"""Unit tests for AlgorithmTimer. Run from the project folder: python -m unittest test_algorithm_timer -v

Timings differ on every run, so these tests check the sizes exactly and the times only for being above zero."""

import unittest

from algorithm_timer import AlgorithmTimer, TimerError
from basket_analytics import BasketAnalytics
from data_cleaner import DataCleaner
from data_loader import DataLoader
from database_manager import DatabaseManager

DATABASE = DatabaseManager(":memory:")
DATABASE.create_tables()
DATABASE.load_records(DataCleaner().clean(DataLoader("data/Supermarket_dataset_PAI.csv").load()))
ANALYTICS = BasketAnalytics(DATABASE)
TIMER = AlgorithmTimer(ANALYTICS, repeats=1)
MONTH = TIMER.measure(ANALYTICS.month_period(2015, 1), "January 2015")
ALL = TIMER.measure(None, "All data")


class TimerTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises TimerError with the expected message."""

    def assert_timer_error(self, action, expected_text: str):
        """Calls action() and asserts it raises TimerError whose message contains expected_text."""
        message = ""
        try:
            action()
        except TimerError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestMeasuring(TimerTestCase):
    """Checks the sizes against the graph and the data, and that every time is measured."""

    def test_all_data_sizes_match_the_graph(self):
        graph = ANALYTICS.graph_for()
        self.assertEqual(ALL["baskets"], 14963)
        self.assertEqual((ALL["items"], ALL["links"]), (graph.summary()["items"], graph.summary()["links"]))
        self.assertEqual(ALL["graph_size"], ALL["items"] + ALL["links"])

    def test_every_time_is_above_zero(self):
        for key in ("build_ms", "bfs_ms", "suggest_ms", "sort_ms", "heap_ms"):
            self.assertTrue(MONTH[key] > 0 and ALL[key] > 0, key)

    def test_heap_and_sort_give_the_same_top_k(self):
        self.assertTrue(MONTH["same_top_k"])
        self.assertTrue(ALL["same_top_k"])

    def test_a_month_is_smaller_than_all_data(self):
        for key in ("baskets", "basket_pairs", "links"):
            self.assertTrue(MONTH[key] < ALL[key], key)

    def test_basket_pairs_counted_by_hand(self):
        records = [{"basket_id": "1", "item": "a"}, {"basket_id": "1", "item": "b"}, {"basket_id": "1", "item": "c"},
                   {"basket_id": "2", "item": "a"}, {"basket_id": "2", "item": "a"}, {"basket_id": "3", "item": "d"}]
        self.assertEqual(TIMER.basket_pairs(records), 3)  # basket 1: 3 pairs; basket 2 has one item twice: 0
        self.assertEqual(TIMER.basket_pairs([]), 0)

    def test_a_period_without_baskets_is_refused(self):
        self.assert_timer_error(lambda: TIMER.measure(("2020-01-01", "2020-12-31"), "2020"), "no baskets in 2020")


class TestRepeatsAndGrowth(TimerTestCase):
    """Checks the number of runs and the growth comparison, including the edges of the 'in proportion' band."""

    def test_repeats_must_be_one_or_more(self):
        self.assert_timer_error(lambda: AlgorithmTimer(ANALYTICS, 0), "whole number of 1 or more")
        self.assert_timer_error(lambda: TIMER.average_ms(lambda: None, -1), "whole number of 1 or more")
        self.assert_timer_error(lambda: TIMER.average_ms(lambda: None, 1.5), "whole number of 1 or more")

    def test_average_runs_the_task_that_many_times(self):
        calls = []
        self.assertTrue(TIMER.average_ms(lambda: calls.append(1), 7) >= 0)
        self.assertEqual(len(calls), 7)

    def test_growth_ratios(self):
        self.assertEqual(TIMER.growth({"n": 10, "t": 2.0}, {"n": 50, "t": 8.0}, "n", "t"), (5.0, 4.0))

    def test_growth_needs_a_size_and_time_above_zero(self):
        self.assert_timer_error(lambda: TIMER.growth({"n": 0, "t": 1.0}, {"n": 5, "t": 1.0}, "n", "t"), "above zero")
        self.assert_timer_error(lambda: TIMER.growth({"n": 1, "t": 0.0}, {"n": 5, "t": 1.0}, "n", "t"), "above zero")

    def test_in_line_band_edges(self):
        self.assertTrue(TIMER.in_line(10, 5))      # exactly half
        self.assertTrue(TIMER.in_line(10, 20))     # exactly double
        self.assertFalse(TIMER.in_line(10, 4.99))
        self.assertFalse(TIMER.in_line(10, 20.01))



class TestDateSearch(TimerTestCase):
    """Checks the three-way date search comparison (D-66)."""

    def test_march_2015_week(self):
        result = TIMER.date_search("2015-03-01", "2015-03-07")
        self.assertTrue(result["same_baskets"])
        self.assertEqual((result["baskets"], result["dates"], result["records_scanned"]), (141, 728, 14963))
        self.assertEqual((result["balanced_height"], result["chain_height"]), (10, 728))
        self.assertTrue(result["balanced_visited"] < result["chain_visited"])
        for key in ("tree_ms", "chain_ms", "sql_ms", "scan_ms", "build_ms"):
            self.assertTrue(result[key] > 0, key)

    def test_whole_data_visits_every_date(self):
        result = TIMER.date_search("2014-01-01", "2015-12-31")
        self.assertEqual((result["baskets"], result["balanced_visited"]), (14963, 728))
        self.assertTrue(result["same_baskets"])

    def test_bad_range_is_refused(self):
        message = ""
        try:
            TIMER.date_search("2015-03-07", "2015-03-01")
        except Exception as error:
            message = str(error)
        self.assertTrue("before it starts" in message)


class TestHeapVersusSort(TimerTestCase):
    """Checks the heap-against-sort comparison on the Data structures page (D-84)."""

    def test_same_answer_as_a_sort(self):
        result = TIMER.heap_versus_sort(5)
        self.assertEqual((result["pairs"], result["k"], result["same"]), (6260, 5, True))
        self.assertEqual(result["top"][0], ("other vegetables", "whole milk", 222))
        self.assertTrue(result["heap_ms"] > 0 and result["sort_ms"] > 0)

    def test_k_larger_than_the_pairs_and_bad_k(self):
        self.assertEqual(TIMER.heap_versus_sort(10000)["k"], 6260)
        self.assert_timer_error(lambda: TIMER.heap_versus_sort(0), "1 or more")

if __name__ == "__main__":
    unittest.main()
