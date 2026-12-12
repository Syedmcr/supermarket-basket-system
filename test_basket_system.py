"""Unit tests for BasketSystem. Run from the project folder: python -m unittest test_basket_system -v"""

import os
import unittest

from basket_system import BasketSystem
from data_loader import DataLoadError

OUTPUT = "test_data/system_output"
LOG_FILE = OUTPUT + "/logs/activity.log"
UPLOAD_FILE = OUTPUT + "/uploads/one_row.csv"
DATASET = "data/Supermarket_dataset_PAI.csv"


def remove_test_output() -> None:
    """Deletes the test log file and its folders if they exist (the tests write nothing else there)."""
    for path in (LOG_FILE, UPLOAD_FILE):
        if os.path.exists(path):
            os.remove(path)
    for folder in (OUTPUT + "/logs", OUTPUT + "/uploads", OUTPUT):
        if os.path.exists(folder):
            os.rmdir(folder)


def fresh_system() -> BasketSystem:
    """Returns a system on an in-memory database with no test output left from earlier runs."""
    remove_test_output()
    return BasketSystem(":memory:", OUTPUT)


def tidy_up(system: BasketSystem) -> None:
    """Closes the system and deletes its test output."""
    system.close()
    remove_test_output()


class TestBasketSystem(unittest.TestCase):
    """Checks loading, refreshing, example queries and logging through the whole system."""

    def test_new_system_has_no_data(self):
        system = fresh_system()
        self.assertEqual(system.has_data(), False)
        system.close()

    def test_load_dataset_stores_everything_and_reports(self):
        system = fresh_system()
        report = system.load_dataset(DATASET)
        self.assertEqual(report["rows_read"], 38765)
        self.assertEqual(report["table_counts"], {"members": 3898, "items": 167, "transactions": 14963,
                                                  "basket_items": 38006})
        self.assertEqual(system.has_data(), True)
        self.assertTrue("Loaded 'data/Supermarket_dataset_PAI.csv'" in system.logger.read_entries()[0][-1]["message"])
        tidy_up(system)

    def test_refresh_replaces_data_and_undoes_edits(self):
        system = fresh_system()
        system.load_dataset(DATASET)
        system.repository.delete_item("1808", "21-07-2015", "tropical fruit")
        report = system.load_dataset(DATASET)
        self.assertEqual(report["table_counts"]["basket_items"], 38006)
        tidy_up(system)

    def test_load_from_bad_path_raises_and_keeps_data(self):
        system = fresh_system()
        system.load_dataset(DATASET)
        message = ""
        try:
            system.load_dataset("data/missing.csv")
        except DataLoadError as error:
            message = str(error)
        self.assertTrue("could not be found" in message)
        self.assertEqual(system.has_data(), True)
        tidy_up(system)

    def test_query_library_runs_on_the_systems_database(self):
        system = fresh_system()
        system.load_dataset(DATASET)
        self.assertEqual(system.queries.run("Most bought items", [1])["rows"], [("whole milk", 2502)])
        tidy_up(system)

    def test_uploaded_file_is_saved_and_loads(self):
        system = fresh_system()
        with open("test_data/one_row.csv", "rb") as file:
            content = file.read()
        path = system.save_upload("one_row.csv", content)
        report = system.load_dataset(path)
        self.assertEqual(report["table_counts"]["basket_items"], 1)
        self.assertTrue("Uploaded 'one_row.csv'" in system.logger.read_entries()[0][-2]["message"])
        tidy_up(system)

    def test_upload_that_is_not_csv_is_refused(self):
        system = fresh_system()
        message = ""
        try:
            system.save_upload("notes.txt", b"hello")
        except DataLoadError as error:
            message = str(error)
        self.assertTrue("Please upload a .csv file" in message)
        tidy_up(system)

    def test_queries_on_empty_database_return_no_rows(self):
        system = fresh_system()
        self.assertEqual(system.queries.run("Most bought items")["rows"], [])
        tidy_up(system)

    def test_check_dataset_reports_without_storing(self):
        system = fresh_system()
        system.load_dataset(DATASET)
        result = system.check_dataset("test_data/check_mixed.csv")
        counts = system.database.table_counts()
        tidy_up(system)
        self.assertEqual(counts["basket_items"], 38006)  # the database is unchanged
        self.assertEqual(result["would_store"], {"records": 3, "baskets": 3, "members": 3, "items": 3,
                                                 "first_date": "2014-01-01", "last_date": "2015-07-21"})
        report = result["report"]
        self.assertEqual((report["rows_read"], report["repeated_rows"], report["records_out"]), (7, 1, 3))
        self.assertEqual([row for row, _ in report["rows_set_aside"]], [4, 5, 6])
        self.assertEqual(report["names_changed"], {" Tropical  Fruit": 1, "UHT-milk": 1})

    def test_check_of_the_real_dataset_matches_what_loading_stores(self):
        system = fresh_system()
        would_store = system.check_dataset(DATASET)["would_store"]
        counts = system.load_dataset(DATASET)["table_counts"]
        tidy_up(system)
        self.assertEqual((would_store["records"], would_store["baskets"], would_store["members"], would_store["items"]),
                         (counts["basket_items"], counts["transactions"], counts["members"], counts["items"]))
        self.assertEqual((would_store["first_date"], would_store["last_date"]), ("2014-01-01", "2015-12-30"))

    def test_check_dataset_sample_before_and_after(self):
        system = fresh_system()
        sample = system.check_dataset("test_data/check_mixed.csv")["sample"]
        has_data = system.has_data()
        tidy_up(system)
        self.assertEqual(has_data, False)
        self.assertEqual(len(sample), 7)
        self.assertEqual((sample[1]["item (raw)"], sample[1]["item"], sample[1]["date"], sample[1]["result"]),
                         (" Tropical  Fruit", "tropical fruit", "2015-07-21", "kept"))
        self.assertEqual((sample[2]["row"], sample[2]["member"]), (4, None))
        self.assertTrue(sample[2]["result"].startswith("set aside: invalid member number 'abc'"))

    def test_check_dataset_sample_size(self):
        system = fresh_system()
        self.assertEqual(len(system.check_dataset("test_data/check_mixed.csv", 2)["sample"]), 2)
        self.assertEqual(len(system.check_dataset("test_data/check_mixed.csv", 1)["sample"]), 1)
        tidy_up(system)

    def test_check_dataset_with_only_bad_rows_would_store_nothing(self):
        system = fresh_system()
        result = system.check_dataset("test_data/all_rows_bad.csv")
        tidy_up(system)
        self.assertEqual(result["would_store"]["records"], 0)
        self.assertEqual((result["would_store"]["first_date"], result["would_store"]["last_date"]), (None, None))

    def test_check_dataset_bad_files_refused(self):
        system = fresh_system()
        for path, expected in (("data/missing.csv", "could not be found"),
                               ("test_data/missing_member.csv", "missing the column(s): Member_number"),
                               ("test_data/empty.csv", "is empty")):
            message = ""
            try:
                system.check_dataset(path)
            except DataLoadError as error:
                message = str(error)
            self.assertTrue(expected in message, f"Expected '{expected}', got '{message}'")
        tidy_up(system)

    def test_load_history_before_any_load(self):
        system = fresh_system()
        self.assertEqual(system.load_history(), {"last_load": None, "edits_since": []})
        tidy_up(system)

    def test_load_history_counts_edits_since_the_last_load(self):
        system = fresh_system()
        system.load_dataset("test_data/one_row.csv")
        system.logger.log_action("Add an item: member 1808, 21-07-2015, butter, quantity 1")
        system.load_dataset(DATASET)
        system.logger.log_action("Delete an item: member 1808, 21-07-2015, butter")
        system.logger.log_error("Loaded 'broken.csv' failed")  # an error is never a load, so edits are not reset
        system.logger.log_action("Viewed statistics for all data")  # not an edit
        system.logger.log_action("Change a quantity: member 1808, 21-07-2015, tropical fruit, quantity 2")
        history = system.load_history()
        system.load_dataset(DATASET)
        after_reload = system.load_history()
        tidy_up(system)
        self.assertTrue(history["last_load"]["message"].startswith(f"Loaded '{DATASET}': 38765 rows read"))
        self.assertEqual([entry["message"].split(":")[0] for entry in history["edits_since"]],
                         ["Delete an item", "Change a quantity"])
        self.assertEqual(after_reload["edits_since"], [])

if __name__ == "__main__":
    unittest.main()
