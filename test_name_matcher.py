"""Unit tests for NameMatcher. Run from the project folder: python -m unittest test_name_matcher -v"""

import unittest

from name_matcher import MatchError, NameMatcher

NAMES = ["whole milk", "UHT-milk", "yogurt", "rolls/buns", "coffee", "instant coffee", "sausage", "brown bread"]
MATCHER = NameMatcher(NAMES)


class TestEditDistance(unittest.TestCase):
    """Checks the dynamic-programming distance against cases worked by hand."""

    def test_each_kind_of_change_costs_one(self):
        self.assertEqual(MATCHER.edit_distance("cofee", "coffee"), 1)   # insert
        self.assertEqual(MATCHER.edit_distance("coffee", "cofee"), 1)   # delete
        self.assertEqual(MATCHER.edit_distance("milk", "mild"), 1)      # replace
        self.assertEqual(MATCHER.edit_distance("mlik", "milk"), 1)      # swap neighbours

    def test_worked_examples(self):
        self.assertEqual(MATCHER.edit_distance("kitten", "sitting"), 3)  # the textbook example
        self.assertEqual(MATCHER.edit_distance("", "milk"), 4)
        self.assertEqual(MATCHER.edit_distance("milk", ""), 4)
        self.assertEqual(MATCHER.edit_distance("milk", "milk"), 0)

    def test_distance_is_symmetric(self):
        for first, second in (("yoghurt", "yogurt"), ("bred", "bread"), ("abc", "cab")):
            self.assertEqual(MATCHER.edit_distance(first, second), MATCHER.edit_distance(second, first))


class TestSuggestions(unittest.TestCase):
    """Checks which names are suggested and in what order."""

    def test_close_to_a_word_inside_a_name(self):
        self.assertEqual(MATCHER.distance_to("mlik", "whole milk"), 1)
        self.assertEqual(MATCHER.distance_to("buns", "rolls/buns"), 0)

    def test_suggestions_order_and_limit(self):
        self.assertEqual(MATCHER.suggest("cofee"), [("coffee", 1), ("instant coffee", 1)])  # whole name closer first
        self.assertEqual([name for name, _ in MATCHER.suggest("mlik", 1)], ["uht-milk"])  # 'uht milk' nearer than 'whole milk'
        self.assertEqual(MATCHER.suggest("yoghurt"), [("yogurt", 1)])

    def test_allowed_distance_grows_with_length(self):
        self.assertEqual((MATCHER.allowed("ab"), MATCHER.allowed("bred"), MATCHER.allowed("sausagge")), (1, 1, 2))
        self.assertEqual(MATCHER.suggest("xyz"), [])
        self.assertEqual(MATCHER.suggest("sasuagg"), [("sausage", 2)])

    def test_blank_text_and_contains(self):
        self.assertEqual(MATCHER.suggest("   "), [])
        self.assertTrue(MATCHER.contains(" Milk "))
        self.assertFalse(MATCHER.contains("mlik"))

    def test_names_are_lower_case_and_unique(self):
        self.assertEqual(NameMatcher(["Milk", "milk"]).names, ["milk"])

    def test_bad_number_of_suggestions(self):
        for k in (0, -1, 2.5):
            message = ""
            try:
                MATCHER.suggest("milk", k)
            except MatchError as error:
                message = str(error)
            self.assertTrue("whole number of 1 or more" in message)


if __name__ == "__main__":
    unittest.main()
