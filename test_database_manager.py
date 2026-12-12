"""Unit tests for DatabaseManager. Run from the project folder: python -m unittest test_database_manager -v"""

import sqlite3
import unittest

from data_cleaner import DataCleaner
from data_loader import DataLoader
from database_manager import DatabaseError, DatabaseManager

CLEANER = DataCleaner()
REAL_RECORDS = CLEANER.clean(DataLoader("data/Supermarket_dataset_PAI.csv").load())


def new_database() -> DatabaseManager:
    """Returns a DatabaseManager on a fresh in-memory database with the tables created."""
    database = DatabaseManager(":memory:")
    database.create_tables()
    return database


def record(member: int = 1808, date: str = "2015-07-21", item: str = "tropical fruit", quantity: int | None = 1) -> dict:
    """Builds one clean record in the shape DataCleaner returns."""
    return {"basket_id": f"{member}_{date}", "member_number": member, "date": date, "item": item, "quantity": quantity}


class TestDatabaseManagerRealDataset(unittest.TestCase):
    """Checks loading the full cleaned dataset."""

    def test_table_counts(self):
        database = new_database()
        counts = database.load_records(REAL_RECORDS)
        self.assertEqual(counts, {"members": 3898, "items": 167, "transactions": 14963, "basket_items": 38006})
        database.close()

    def test_quantities_add_up_to_rows_in_csv(self):
        database = new_database()
        database.load_records(REAL_RECORDS)
        total = database.connection.execute("SELECT SUM(quantity) FROM basket_items;").fetchone()[0]
        self.assertEqual(total, 38765)
        database.close()

    def test_basket_rebuilt_with_join_matches_cleaner(self):
        database = new_database()
        database.load_records(REAL_RECORDS)
        rows = database.connection.execute(
            """SELECT items.item_name
               FROM basket_items
               JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
               JOIN items ON basket_items.item_id = items.item_id
               WHERE transactions.basket_code = ?;""", ("1808_2015-07-21",)).fetchall()
        expected = CLEANER.group_baskets(REAL_RECORDS)["1808_2015-07-21"]
        self.assertEqual(sorted([row[0] for row in rows]), sorted(expected))
        database.close()


