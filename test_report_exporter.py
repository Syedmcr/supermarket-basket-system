"""Unit tests for ReportExporter. Run from the project folder: python -m unittest test_report_exporter -v"""

import csv
import os
import unittest

from report_exporter import ExportError, ReportExporter

FOLDER = "test_data/exports"
RECORD = {"basket_id": "1808_2015-07-21", "member_number": 1808, "date": "2015-07-21", "item": "whole milk",
          "quantity": 2}


def read_back(path: str) -> list[list[str]]:
    """Reads a CSV file back as rows of text, then deletes it and the test folder if empty."""
    with open(path, "r", encoding="utf-8", newline="") as file:
        rows = [row for row in csv.reader(file)]
    os.remove(path)
    if len(os.listdir(FOLDER)) == 0:
        os.rmdir(FOLDER)
    return rows


class ExporterTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises ExportError."""

    def assert_export_error(self, action, expected_text: str):
        """Calls action() and asserts it raises ExportError whose message contains expected_text."""
        message = ""
        try:
            action()
        except ExportError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestReportExporter(ExporterTestCase):
    """Checks that exports can be read back exactly."""

    def test_records_round_trip(self):
        path = ReportExporter(FOLDER).export_records([RECORD], "records.csv")
        self.assertEqual(read_back(path), [ReportExporter.RECORD_COLUMNS,
                                           ["1808_2015-07-21", "1808", "2015-07-21", "whole milk", "2"]])

    def test_no_records_gives_header_only(self):
        path = ReportExporter(FOLDER).export_records([], "empty.csv")
        self.assertEqual(read_back(path), [ReportExporter.RECORD_COLUMNS])

    def test_table_round_trip(self):
        path = ReportExporter(FOLDER).export_table(["item", "total"], [("whole milk", 2502), ("soda", 1514)], "top.csv")
        self.assertEqual(read_back(path), [["item", "total"], ["whole milk", "2502"], ["soda", "1514"]])

    def test_value_containing_a_comma_stays_one_column(self):
        path = ReportExporter(FOLDER).export_table(["item", "total"], [("milk, whole", 1)], "comma.csv")
        self.assertEqual(read_back(path)[1], ["milk, whole", "1"])

    def test_exporting_again_replaces_the_file(self):
        exporter = ReportExporter(FOLDER)
        exporter.export_table(["a"], [[1], [2]], "again.csv")
        path = exporter.export_table(["a"], [[3]], "again.csv")
        self.assertEqual(read_back(path), [["a"], ["3"]])

    def test_folder_is_created_when_missing(self):
        self.assertTrue(not os.path.exists(FOLDER), "test folder should not exist before this test")
        path = ReportExporter(FOLDER).export_records([RECORD], "new_folder.csv")
        self.assertTrue(os.path.exists(path))
        read_back(path)

    def test_bad_file_names_refused(self):
        exporter = ReportExporter(FOLDER)
        self.assert_export_error(lambda: exporter.export_records([RECORD], "records.txt"), "ending in .csv")
        self.assert_export_error(lambda: exporter.export_records([RECORD], "../records.csv"), "plain name")


if __name__ == "__main__":
    unittest.main()
