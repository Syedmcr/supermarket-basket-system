"""Unit tests for RankingHeap. Run from the project folder: python -m unittest test_ranking_heap -v"""

import unittest

from basket_analytics import BasketAnalytics
from data_cleaner import DataCleaner
from data_loader import DataLoader
from database_manager import DatabaseManager
from ranking_heap import RankingHeap

# (item, baskets together) with ties on 5 and 3, in no particular order
PAIRS = [("soda", 3), ("yogurt", 5), ("butter", 1), ("beef", 5), ("curd", 3), ("milk", 9)]


def strongest(pair: tuple[str, int]) -> tuple[int, str]:
    """Largest number first, ties alphabetical."""
    return (-pair[1], pair[0])


class TestRankingHeap(unittest.TestCase):
    """Checks the heap gives exactly what sorting would, with boundary values for k."""

    def test_best_first_with_ties_alphabetical(self):
        self.assertEqual(RankingHeap(PAIRS, strongest).take_best(4),
                         [("milk", 9), ("beef", 5), ("yogurt", 5), ("curd", 3)])

    def test_same_as_sorting_for_every_k(self):
        for k in range(0, len(PAIRS) + 2):
            self.assertEqual(RankingHeap(PAIRS, strongest).take_best(k), sorted(PAIRS, key=strongest)[:k], k)

    def test_k_below_one_gives_nothing_and_k_above_size_gives_all(self):
        self.assertEqual(RankingHeap(PAIRS, strongest).take_best(0), [])
        self.assertEqual(RankingHeap(PAIRS, strongest).take_best(-3), [])
        self.assertEqual(len(RankingHeap(PAIRS, strongest).take_best(100)), 6)

    def test_empty_input(self):
        heap = RankingHeap([], strongest)
        self.assertTrue(heap.is_empty())
        self.assertEqual(heap.take_best(5), [])

    def test_pop_best_removes_one_at_a_time_until_empty(self):
        heap = RankingHeap(PAIRS[:2], strongest)
        self.assertEqual(heap.pop_best(), ("yogurt", 5))
        self.assertTrue(not heap.is_empty())
        self.assertEqual(heap.pop_best(), ("soda", 3))
        self.assertTrue(heap.is_empty())
        failed = False
        try:
            heap.pop_best()
        except IndexError:
            failed = True
        self.assertTrue(failed)

    def test_equal_keys_keep_input_order_and_rows_are_never_compared(self):
        rows = [{"item": "b", "lift": 2.0}, {"item": "a", "lift": 2.0}, {"item": "c", "lift": 3.0}]
        best = RankingHeap(rows, lambda row: -row["lift"]).take_best(3)  # dictionaries cannot be compared
        self.assertEqual([row["item"] for row in best], ["c", "b", "a"])

    def test_input_list_is_not_changed(self):
        rows = list(PAIRS)
        RankingHeap(rows, strongest).take_best(3)
        self.assertEqual(rows, PAIRS)

    def test_real_rankings_match_a_full_sort(self):
        database = DatabaseManager(":memory:")
        database.create_tables()
        database.load_records(DataCleaner().clean(DataLoader("data/Supermarket_dataset_PAI.csv").load()))
        graph = BasketAnalytics(database).graph_for()
        database.close()
        pairs = [(first, second, weight) for first, neighbours in graph.adjacency.items()
                 for second, weight in neighbours.items() if first < second]
        self.assertEqual(graph.top_pairs(25), sorted(pairs, key=lambda pair: (-pair[2], pair[0], pair[1]))[:25])
        self.assertEqual(graph.also_bought("whole milk", 25),
                         sorted(graph.adjacency["whole milk"].items(), key=strongest)[:25])


if __name__ == "__main__":
    unittest.main()