class TestDatabaseManagerBoundaries(unittest.TestCase):
    """Checks edge cases, refresh, rollback and the enforced rules."""

    def test_new_tables_are_empty(self):
        database = new_database()
        self.assertEqual(database.table_counts(), {"members": 0, "items": 0, "transactions": 0, "basket_items": 0})
        database.close()

    def test_create_tables_twice_is_safe(self):
        database = new_database()
        database.create_tables()
        self.assertEqual(database.table_counts()["members"], 0)
        database.close()

    def test_empty_records(self):
        database = new_database()
        self.assertEqual(database.load_records([]),
                         {"members": 0, "items": 0, "transactions": 0, "basket_items": 0})
        database.close()

    def test_one_record(self):
        database = new_database()
        self.assertEqual(database.load_records([record()]),
                         {"members": 1, "items": 1, "transactions": 1, "basket_items": 1})
        database.close()

    def test_quantity_is_stored(self):
        database = new_database()
        database.load_records([record(quantity=3)])
        self.assertEqual(database.connection.execute("SELECT quantity FROM basket_items;").fetchone()[0], 3)
        database.close()

    def test_loading_twice_replaces_instead_of_doubling(self):
        database = new_database()
        database.load_records([record(), record(item="yogurt")])
        self.assertEqual(database.load_records([record(), record(item="yogurt")])["basket_items"], 2)
        database.close()

    def test_failed_load_keeps_previous_data(self):
        database = new_database()
        database.load_records([record()])
        message = ""
        try:
            database.load_records([record(item="yogurt"), record(item="whole milk", quantity=None)])
        except DatabaseError as error:
            message = str(error)
        self.assertTrue("No changes were made" in message, f"Expected a DatabaseError, got '{message}'")
        self.assertEqual(database.table_counts(), {"members": 1, "items": 1, "transactions": 1, "basket_items": 1})
        database.close()

    def test_foreign_key_to_missing_transaction_is_refused(self):
        database = new_database()
        database.load_records([record()])
        refused = False
        try:
            with database.connection:
                database.connection.execute(
                    "INSERT INTO basket_items (transaction_id, item_id, quantity) VALUES (999, 1, 1);")
        except sqlite3.IntegrityError:
            refused = True
        self.assertTrue(refused, "A basket item pointing at a missing transaction should be refused")
        database.close()

    def test_same_item_twice_in_one_basket_is_refused(self):
        database = new_database()
        database.load_records([record()])
        refused = False
        try:
            with database.connection:
                database.connection.execute(
                    "INSERT INTO basket_items (transaction_id, item_id, quantity) VALUES (1, 1, 1);")
        except sqlite3.IntegrityError:
            refused = True
        self.assertTrue(refused, "A second row for the same item in the same basket should be refused")
        database.close()

    def test_three_indexes_exist(self):
        database = new_database()
        rows = database.connection.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND name LIKE 'idx_%';")
        self.assertEqual(sorted([row[0] for row in rows.fetchall()]),
                         ["idx_basket_items_item", "idx_transactions_date", "idx_transactions_member",
                          "idx_transactions_member_date"])
        database.close()

    def test_second_basket_for_same_member_and_date_is_refused(self):
        database = new_database()
        database.load_records([record()])
        refused = False
        try:
            with database.connection:  # a different basket_code, but the same member and date
                database.connection.execute("INSERT INTO transactions (basket_code, member_number, transaction_date) "
                                            "VALUES ('other code', 1808, '2015-07-21');")
        except sqlite3.IntegrityError:
            refused = True
        self.assertTrue(refused, "One member can have only one basket per date")
        database.close()

    def test_same_member_on_another_date_is_allowed(self):
        database = new_database()
        database.load_records([record(), record(date="2015-07-22")])
        self.assertEqual(database.table_counts()["transactions"], 2)
        database.close()

    def test_rule_is_added_to_an_existing_database(self):
        database = new_database()
        database.load_records([record()])
        database.connection.execute("DROP INDEX idx_transactions_member_date;")  # an older database without it
        database.create_tables()
        names = [row[0] for row in database.connection.execute("SELECT name FROM sqlite_master WHERE type = 'index';")]
        self.assertTrue("idx_transactions_member_date" in names)
        database.close()



class TestRollbackDemo(unittest.TestCase):
    """Checks that the rollback demo shows the changes inside the transaction and leaves the data unchanged (D-79)."""

    def setUp(self):
        self.database = new_database()
        self.database.load_records([record(item="tropical fruit", quantity=2), record(item="whole milk"),
                                    record(member=2000, item="soda")])

    def tearDown(self):
        self.database.close()

    def test_a_failing_step_rolls_everything_back(self):
        result = self.database.rollback_demo("1808_2015-07-21")
        self.assertEqual([snapshot for _, _, snapshot in result["steps"]], [(2, 3), (2, 5), (1, 2), None, (2, 3)])
        self.assertTrue(result["unchanged"])
        self.assertTrue("FOREIGN KEY" in result["ended"])
        self.assertEqual(self.database.connection.execute(
            "SELECT quantity FROM basket_items ORDER BY transaction_id, item_id;").fetchall(), [(2,), (1,), (1,)])

    def test_cancelling_rolls_back_too(self):
        result = self.database.rollback_demo("1808_2015-07-21", fail=False)
        self.assertEqual([label[:2] for label, _, _ in result["steps"]], ["Be", "1.", "2.", "Af"])
        self.assertEqual((result["steps"][-1][2], result["unchanged"]), ((2, 3), True))
        self.assertEqual(self.database.table_counts()["basket_items"], 3)

    def test_unknown_basket_and_later_writes_still_work(self):
        with self.assertRaises(DatabaseError):
            self.database.rollback_demo("1808_1999-01-01")
        self.database.rollback_demo("2000_2015-07-21")
        self.assertEqual(self.database.load_records([record()])["basket_items"], 1)  # no transaction left open

if __name__ == "__main__":
    unittest.main()
