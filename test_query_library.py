"""Unit tests for QueryLibrary. Run from the project folder: python -m unittest test_query_library -v"""

import sqlite3
import unittest

from data_cleaner import DataCleaner
from data_loader import DataLoader
from database_manager import DatabaseManager
from query_library import QueryError, QueryLibrary

RECORDS = DataCleaner().clean(DataLoader("data/Supermarket_dataset_PAI.csv").load())
DATABASE = DatabaseManager(":memory:")
DATABASE.create_tables()
DATABASE.load_records(RECORDS)
LIBRARY = QueryLibrary(DATABASE)


def python_count(key, records=RECORDS) -> dict:
    """Counts records per key straight from the cleaned records (independent of SQL)."""
    counts = {}
    for record in records:
        counts[key(record)] = counts.get(key(record), 0) + 1
    return counts


class LibraryTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises QueryError with the expected message."""

    def assert_query_error(self, action, expected_text: str):
        """Calls action() and asserts it raises QueryError whose message contains expected_text."""
        message = ""
        try:
            action()
        except QueryError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestLibraryQueries(LibraryTestCase):
    """Checks every library query against independent Python counts."""

    def test_every_query_runs_with_its_defaults_and_matches_its_headings(self):
        for name in LIBRARY.names():
            result = LIBRARY.run(name)
            if result["rows"]:
                self.assertEqual(len(result["rows"][0]), len(result["headings"]), name)
            self.assertTrue(result["milliseconds"] >= 0)

    def test_groups_and_names(self):
        self.assertEqual(LIBRARY.groups(), ["Items", "Members", "Baskets", "Time"])
        self.assertEqual(len(LIBRARY.names()), 10)
        self.assertEqual(LIBRARY.names("Time"), ["Baskets per day between two dates", "Busiest days"])

    def test_most_bought_items_and_limit_boundaries(self):
        self.assertEqual(LIBRARY.run("Most bought items")["rows"][0], ("whole milk", 2502))
        self.assertEqual(len(LIBRARY.run("Most bought items", [1])["rows"]), 1)
        self.assertEqual(len(LIBRARY.run("Most bought items", [1000])["rows"]), 167)

    def test_contains_is_matched_anywhere_and_ignores_case_and_spaces(self):
        result = LIBRARY.run("Items whose name contains…", ["  MILK "])
        self.assertEqual(sorted([row[0] for row in result["rows"]]), ["butter milk", "condensed milk", "uht-milk",
                                                                     "whole milk"])
        self.assertEqual(result["values"], ["%milk%"])

    def test_items_in_at_least_n_baskets(self):
        baskets = python_count(lambda r: r["item"])  # one record per item per basket
        expected = sorted([item for item, count in baskets.items() if count >= 1000])
        self.assertEqual(sorted([row[0] for row in LIBRARY.run("Items in at least N baskets")["rows"]]), expected)

    def test_members_with_at_least_n_trips(self):
        trips = {}
        for record in RECORDS:
            trips.setdefault(record["member_number"], set()).add(record["basket_id"])
        expected = len([member for member, baskets in trips.items() if len(baskets) >= 9])
        self.assertEqual(len(LIBRARY.run("Members with at least N trips")["rows"]), expected)
        self.assertEqual(LIBRARY.run("Members with at least N trips", [12])["rows"], [])  # nobody made 12 trips

    def test_one_members_baskets(self):
        rows = LIBRARY.run("One member's baskets", [1808])["rows"]
        self.assertEqual([row[1] for row in rows], ["2014-11-29", "2014-12-15", "2015-02-04", "2015-07-21"])
        self.assertEqual(sum(row[2] for row in rows), 10)
        self.assertEqual(LIBRARY.run("One member's baskets", [999999])["rows"], [])

    def test_members_who_have_no_baskets_uses_left_join(self):
        self.assertEqual(LIBRARY.run("Members who have no baskets")["rows"], [])
        database = DatabaseManager(":memory:")
        database.create_tables()
        database.load_records(RECORDS[:3])
        with database.connection:
            database.connection.execute("INSERT INTO members (member_number) VALUES (999999);")
        self.assertEqual(QueryLibrary(database).run("Members who have no baskets")["rows"], [(999999,)])

    def test_largest_baskets(self):
        rows = LIBRARY.run("Largest baskets", [3])["rows"]
        self.assertEqual([row[3] for row in rows], [10, 9, 9])

    def test_baskets_containing_an_item(self):
        expected = len([r for r in RECORDS if r["item"] == "whole milk"])
        self.assertEqual(len(LIBRARY.run("Baskets containing an item", ["whole milk", 100000])["rows"]), expected)
        self.assertEqual(LIBRARY.run("Baskets containing an item", ["caviar", 5])["rows"], [])

    def test_baskets_per_day_between_two_dates(self):
        rows = LIBRARY.run("Baskets per day between two dates", ["2015-03-01", "2015-03-31"])["rows"]
        self.assertEqual((len(rows), sum(row[1] for row in rows)), (31, 573))
        self.assertEqual(len(LIBRARY.run("Baskets per day between two dates", ["2015-03-01", "2015-03-01"])["rows"]), 1)

    def test_busiest_days(self):
        self.assertEqual(LIBRARY.run("Busiest days", [1])["rows"], [("2014-08-28", 39)])


class TestLibraryInputChecks(LibraryTestCase):
    """Checks that wrong values give clear messages."""

    def test_unknown_query(self):
        self.assert_query_error(lambda: LIBRARY.run("Cheapest items"), "There is no query called")

    def test_wrong_number_of_values(self):
        self.assert_query_error(lambda: LIBRARY.run("Most bought items", []), "needs 1 value(s)")

    def test_numbers_below_one_or_not_whole(self):
        self.assert_query_error(lambda: LIBRARY.run("Most bought items", [0]), "whole number of 1 or more")
        self.assert_query_error(lambda: LIBRARY.run("Most bought items", ["ten"]), "whole number of 1 or more")

    def test_blank_text(self):
        self.assert_query_error(lambda: LIBRARY.run("Items whose name contains…", ["  "]), "Please fill in")

    def test_start_date_after_end_date(self):
        self.assert_query_error(lambda: LIBRARY.run("Baskets per day between two dates", ["2015-03-31", "2015-03-01"]),
                                "is after the end date")


class TestTypedQueries(LibraryTestCase):
    """Checks the read-only query box: what it runs, what it refuses, and that writing works again afterwards."""

    def test_select_runs_with_column_names(self):
        result = LIBRARY.run_typed("SELECT COUNT(*) AS item_count FROM items;")
        self.assertEqual((result["headings"], result["rows"], result["cut_short"]), (["item_count"], [(167,)], False))

    def test_results_are_capped(self):
        result = LIBRARY.run_typed("SELECT basket_item_id FROM basket_items")
        self.assertEqual((len(result["rows"]), result["cut_short"]), (1000, True))

    def test_lower_case_select_and_spaces_are_fine(self):
        self.assertEqual(LIBRARY.run_typed("   select item_name from items where item_id = 1   ")["headings"],
                         ["item_name"])

    def test_empty_box(self):
        self.assert_query_error(lambda: LIBRARY.run_typed("   "), "Type a SELECT query first")

    def test_changes_are_refused(self):
        for text in ("DELETE FROM items", "DROP TABLE items", "UPDATE basket_items SET quantity = 9",
                     "INSERT INTO members VALUES (5)"):
            self.assert_query_error(lambda: LIBRARY.run_typed(text), "Only SELECT queries")
        self.assertEqual(DATABASE.table_counts()["items"], 167)

    def test_two_statements_are_refused(self):
        self.assert_query_error(lambda: LIBRARY.run_typed("SELECT 1; DELETE FROM items"), "Only one statement")
        self.assertEqual(DATABASE.table_counts()["items"], 167)

    def test_invalid_sql_gives_sqlites_reason(self):
        self.assert_query_error(lambda: LIBRARY.run_typed("SELECT * FROM nowhere"), "no such table: nowhere")

    def test_database_is_read_only_during_the_query(self):
        read_only = []
        original = LIBRARY.connection

        class Recorder:
            """Wraps the connection to record query_only while the typed SELECT runs."""
            def execute(self, sql, *parameters):
                if sql.lower().startswith("select"):
                    read_only.append(original.execute("PRAGMA query_only;").fetchone()[0])
                return original.execute(sql, *parameters)

        LIBRARY.connection = Recorder()
        try:
            LIBRARY.run_typed("SELECT 1")
        finally:
            LIBRARY.connection = original
        self.assertEqual(read_only, [1])

    def test_writing_works_again_after_a_query_and_after_an_error(self):
        LIBRARY.run_typed("SELECT 1")
        self.assertEqual(DATABASE.connection.execute("PRAGMA query_only;").fetchone()[0], 0)
        self.assert_query_error(lambda: LIBRARY.run_typed("SELECT * FROM nowhere"), "no such table")
        self.assertEqual(DATABASE.connection.execute("PRAGMA query_only;").fetchone()[0], 0)


class TestSchemaAndCounts(LibraryTestCase):
    """Checks the database overview shown on the page."""

    def test_schema_matches_database_manager(self):
        schema = LIBRARY.schema()
        self.assertEqual(len(schema), len(DatabaseManager.SCHEMA))
        self.assertTrue(schema[0].startswith("CREATE TABLE IF NOT EXISTS members ("))
        self.assertTrue("UNIQUE (transaction_id, item_id)" in schema[3])

    def test_table_counts(self):
        self.assertEqual(LIBRARY.table_counts(), {"members": 3898, "items": 167, "transactions": 14963,
                                                  "basket_items": 38006})


class TestQueryPlans(LibraryTestCase):
    """Checks EXPLAIN QUERY PLAN results (E-9): the member, date and item indexes are really used, a plan does not
    run the query, and every kind of step is explained in plain English."""

    def details(self, steps):
        return " | ".join(detail for _, detail in steps)

    def test_member_search_uses_the_member_index(self):
        self.assertIn("SEARCH transactions USING INDEX idx_transactions_member",
                      self.details(LIBRARY.plan("One member's baskets")))

    def test_date_range_uses_the_date_index(self):
        self.assertIn("idx_transactions_date", self.details(LIBRARY.plan("Baskets per day between two dates")))

    def test_item_search_uses_the_item_index(self):
        self.assertIn("SEARCH basket_items USING INDEX idx_basket_items_item",
                      self.details(LIBRARY.plan("Baskets containing an item")))

    def test_every_library_query_has_a_plan(self):
        for name in LIBRARY.names():
            self.assertTrue(len(LIBRARY.plan(name)) >= 1, name)

    def test_plan_checks_values_like_run(self):
        self.assert_query_error(lambda: LIBRARY.plan("Most bought items", [0]), "whole number of 1 or more")
        self.assert_query_error(lambda: LIBRARY.plan("No such query"), "There is no query called")

    def test_typed_plan_of_a_whole_table_read(self):
        self.assertEqual(LIBRARY.plan_typed("SELECT * FROM items;"), [(0, "SCAN items")])

    def test_typed_plan_refuses_changes_and_bad_sql(self):
        self.assert_query_error(lambda: LIBRARY.plan_typed("DELETE FROM items"), "Only SELECT queries")
        self.assert_query_error(lambda: LIBRARY.plan_typed("SELECT * FROM nowhere"), "could not plan")
        self.assertEqual(DATABASE.connection.execute("PRAGMA query_only;").fetchone()[0], 0)

    def test_nested_steps_are_indented_under_their_parent(self):
        steps = LIBRARY.plan_typed("SELECT item_id FROM items UNION SELECT item_id FROM basket_items")
        self.assertEqual([depth for depth, _ in steps], [0, 1, 2, 1, 2])
        self.assertEqual(steps[0][1], "MERGE (UNION)")

    def test_typed_plan_is_worked_out_read_only(self):
        read_only = []
        original = LIBRARY.connection

        class Recorder:
            """Wraps the connection to record query_only while the plan is worked out."""
            def execute(self, sql, *parameters):
                if sql.startswith("EXPLAIN QUERY PLAN"):
                    read_only.append(original.execute("PRAGMA query_only;").fetchone()[0])
                return original.execute(sql, *parameters)

        LIBRARY.connection = Recorder()
        try:
            LIBRARY.plan_typed("SELECT 1")
        finally:
            LIBRARY.connection = original
        self.assertEqual(read_only, [1])

    def test_a_constant_row_is_not_a_table(self):
        self.assertEqual(LIBRARY.plan_typed("SELECT 1"), [(0, "SCAN CONSTANT ROW")])
        self.assertEqual(LIBRARY.plan_summary([(0, "SCAN CONSTANT ROW")]), "Uses no index. Reads no table in full.")

    def test_planning_changes_nothing(self):
        before = LIBRARY.table_counts()
        LIBRARY.plan_typed("SELECT COUNT(*) FROM basket_items")
        self.assertEqual(LIBRARY.table_counts(), before)

    def test_explain_each_kind_of_step(self):
        explain = LIBRARY.explain_step
        self.assertEqual(explain("SCAN items"), "Reads every row of items.")
        self.assertEqual(explain("SEARCH transactions USING INTEGER PRIMARY KEY (rowid=?)"),
                         "Looks up rows of transactions directly by their primary key.")
        self.assertEqual(explain("SEARCH transactions USING INDEX idx_transactions_member (member_number=?)"),
                         "Finds the matching rows of transactions through the index idx_transactions_member, "
                         "without reading the whole table.")
        self.assertTrue(explain("SCAN transactions USING COVERING INDEX idx_transactions_date").startswith(
            "Reads all of transactions from the index idx_transactions_date"))
        self.assertTrue(explain("SEARCH items USING COVERING INDEX sqlite_autoindex_items_1 (item_name=?)").startswith(
            "Finds the matching rows of items in the index sqlite_autoindex_items_1 alone"))
        self.assertEqual(explain("USE TEMP B-TREE FOR ORDER BY"), "Builds a temporary sorted tree for ORDER BY.")
        self.assertEqual(explain("COMPOUND QUERY"), "SQLite step: COMPOUND QUERY.")

    def test_summary_lists_indexes_once_and_full_reads(self):
        steps = [(0, "SCAN members"), (0, "SEARCH transactions USING COVERING INDEX idx_transactions_member (x=?)"),
                 (0, "SEARCH t USING INDEX idx_transactions_member (x=?)")]
        self.assertEqual(LIBRARY.plan_summary(steps),
                         "Uses 1 index(es): idx_transactions_member. Reads every row of: members.")
        self.assertEqual(LIBRARY.plan_summary([(0, "USE TEMP B-TREE FOR ORDER BY")]),
                         "Uses no index. Reads no table in full.")



class BrokenDatabase:
    """The four tables without keys, unique rules or checks, holding one deliberate fault for each check (D-70).
    QueryLibrary only uses the `connection` attribute, so this stands in for a DatabaseManager."""

    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.executescript("""
            CREATE TABLE members (member_number INTEGER);
            CREATE TABLE items (item_id INTEGER, item_name TEXT);
            CREATE TABLE transactions (transaction_id INTEGER, basket_code TEXT, member_number INTEGER,
                                       transaction_date TEXT);
            CREATE TABLE basket_items (basket_item_id INTEGER, transaction_id INTEGER, item_id INTEGER,
                                       quantity INTEGER);
            INSERT INTO members VALUES (1), (2), (9);                      -- member 9 has no baskets
            INSERT INTO items VALUES (1, 'milk'), (2, 'bread'), (3, 'caviar');  -- caviar is in no basket
            INSERT INTO transactions VALUES
                (10, 'a', 1, '2015-01-01'),
                (11, 'b', 1, '2015-01-01'),   -- member 1 twice on 1 Jan
                (12, 'c', 7, '2015-01-02'),   -- member 7 does not exist
                (13, 'd', 2, '02-01-2015'),   -- date in the wrong form
                (14, 'e', 2, '2015-01-05');   -- no items
            INSERT INTO basket_items VALUES
                (100, 10, 1, 1), (101, 10, 1, 2),  -- milk twice in basket 10
                (102, 11, 2, 0),                   -- quantity 0
                (103, 12, 1, 1), (104, 13, 2, 1),
                (105, 99, 1, 1),                   -- basket 99 does not exist
                (106, 11, 8, 1);                   -- item 8 does not exist
        """)


class TestIntegrityChecks(unittest.TestCase):
    """Checks that every check passes on the real data and finds exactly its own fault in a broken database."""

    def test_real_data_passes_every_check(self):
        results = LIBRARY.run_checks()
        self.assertEqual(len(results), 9)
        for result in results:
            self.assertTrue(result["passed"] and result["count"] == 0 and result["examples"] == [], result["name"])

    def test_each_check_finds_its_fault(self):
        found = {result["name"]: result["examples"] for result in QueryLibrary(BrokenDatabase()).run_checks()}
        self.assertEqual(found, {
            "Baskets with no items": [(14, 2, "2015-01-05")],
            "Baskets whose member is missing": [(12, 7)],
            "Basket lines whose basket or item is missing": [(105, 99, 1), (106, 11, 8)],
            "Quantities below 1": [(102, 0)],
            "The same item twice in one basket": [(10, 1, 2)],
            "Two baskets for one member on one date": [(1, "2015-01-01", 2)],
            "Dates not in YYYY-MM-DD form": [(13, "02-01-2015")],
            "Items in no basket": [(3, "caviar")],
            "Members with no baskets": [(9,)]})

    def test_results_carry_kind_count_and_examples_limit(self):
        results = QueryLibrary(BrokenDatabase()).run_checks(examples=1)
        lines = [result for result in results if result["name"] == "Basket lines whose basket or item is missing"][0]
        self.assertEqual((lines["kind"], lines["count"], len(lines["examples"]), lines["passed"]), ("problem", 2, 1, False))
        self.assertEqual([result["kind"] for result in results].count("note"), 2)

    def test_every_check_is_a_select_with_matching_headings(self):
        broken = BrokenDatabase().connection
        for name, check in QueryLibrary.CHECKS.items():
            self.assertTrue(check["sql"].startswith("SELECT"), name)
            cursor = broken.execute(check["sql"])
            self.assertEqual(len(cursor.description), len(check["headings"]), name)

    def test_a_check_that_cannot_run_is_reported(self):
        empty = BrokenDatabase()
        empty.connection.execute("DROP TABLE members;")
        message = ""
        try:
            QueryLibrary(empty).run_checks()
        except QueryError as error:
            message = str(error)
        self.assertTrue("could not be run" in message and "no such table" in message)

if __name__ == "__main__":
    unittest.main()
