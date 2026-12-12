"""Unit tests for BasketDateTree. Run from the project folder: python -m unittest test_basket_date_tree -v"""

import unittest

from basket_date_tree import BasketDateTree, DateNode, DateTreeError

# Seven dates, worked by hand. Balanced build: the middle date (04) is the root, 02 and 06 its children, the rest leaves.
PAIRS = [("2015-01-01", 1), ("2015-01-02", 2), ("2015-01-02", 3), ("2015-01-03", 4), ("2015-01-04", 5),
         ("2015-01-05", 6), ("2015-01-06", 7), ("2015-01-07", 8)]


def balanced_tree() -> BasketDateTree:
    tree = BasketDateTree()
    tree.build_balanced(PAIRS)
    return tree


class DateTreeTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises DateTreeError with the expected message."""

    def assert_tree_error(self, action, expected_text: str):
        message = ""
        try:
            action()
        except DateTreeError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestBuilding(DateTreeTestCase):
    """Checks insert and the balanced build."""

    def test_empty_tree(self):
        tree = BasketDateTree()
        self.assertEqual((tree.height(), tree.dates, tree.baskets, tree.in_order()), (0, 0, 0, []))
        self.assertEqual(tree.range_search("2015-01-01", "2015-12-31"), {"baskets": [], "visited": 0})

    def test_insert_places_smaller_dates_left_and_larger_right(self):
        tree = BasketDateTree()
        for date, basket_id in [("2015-01-04", 1), ("2015-01-02", 2), ("2015-01-06", 3), ("2015-01-03", 4)]:
            tree.insert(date, basket_id)
        self.assertEqual(tree.root.date, "2015-01-04")
        self.assertEqual((tree.root.left.date, tree.root.right.date), ("2015-01-02", "2015-01-06"))
        self.assertEqual(tree.root.left.right.date, "2015-01-03")
        self.assertEqual(tree.height(), 3)

    def test_same_date_shares_one_node(self):
        tree = BasketDateTree()
        tree.insert("2015-01-02", 2)
        tree.insert("2015-01-02", 3)
        self.assertEqual((tree.dates, tree.baskets, tree.find("2015-01-02")), (1, 2, [2, 3]))

    def test_dates_inserted_in_order_make_a_chain(self):
        tree = BasketDateTree()
        for date, basket_id in PAIRS:
            tree.insert(date, basket_id)
        self.assertEqual(tree.height(), 7)  # one level per date: the worst case
        self.assertTrue(tree.root.left is None)

    def test_balanced_build_worked_by_hand(self):
        tree = balanced_tree()
        self.assertEqual((tree.dates, tree.baskets, tree.height()), (7, 8, 3))
        self.assertEqual(tree.root.date, "2015-01-04")
        self.assertEqual((tree.root.left.date, tree.root.right.date), ("2015-01-02", "2015-01-06"))
        self.assertEqual(tree.root.left.baskets, [2, 3])

    def test_balanced_height_is_about_log2(self):
        tree = BasketDateTree()
        tree.build_balanced([(f"2015-{month:02d}-{day:02d}", day) for month in range(1, 13) for day in range(1, 29)])
        self.assertEqual((tree.dates, tree.height()), (336, 9))  # 2⁸ = 256 < 336 ≤ 511 = 2⁹ − 1

    def test_long_chain_does_not_hit_the_recursion_limit(self):
        tree = BasketDateTree()
        dates = [f"{year}-{month:02d}-{day:02d}" for year in range(2010, 2016) for month in range(1, 13)
                 for day in range(1, 29)]
        for number, date in enumerate(dates):
            tree.insert(date, number)
        self.assertEqual(tree.height(), 2016)  # deeper than Python's default recursion limit of 1000
        self.assertEqual(len(tree.in_order()), 2016)
        self.assertEqual(len(tree.range_search("2015-12-01", "2015-12-31")["baskets"]), 28)

    def test_balanced_build_replaces_the_old_tree(self):
        tree = balanced_tree()
        tree.build_balanced([("2016-01-01", 99)])
        self.assertEqual((tree.dates, tree.baskets, tree.in_order()), (1, 1, [("2016-01-01", 1)]))

    def test_node_description(self):
        self.assertEqual(repr(balanced_tree().root), "DateNode(date='2015-01-04', baskets=1)")
        self.assertEqual(DateNode("2015-01-01").left, None)


class TestSearching(DateTreeTestCase):
    """Checks find, in-order traversal and range search, including which nodes are skipped."""

    def test_in_order_is_oldest_first(self):
        self.assertEqual(balanced_tree().in_order()[:3], [("2015-01-01", 1), ("2015-01-02", 2), ("2015-01-03", 1)])
        self.assertEqual([date for date, _ in balanced_tree().in_order()], sorted(set(date for date, _ in PAIRS)))

    def test_find(self):
        self.assertEqual(balanced_tree().find("2015-01-07"), [8])
        self.assertEqual(balanced_tree().find("2015-02-01"), [])

    def test_range_includes_both_ends(self):
        self.assertEqual(balanced_tree().range_search("2015-01-02", "2015-01-04")["baskets"], [2, 3, 4, 5])

    def test_range_skips_subtrees_outside_it(self):
        # 05–07: root 04 is before the start, so its left half is skipped: visits 04, 06, 05 and 07
        self.assertEqual(balanced_tree().range_search("2015-01-05", "2015-01-07"), {"baskets": [6, 7, 8], "visited": 4})
        # one day: 04 → 02 → 03, the path to it
        self.assertEqual(balanced_tree().range_search("2015-01-03", "2015-01-03"), {"baskets": [4], "visited": 3})

    def test_range_with_no_dates_and_outside_the_data(self):
        self.assertEqual(balanced_tree().range_search("2016-01-01", "2016-12-31")["baskets"], [])
        self.assertEqual(len(balanced_tree().range_search("2014-01-01", "2016-01-01")["baskets"]), 8)

    def test_range_search_matches_a_plain_scan_for_every_range(self):
        tree = balanced_tree()
        dates = sorted(set(date for date, _ in PAIRS))
        for start in dates:
            for end in dates:
                if start <= end:
                    expected = [basket_id for date, basket_id in PAIRS if start <= date <= end]
                    self.assertEqual(tree.range_search(start, end)["baskets"], expected, (start, end))


class TestInputChecks(DateTreeTestCase):
    """Checks that bad dates and ranges are refused."""

    def test_bad_dates(self):
        for date in ("01-01-2015", "2015-02-30", "2015-1-5", "", None):
            self.assert_tree_error(lambda: BasketDateTree().insert(date, 1), "YYYY-MM-DD")
        self.assert_tree_error(lambda: balanced_tree().find("tomorrow"), "YYYY-MM-DD")
        self.assert_tree_error(lambda: BasketDateTree().build_balanced([("2015/01/01", 1)]), "YYYY-MM-DD")

    def test_range_ending_before_it_starts(self):
        self.assert_tree_error(lambda: balanced_tree().range_search("2015-01-05", "2015-01-01"), "before it starts")


if __name__ == "__main__":
    unittest.main()
