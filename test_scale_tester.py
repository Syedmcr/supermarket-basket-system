"""Unit tests for ScaleTester. Run from the project folder: python -m unittest test_scale_tester -v

Times differ on every run, so the tests check the sizes exactly and the times only for being above zero. They use
the first 300 rows of the dataset to stay quick."""

import os
import unittest

from data_loader import DataLoader
from scale_tester import ScaleError, ScaleTester

SAMPLE = DataLoader("data/Supermarket_dataset_PAI.csv").load()[:300]
TESTER = ScaleTester(SAMPLE)
ONE, THREE = TESTER.measure(1), TESTER.measure(3)
PATH = "test_data/scale_results.csv"


class ScaleTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises ScaleError with the expected message."""

    def assert_scale_error(self, action, expected_text: str):
        message = ""
        try:
            action()
        except ScaleError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestCopying(ScaleTestCase):
    """Checks that copies are new members with the same dates and items."""

    def test_copies_give_new_member_numbers(self):
        rows = TESTER.copied_rows(2)
        self.assertEqual(len(rows), 600)
        self.assertEqual(rows[300]["Member_number"], str(int(SAMPLE[0]["Member_number"]) + 10000))
        self.assertEqual((rows[300]["Date"], rows[300]["itemDescription"]), (SAMPLE[0]["Date"], SAMPLE[0]["itemDescription"]))

    def test_original_rows_are_not_changed(self):
        TESTER.copied_rows(2)
        self.assertTrue(int(SAMPLE[0]["Member_number"]) < 10000)

    def test_bad_copy_counts_and_no_rows(self):
        for copies in (0, -1, 1.5):
            self.assert_scale_error(lambda: TESTER.copied_rows(copies), "whole number of 1 or more")
        self.assert_scale_error(lambda: ScaleTester([]), "no rows")


class TestMeasuring(ScaleTestCase):
    """Checks the sizes scale exactly and every stage is timed."""

    def test_sizes_grow_exactly_with_the_copies(self):
        for key in ("rows", "records", "baskets", "members"):
            self.assertEqual(THREE[key], 3 * ONE[key], key)

    def test_every_stage_is_timed(self):
        for key, _, _ in ScaleTester.STAGES:
            self.assertTrue(ONE[key] > 0 and THREE[key] > 0, key)

    def test_growth_rows(self):
        rows = TESTER.growth_rows([ONE, THREE])
        self.assertEqual([row["stage"] for row in rows], [name for _, name, _ in ScaleTester.STAGES])
        self.assertTrue(all(row["size_ratio"] == 3.0 for row in rows))
        self.assertEqual(rows[0]["time_ratio"], round(THREE["clean_ms"] / ONE["clean_ms"], 1))

    def test_date_tree_finds_the_week(self):
        pairs = [("2015-03-01", 1), ("2015-03-08", 2), ("2015-03-07", 3)]
        self.assertEqual(TESTER.build_and_search(pairs), 2)


class TestSaving(ScaleTestCase):
    """Checks saving and reading the results back."""

    def tearDown(self):
        if os.path.exists(PATH):
            os.remove(PATH)

    def test_save_and_read_back(self):
        TESTER.save([ONE, THREE], PATH)
        results = ScaleTester.read(PATH)
        self.assertEqual([row["copies"] for row in results], [1, 3])
        self.assertEqual(results[1]["records"], THREE["records"])
        self.assertAlmostEqual(results[0]["graph_ms"], ONE["graph_ms"], places=3)

    def test_missing_file_reads_as_nothing(self):
        self.assertEqual(ScaleTester.read("test_data/no_such_scale.csv"), [])

    def test_damaged_file_is_refused(self):
        os.makedirs("test_data", exist_ok=True)
        with open(PATH, "w", encoding="utf-8") as file:
            file.write("copies,rows\nmany,lots\n")
        self.assert_scale_error(lambda: ScaleTester.read(PATH), "could not be read")


if __name__ == "__main__":
    unittest.main()
