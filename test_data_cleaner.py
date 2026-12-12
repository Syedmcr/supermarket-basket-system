"""Unit tests for DataCleaner. Run from the project folder: python -m unittest test_data_cleaner -v"""

import unittest

from data_cleaner import DataCleaner
from data_loader import DataLoader


REAL_CLEANER = DataCleaner()
REAL_RECORDS = REAL_CLEANER.clean(DataLoader("data/Supermarket_dataset_PAI.csv").load())


def raw_row(member: str | None = "1808", date: str | None = "21-07-2015", item: str | None = "tropical fruit") -> dict:
    """Builds one raw row in the shape DataLoader returns."""
    return {"Member_number": member, "Date": date, "itemDescription": item}


class TestDataCleanerRealDataset(unittest.TestCase):
    """Checks the cleaner against figures measured on the provided dataset."""

    def test_rows_read(self):
        self.assertEqual(REAL_CLEANER.report["rows_read"], 38765)

    def test_no_rows_set_aside(self):
        self.assertEqual(REAL_CLEANER.report["rows_set_aside"], [])

    def test_records_out(self):
        self.assertEqual(len(REAL_RECORDS), 38006)
        self.assertEqual(REAL_CLEANER.report["records_out"], 38006)

    def test_quantities_add_back_up_to_rows_read(self):
        self.assertEqual(sum(record["quantity"] for record in REAL_RECORDS), 38765)

    def test_repeats(self):
        self.assertEqual(REAL_CLEANER.report["repeated_rows"], 759)
        self.assertEqual(REAL_CLEANER.report["repeated_combinations"], 732)

    def test_names_changed(self):
        self.assertEqual(REAL_CLEANER.report["names_changed"],
                         {"cream cheese ": 358, "UHT-milk": 323, "Instant food products": 60, "roll products ": 82})

    def test_distinct_items_and_baskets(self):
        self.assertEqual(len(set([record["item"] for record in REAL_RECORDS])), 167)
        self.assertEqual(len(REAL_CLEANER.group_baskets(REAL_RECORDS)), 14963)

    def test_first_record(self):
        self.assertEqual(REAL_RECORDS[0], {"basket_id": "1808_2015-07-21", "member_number": 1808,
                                           "date": "2015-07-21", "item": "tropical fruit", "quantity": 1})


class TestDataCleanerBoundaries(unittest.TestCase):
    """Checks edge cases with small hand-made rows."""

    def set_aside_reasons(self, rows: list[dict]) -> list[tuple[int, str]]:
        """Cleans the rows with a new cleaner and returns the (row number, reason) pairs that were set aside."""
        cleaner = DataCleaner()
        cleaner.clean(rows)
        return cleaner.report["rows_set_aside"]

    def test_empty_input(self):
        cleaner = DataCleaner()
        self.assertEqual(cleaner.clean([]), [])
        self.assertEqual(cleaner.report["rows_read"], 0)

    def test_one_row(self):
        cleaner = DataCleaner()
        self.assertEqual(len(cleaner.clean([raw_row()])), 1)

    def test_none_value_is_set_aside(self):
        self.assertEqual(self.set_aside_reasons([raw_row(item=None)]), [(2, "missing value in column itemDescription")])

    def test_empty_value_is_set_aside(self):
        self.assertEqual(self.set_aside_reasons([raw_row(member="")]), [(2, "missing value in column Member_number")])

    def test_spaces_only_value_is_set_aside(self):
        self.assertEqual(self.set_aside_reasons([raw_row(date="   ")]), [(2, "missing value in column Date")])

    def test_row_numbers_count_from_two(self):
        reasons = self.set_aside_reasons([raw_row(), raw_row(), raw_row(item="")])
        self.assertEqual(reasons[0][0], 4)

    def test_invalid_member_numbers(self):
        for text in ("abc", "0", "-5", "12.5"):
            reasons = self.set_aside_reasons([raw_row(member=text)])
            self.assertEqual(len(reasons), 1, f"member '{text}' should be set aside")
            self.assertTrue("invalid member number" in reasons[0][1])

    def test_smallest_valid_member_number(self):
        cleaner = DataCleaner()
        self.assertEqual(cleaner.clean([raw_row(member="1")])[0]["member_number"], 1)

    def test_invalid_dates(self):
        for text in ("31-02-2015", "29-02-2015", "00-01-2015", "32-01-2015", "01-13-2015", "2015-07-21", "21/07/2015"):
            reasons = self.set_aside_reasons([raw_row(date=text)])
            self.assertEqual(len(reasons), 1, f"date '{text}' should be set aside")
            self.assertTrue("invalid date" in reasons[0][1])

    def test_leap_day_and_month_ends_are_valid(self):
        cleaner = DataCleaner()
        for text, expected in (("29-02-2016", "2016-02-29"), ("31-12-2015", "2015-12-31"), ("01-01-2014", "2014-01-01")):
            self.assertEqual(cleaner.clean([raw_row(date=text)])[0]["date"], expected)

    def test_same_row_three_times_gives_quantity_three(self):
        cleaner = DataCleaner()
        records = cleaner.clean([raw_row(), raw_row(), raw_row()])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["quantity"], 3)
        self.assertEqual(cleaner.report["repeated_rows"], 2)
        self.assertEqual(cleaner.report["repeated_combinations"], 1)

    def test_same_item_on_two_dates_gives_two_records(self):
        cleaner = DataCleaner()
        records = cleaner.clean([raw_row(date="21-07-2015"), raw_row(date="22-07-2015")])
        self.assertEqual(len(records), 2)
        self.assertEqual(cleaner.report["repeated_rows"], 0)

    def test_names_differing_only_in_format_are_counted_together(self):
        cleaner = DataCleaner()
        records = cleaner.clean([raw_row(item="UHT-milk"), raw_row(item="uht-milk ")])
        self.assertEqual(records[0]["quantity"], 2)
        self.assertEqual(cleaner.report["names_changed"], {"UHT-milk": 1, "uht-milk ": 1})

    def test_tidy_item(self):
        cleaner = DataCleaner()
        self.assertEqual(cleaner.tidy_item("  UHT-milk "), "uht-milk")
        self.assertEqual(cleaner.tidy_item("cream   cheese"), "cream cheese")
        self.assertEqual(cleaner.tidy_item("whole milk"), "whole milk")

    def test_display_date(self):
        cleaner = DataCleaner()
        self.assertEqual(cleaner.display_date("2015-07-21"), "Tue 21 Jul 2015")
        self.assertEqual(cleaner.display_date("2016-02-29"), "Mon 29 Feb 2016")
        self.assertEqual(cleaner.display_date("2014-01-01"), "Wed 01 Jan 2014")

    def test_basket_id(self):
        cleaner = DataCleaner()
        self.assertEqual(cleaner.make_basket_id(1808, "2015-07-21"), "1808_2015-07-21")

    def test_group_baskets(self):
        cleaner = DataCleaner()
        records = cleaner.clean([raw_row(item="whole milk"), raw_row(item="yogurt"),
                                      raw_row(member="2552", item="whole milk")])
        self.assertEqual(cleaner.group_baskets(records),
                         {"1808_2015-07-21": ["whole milk", "yogurt"], "2552_2015-07-21": ["whole milk"]})

    def test_group_baskets_of_nothing(self):
        cleaner = DataCleaner()
        self.assertEqual(cleaner.group_baskets([]), {})



