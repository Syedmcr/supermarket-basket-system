"""Unit tests for DataLoader. Run from the project folder: python -m unittest test_data_loader -v"""

import unittest

from data_loader import DataLoader, DataLoadError

DATASET = "data/Supermarket_dataset_PAI.csv"
FIXTURES = "test_data/"


class TestDataLoaderValidFiles(unittest.TestCase):
    """Checks that well-formed files load correctly."""

    def test_real_dataset_loads_every_row(self):
        rows = DataLoader(DATASET).load()
        self.assertEqual(len(rows), 38765)

    def test_real_dataset_rows_have_exactly_the_required_columns(self):
        rows = DataLoader(DATASET).load()
        self.assertEqual(tuple(rows[0].keys()), DataLoader.REQUIRED_COLUMNS)

    def test_first_row_keeps_raw_text(self):
        rows = DataLoader(DATASET).load()
        self.assertEqual(rows[0], {"Member_number": "1808", "Date": "21-07-2015", "itemDescription": "tropical fruit"})

    def test_header_only_file_gives_no_rows(self):
        self.assertEqual(DataLoader(FIXTURES + "header_only.csv").load(), [])

    def test_one_row_file_gives_one_row(self):
        rows = DataLoader(FIXTURES + "one_row.csv").load()
        self.assertEqual(len(rows), 1)

    def test_columns_in_different_order_still_load(self):
        rows = DataLoader(FIXTURES + "reordered.csv").load()
        self.assertEqual(rows, [{"Member_number": "1808", "Date": "21-07-2015", "itemDescription": "tropical fruit"}])

    def test_extra_column_is_ignored(self):
        rows = DataLoader(FIXTURES + "extra_column.csv").load()
        self.assertEqual(rows, [{"Member_number": "1808", "Date": "21-07-2015", "itemDescription": "tropical fruit"}])

    def test_short_row_gives_none_for_missing_value(self):
        rows = DataLoader(FIXTURES + "short_row.csv").load()
        self.assertEqual(rows[0]["itemDescription"], None)


class TestDataLoaderErrors(unittest.TestCase):
    """Checks that problem files raise DataLoadError with a clear message."""

    def assert_load_error(self, filename: str, expected_text: str):
        """Asserts that loading the file raises DataLoadError whose message contains the expected text."""
        message = ""
        try:
            DataLoader(filename).load()
        except DataLoadError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")

    def test_missing_file(self):
        self.assert_load_error(FIXTURES + "does_not_exist.csv", "could not be found")

    def test_empty_file(self):
        self.assert_load_error(FIXTURES + "empty.csv", "is empty")

    def test_missing_member_column(self):
        self.assert_load_error(FIXTURES + "missing_member.csv", "missing the column(s): Member_number.")

    def test_missing_date_column(self):
        self.assert_load_error(FIXTURES + "missing_date.csv", "missing the column(s): Date.")

    def test_missing_item_column(self):
        self.assert_load_error(FIXTURES + "missing_item.csv", "missing the column(s): itemDescription.")

    def test_all_columns_missing_are_all_named(self):
        self.assert_load_error(FIXTURES + "missing_all.csv",
                               "missing the column(s): Member_number, Date, itemDescription.")

    def test_header_with_stray_space_counts_as_missing_and_shows_headers_found(self):
        self.assert_load_error(FIXTURES + "spaced_header.csv", "Columns found: Member_number,  Date, itemDescription.")


if __name__ == "__main__":
    unittest.main()
