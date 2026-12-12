"""Unit tests for AssociationMiner. Run from the project folder: python -m unittest test_association_miner -v"""

import unittest

from association_miner import AssociationMiner, MiningError
from test_basket_analytics import REAL, REAL_DATABASE_RECORDS

# Eight baskets worked by hand. Counts: a 6, b 4, c 4, d 4; pairs ab 3, ac 3, bc 3, ad 2, bd 1, cd 1; trios abc 2, bcd 1.
BASKETS = [["a", "b", "c"], ["a", "b", "c"], ["a", "b"], ["a", "c"], ["b", "c", "d"], ["d"], ["a", "d"], ["a", "d"]]
RECORDS = [{"basket_id": f"basket{number}", "item": item} for number, items in enumerate(BASKETS) for item in items]


def mined(min_baskets: int = 2) -> AssociationMiner:
    miner = AssociationMiner(RECORDS, min_baskets)
    miner.mine()
    return miner


class MinerTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises MiningError with the expected message."""

    def assert_mining_error(self, action, expected_text: str):
        message = ""
        try:
            action()
        except MiningError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestApriori(MinerTestCase):
    """Checks each level against the hand-worked counts."""

    def test_levels_worked_by_hand(self):
        # level 3: (a,b)+(a,c) → abc kept; (a,b)+(a,d) and (a,c)+(a,d) pruned because bd and cd are not frequent
        self.assertEqual(mined().levels, [{"size": 1, "candidates": 4, "pruned": 0, "frequent": 4},
                                          {"size": 2, "candidates": 6, "pruned": 0, "frequent": 4},
                                          {"size": 3, "candidates": 1, "pruned": 2, "frequent": 1}])

    def test_counts_of_frequent_sets(self):
        counts = mined().counts
        self.assertEqual((counts[("a",)], counts[("a", "b")], counts[("a", "d")], counts[("a", "b", "c")]), (6, 3, 2, 2))
        self.assertTrue(("b", "d") not in counts and ("b", "c", "d") not in counts)

    def test_join_and_prune(self):
        candidates, pruned = mined().trio_candidates({("a", "b"), ("a", "c"), ("b", "c"), ("a", "d")})
        self.assertEqual((candidates, pruned), ({("a", "b", "c")}, 2))

    def test_minimum_of_one_keeps_everything(self):
        miner = mined(1)
        self.assertEqual([level["frequent"] for level in miner.levels], [4, 6, 2])
        self.assertEqual(miner.counts[("b", "c", "d")], 1)

    def test_high_minimum_leaves_no_trios(self):
        miner = mined(3)
        self.assertEqual([level["frequent"] for level in miner.levels], [4, 3, 0])
        self.assertEqual(miner.trio_rules(), [])

    def test_mining_again_gives_the_same_result(self):
        miner = mined()
        first = miner.levels
        self.assertEqual(miner.mine(), first)

    def test_repeated_item_in_a_basket_counts_once(self):
        miner = AssociationMiner(RECORDS + [{"basket_id": "basket0", "item": "a"}], 2)
        miner.mine()
        self.assertEqual(miner.counts[("a",)], 6)


class TestRules(MinerTestCase):
    """Checks the three rules from the trio abc against hand-worked figures."""

    def setUp(self):
        self.rules = mined().trio_rules()

    def test_rules_and_order(self):
        self.assertEqual([(rule["if"], rule["then"]) for rule in self.rules],
                         [(("a", "b"), "c"), (("a", "c"), "b"), (("b", "c"), "a")])

    def test_measures_worked_by_hand(self):
        rule = self.rules[0]  # {a, b} → c: 2 of the 3 baskets with a and b; c is in 4 of 8 baskets
        self.assertEqual((rule["together"], rule["support"]), (2, 0.25))
        self.assertAlmostEqual(rule["confidence"], 2 / 3)
        self.assertAlmostEqual(rule["lift"], (2 / 3) / (4 / 8))
        self.assertAlmostEqual(rule["best_pair_confidence"], 0.75)  # b → c: 3 of 4, better than a → c: 3 of 6
        self.assertAlmostEqual(rule["gain"], 100 * (2 / 3 - 0.75))
        self.assertAlmostEqual(self.rules[2]["lift"], (2 / 3) / (6 / 8))  # {b, c} → a: a is in 6 of 8

    def test_rules_mine_first_if_needed(self):
        self.assertEqual(len(AssociationMiner(RECORDS, 2).trio_rules()), 3)

    def test_trios_in_baskets_without_pruning(self):
        self.assertEqual(mined().trios_in_baskets(), 2)  # abc and bcd

    def test_findings(self):
        findings = mined().findings(self.rules)
        self.assertTrue(findings[0].startswith("Strongest: baskets with a and b also had c 67% of the time (2 baskets)"))
        self.assertTrue(findings[1].startswith("0 of 3 trio rules"))
        self.assertTrue("No three items" in mined(3).findings([])[0])


class TestInputChecks(MinerTestCase):
    """Checks that a bad minimum and empty records are refused."""

    def test_bad_minimum(self):
        for minimum in (0, -1, 2.5, "2"):
            self.assert_mining_error(lambda: AssociationMiner(RECORDS, minimum), "whole number of 1 or more")

    def test_no_records(self):
        self.assert_mining_error(lambda: AssociationMiner([], 2), "no baskets")


class TestRealData(MinerTestCase):
    """Checks the real-data figures quoted in the report, and that Apriori finds exactly the trios brute force does."""

    def test_real_levels_at_ten_baskets(self):
        miner = REAL.miner_for(None, 10)
        self.assertEqual(miner.levels, [{"size": 1, "candidates": 167, "pruned": 0, "frequent": 154},
                                        {"size": 2, "candidates": 11781, "pruned": 0, "frequent": 962},
                                        {"size": 3, "candidates": 7184, "pruned": 2600, "frequent": 33}])
        best = miner.trio_rules()[0]
        self.assertEqual((best["if"], best["then"], best["together"]), (("whole milk", "yogurt"), "sausage", 22))

    def test_apriori_matches_brute_force(self):
        miner = AssociationMiner(REAL_DATABASE_RECORDS, 10)
        miner.mine()
        brute: dict = {}
        for basket in miner.baskets:
            items = sorted(basket)
            for first in range(len(items)):
                for second in range(first + 1, len(items)):
                    for third in range(second + 1, len(items)):
                        trio = (items[first], items[second], items[third])
                        brute[trio] = brute.get(trio, 0) + 1
        expected = {trio: count for trio, count in brute.items() if count >= 10}
        self.assertEqual({items: count for items, count in miner.counts.items() if len(items) == 3}, expected)


if __name__ == "__main__":
    unittest.main()