class TestCleanRow(unittest.TestCase):
    """Checks clean_row, the single-row rule clean() and the load-page preview share."""

    def test_good_row(self):
        self.assertEqual(DataCleaner().clean_row({"Member_number": "1808", "Date": "21-07-2015",
                                                  "itemDescription": " Tropical  Fruit"}),
                         (1808, "2015-07-21", "tropical fruit"))

    def test_bad_rows_give_their_reason(self):
        for row, expected in (({"Member_number": "abc", "Date": "21-07-2015", "itemDescription": "milk"},
                               "invalid member number 'abc'"),
                              ({"Member_number": "1", "Date": "31-02-2015", "itemDescription": "milk"},
                               "invalid date '31-02-2015'"),
                              ({"Member_number": "1", "Date": "01-01-2015", "itemDescription": " "},
                               "missing value in column itemDescription")):
            message = ""
            try:
                DataCleaner().clean_row(row)
            except ValueError as error:
                message = str(error)
            self.assertTrue(expected in message, f"Expected '{expected}', got '{message}'")


class TestColumnProfile(unittest.TestCase):
    """Checks the column profile against test_data/check_mixed.csv worked by hand, and the real file (D-77)."""

    def setUp(self):
        self.profile = {row["column"]: row for row in DataCleaner().profile(
            DataLoader("test_data/check_mixed.csv").load())}

    def test_member_column(self):
        member = self.profile["Member_number"]  # 1808 ×2, abc, 2552 ×3, 3000
        self.assertEqual((member["filled"], member["missing"], member["different"], member["invalid"]), (7, 0, 4, 1))
        self.assertEqual((member["invalid_examples"], member["summary"]), (["abc"], "1808 to 3000"))

    def test_date_column(self):
        date = self.profile["Date"]  # 31-02-2015 is not a real date
        self.assertEqual((date["different"], date["invalid"], date["invalid_examples"]), (4, 1, ["31-02-2015"]))
        self.assertEqual(date["summary"], "Wed 01 Jan 2014 to Tue 21 Jul 2015")

    def test_item_column(self):
        item = self.profile["itemDescription"]  # one blank; ' Tropical  Fruit' and 'UHT-milk' change when tidied
        self.assertEqual((item["filled"], item["missing"], item["different"], item["invalid"]), (6, 1, 4, 0))
        self.assertEqual(item["summary"], "3 items after tidying; most common 'whole milk' (3 rows); 2 names "
                                          "changed by tidying")

    def test_real_file_and_no_rows(self):
        profile = REAL_CLEANER.profile(DataLoader("data/Supermarket_dataset_PAI.csv").load())
        self.assertEqual([(row["filled"], row["missing"], row["different"], row["invalid"]) for row in profile],
                         [(38765, 0, 3898, 0), (38765, 0, 728, 0), (38765, 0, 167, 0)])
        self.assertEqual([row["summary"] for row in DataCleaner().profile([])], ["no valid values"] * 3)


class TestRejections(unittest.TestCase):
    """Checks the set-aside rows with their raw values and the counts by reason (D-78)."""

    def test_mixed_file(self):
        rows = DataLoader("test_data/check_mixed.csv").load()
        cleaner = DataCleaner()
        cleaner.clean(rows)
        details, kinds = cleaner.rejections(rows)
        self.assertEqual([(row, member, date, item) for row, _, member, date, item in details],
                         [(4, "abc", "21-07-2015", "whole milk"), (5, "2552", "31-02-2015", "whole milk"),
                          (6, "2552", "05-01-2015", "")])
        self.assertEqual(kinds, [("invalid date", 1), ("invalid member number", 1),
                                 ("missing value in column itemDescription", 1)])

    def test_nothing_set_aside(self):
        self.assertEqual(REAL_CLEANER.rejections([]), ([], []))  # the real file sets nothing aside
        self.assertEqual(DataCleaner().rejections([]), ([], []))  # clean() not run yet

if __name__ == "__main__":
    unittest.main()
