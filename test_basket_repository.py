"""Unit tests for BasketRepository. Run from the project folder: python -m unittest test_basket_repository -v"""

import os
import unittest

from basket_repository import BasketRepository, RepositoryError
from data_cleaner import DataCleaner
from data_loader import DataLoader
from database_manager import DatabaseManager

REAL_RECORDS = DataCleaner().clean(DataLoader("data/Supermarket_dataset_PAI.csv").load())
REAL_DATABASE = DatabaseManager(":memory:")
REAL_DATABASE.create_tables()
REAL_DATABASE.load_records(REAL_RECORDS)
REAL = BasketRepository(REAL_DATABASE)  # used read-only by the search tests


def small_repository() -> BasketRepository:
    """Returns a repository over a fresh database: 3 members, 3 baskets, 4 basket items, items known: 4."""
    database = DatabaseManager(":memory:")
    database.create_tables()
    database.load_records([
        {"basket_id": "1808_2015-07-21", "member_number": 1808, "date": "2015-07-21", "item": "whole milk", "quantity": 1},
        {"basket_id": "1808_2015-07-21", "member_number": 1808, "date": "2015-07-21", "item": "yogurt", "quantity": 2},
        {"basket_id": "2552_2015-01-05", "member_number": 2552, "date": "2015-01-05", "item": "tropical fruit", "quantity": 1},
        {"basket_id": "3000_2014-06-01", "member_number": 3000, "date": "2014-06-01", "item": "butter", "quantity": 1},
    ])
    return BasketRepository(database)


def member_records(repository: BasketRepository, member_text: str) -> list[dict]:
    """Returns every record for one member, using the combined search with only the member filter."""
    return repository.search(member_text=member_text)[0]


def python_sizes() -> dict[str, int]:
    """Counts the different items in each basket directly from the cleaned records (independent of SQL)."""
    sizes: dict[str, int] = {}
    for record in REAL_RECORDS:
        sizes[record["basket_id"]] = sizes.get(record["basket_id"], 0) + 1
    return sizes


def python_totals(start: str = "0000-00-00", end: str = "9999-99-99") -> dict[str, int]:
    """Adds up units bought per item in a period directly from the cleaned records (independent of SQL)."""
    totals: dict[str, int] = {}
    for record in REAL_RECORDS:
        if start <= record["date"] <= end:
            totals[record["item"]] = totals.get(record["item"], 0) + record["quantity"]
    return totals


def count_rows(repository: BasketRepository, table: str) -> int:
    """Returns how many rows a table holds (table names are fixed test constants)."""
    return repository.connection.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]


class RepositoryTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises RepositoryError with the expected message."""

    def assert_repository_error(self, action, expected_text: str):
        """Calls action() and asserts it raises RepositoryError whose message contains expected_text."""
        message = ""
        try:
            action()
        except RepositoryError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestCombinedSearch(RepositoryTestCase):
    """Checks every search filter on its own and in combination against independent Python counts."""

    def test_no_filters_returns_everything(self):
        records, sql, parameters = REAL.search()
        self.assertEqual(len(records), 38006)
        self.assertEqual(parameters, [])
        self.assertTrue("WHERE" not in sql)

    def test_member_filter(self):
        expected = [r for r in REAL_RECORDS if r["member_number"] == 1808]
        self.assertEqual(len(REAL.search(member_text="1808")[0]), len(expected))

    def test_item_filter_is_partial_and_tidied(self):
        records = REAL.search(item_text="  MILK ")[0]
        self.assertEqual(len(records), len([r for r in REAL_RECORDS if "milk" in r["item"]]))
        self.assertEqual(sorted(set([r["item"] for r in records])),
                         ["butter milk", "condensed milk", "uht-milk", "whole milk"])

    def test_single_day_period(self):
        expected = [r for r in REAL_RECORDS if r["date"] == "2015-07-21"]
        self.assertEqual(len(REAL.search(period=("2015-07-21", "2015-07-21"))[0]), len(expected))

    def test_whole_period_includes_first_and_last_dates(self):
        records = REAL.search(period=("2014-01-01", "2015-12-30"))[0]
        self.assertEqual((len(records), records[0]["date"], records[-1]["date"]), (38006, "2014-01-01", "2015-12-30"))

    def test_basket_size_filter_uses_whole_basket_size(self):
        sizes = python_sizes()
        records = REAL.search(min_size=8, max_size=10)[0]
        self.assertEqual(len(records), len([r for r in REAL_RECORDS if 8 <= sizes[r["basket_id"]] <= 10]))
        self.assertEqual(len(set([r["basket_id"] for r in records])), 96 + 19 + 1)

    def test_basket_size_boundaries(self):
        self.assertEqual(len(set([r["basket_id"] for r in REAL.search(min_size=1, max_size=1)[0]])), 205)
        self.assertEqual(len(set([r["basket_id"] for r in REAL.search(min_size=10, max_size=10)[0]])), 1)
        self.assertEqual(REAL.search(min_size=11)[0], [])

    def test_item_popularity_filter_at_exact_total(self):
        totals = python_totals()
        records = REAL.search(min_item_total=totals["whole milk"])[0]
        self.assertEqual(set([r["item"] for r in records]), {"whole milk"})
        self.assertEqual(set([r["item"] for r in REAL.search(min_item_total=totals["whole milk"] + 1)[0]]), set())

    def test_item_popularity_counts_within_the_period(self):
        totals = python_totals("2015-03-01", "2015-03-31")
        records = REAL.search(period=("2015-03-01", "2015-03-31"), min_item_total=60)[0]
        self.assertEqual(set([r["item"] for r in records]), set([item for item, units in totals.items() if units >= 60]))

    def test_all_filters_together(self):
        sizes, totals = python_sizes(), python_totals("2015-01-01", "2015-12-31")
        expected = [r for r in REAL_RECORDS if "milk" in r["item"] and "2015-01-01" <= r["date"] <= "2015-12-31"
                    and 3 <= sizes[r["basket_id"]] <= 6 and totals[r["item"]] >= 100]
        records, sql, parameters = REAL.search(item_text="milk", period=("2015-01-01", "2015-12-31"),
                                               min_size=3, max_size=6, min_item_total=100)
        self.assertEqual(len(records), len(expected))
        self.assertEqual(parameters, ["%milk%", "2015-01-01", "2015-12-31"])
        self.assertTrue("WHERE items.item_name LIKE ? AND transactions.transaction_date BETWEEN ? AND ?" in sql)

    def test_member_and_item_together(self):
        records, sql, parameters = REAL.search(member_text="1808", item_text="fruit")
        self.assertEqual(sorted([r["item"] for r in records]), ["citrus fruit", "tropical fruit"])
        self.assertEqual(parameters, [1808, "%fruit%"])

    def test_values_are_never_put_into_the_sql_text(self):
        sql = REAL.search(member_text="1808", item_text="milk'; DROP TABLE items; --")[1]
        self.assertTrue("DROP" not in sql and "1808" not in sql)
        self.assertEqual(len(REAL.item_names()), 167)

    def test_baskets_from_records(self):
        baskets = REAL.baskets_from(REAL.search(member_text="1808", item_text="fruit")[0])
        self.assertEqual([(b["basket_id"], b["basket_size"], b["matching_items"]) for b in baskets],
                         [("1808_2014-12-15", 3, "citrus fruit"), ("1808_2015-07-21", 3, "tropical fruit")])

    def test_baskets_from_no_records(self):
        self.assertEqual(REAL.baskets_from([]), [])

    def test_records_have_cleaner_shape_and_date_order(self):
        records = REAL.get_records(3)
        self.assertEqual(list(records[0].keys()), ["basket_id", "member_number", "date", "item", "quantity"])
        self.assertTrue(records[0]["date"] <= records[1]["date"] <= records[2]["date"])

    def test_get_records_limits(self):
        self.assertEqual(len(REAL.get_records(1)), 1)
        self.assertEqual(len(REAL.get_records(38006)), 38006)
        self.assertEqual(len(REAL.get_records(50000)), 38006)

    def test_get_all_records_returns_every_record(self):
        self.assertEqual(REAL.get_all_records(), REAL.get_records(38006))
        self.assertEqual(sum(r["quantity"] for r in REAL.get_all_records()), 38765)

    def test_record_count(self):
        self.assertEqual(REAL.record_count(), 38006)
        self.assertEqual(small_repository().record_count(), 4)

    def test_pages_follow_on_from_each_other(self):
        first, second = REAL.get_records_page(1, 50), REAL.get_records_page(2, 50)
        self.assertEqual(first + second, REAL.get_records(100))

    def test_last_page_is_partly_full_and_page_after_it_is_empty(self):
        self.assertEqual(len(REAL.get_records_page(761, 50)), 6)  # 38006 = 760 full pages of 50 + 6
        self.assertEqual(REAL.get_records_page(762, 50), [])

    def test_page_size_one(self):
        self.assertEqual(REAL.get_records_page(3, 1), [REAL.get_records(3)[2]])

    def test_page_number_and_size_below_one_refused(self):
        self.assert_repository_error(lambda: REAL.get_records_page(0, 50), "must be 1 or more")
        self.assert_repository_error(lambda: REAL.get_records_page(1, 0), "must be 1 or more")

    def test_each_record_sort_matches_python_sorting(self):
        keys = {"Oldest first": lambda r: (r["date"], r["member_number"], r["item"]),
                "Newest first": lambda r: (r["date"], -r["member_number"], [-ord(c) for c in r["item"]]),
                "Member number": lambda r: (r["member_number"], r["date"], r["item"]),
                "Item name": lambda r: (r["item"], r["date"], r["member_number"])}
        for sort, key in keys.items():
            expected = sorted(REAL_RECORDS, key=key, reverse=(sort == "Newest first"))[:200]
            got = REAL.get_records(200, sort)
            self.assertEqual([(r["date"], r["member_number"], r["item"]) for r in got],
                             [(r["date"], r["member_number"], r["item"]) for r in expected], sort)

    def test_sorted_pages_follow_on(self):
        self.assertEqual(REAL.get_records_page(1, 30, "Newest first") + REAL.get_records_page(2, 30, "Newest first"),
                         REAL.get_records(60, "Newest first"))

    def test_unknown_sort_refused(self):
        self.assert_repository_error(lambda: REAL.get_records(5, "Cheapest"), "is not a sort order")
        self.assert_repository_error(lambda: REAL.all_baskets("Item name"), "is not a sort order")

    def test_basket_count_and_date_range(self):
        self.assertEqual(REAL.basket_count(), 14963)
        self.assertEqual(REAL.date_range(), ("2014-01-01", "2015-12-30"))

    def test_date_range_of_empty_database(self):
        database = DatabaseManager(":memory:")
        database.create_tables()
        self.assertEqual(BasketRepository(database).date_range(), None)

    def test_all_baskets_match_independent_grouping(self):
        sizes = python_sizes()
        baskets = REAL.all_baskets()
        self.assertEqual(len(baskets), 14963)
        self.assertEqual({b["basket_id"]: b["basket_size"] for b in baskets}, sizes)

    def test_basket_sorts(self):
        newest = REAL.all_baskets("Newest first")
        self.assertEqual((newest[0]["date"], newest[-1]["date"]), ("2015-12-30", "2014-01-01"))
        same_day = [b["member_number"] for b in newest if b["date"] == "2015-12-30"]
        self.assertEqual(same_day, sorted(same_day))  # within a day, members in ascending order
        largest = REAL.all_baskets("Largest basket")
        self.assertEqual([b["basket_size"] for b in largest[:2]], [10, 9])
        by_member = REAL.all_baskets("Member number")
        self.assertEqual(by_member[0]["member_number"], min([r["member_number"] for r in REAL_RECORDS]))

    def test_basket_pages(self):
        self.assertEqual(REAL.get_baskets_page(1, 25) + REAL.get_baskets_page(2, 25), REAL.all_baskets()[:50])
        self.assertEqual(len(REAL.get_baskets_page(599, 25)), 14963 - 598 * 25)
        self.assertEqual(REAL.get_baskets_page(600, 25), [])
        self.assert_repository_error(lambda: REAL.get_baskets_page(0, 25), "must be 1 or more")

    def test_get_basket_by_code(self):
        self.assertEqual(REAL.get_basket_by_code("1808_2015-07-21"), REAL.get_basket("1808", "21-07-2015"))
        self.assertEqual(REAL.get_basket_by_code("1808_2015-07-22"), [])

    def test_get_basket(self):
        basket = REAL.get_basket("1808", "21-07-2015")
        self.assertEqual(sorted([r["item"] for r in basket]), ["candy", "rolls/buns", "tropical fruit"])
        self.assertEqual(REAL.get_basket("1808", "22-07-2015"), [])

    def test_get_basket_checks_input(self):
        self.assert_repository_error(lambda: REAL.get_basket("abc", "21-07-2015"), "invalid member number")
        self.assert_repository_error(lambda: REAL.get_basket("1808", "31-02-2015"), "invalid date")

    def test_item_names_are_all_known_items_in_order(self):
        names = REAL.item_names()
        self.assertEqual(len(names), 167)
        self.assertEqual(names, sorted(names))
        self.assertEqual(small_repository().item_names(), ["butter", "tropical fruit", "whole milk", "yogurt"])

    def test_member_with_no_baskets_gives_empty_list(self):
        self.assertEqual(REAL.search(member_text="999999")[0], [])

    def test_unknown_item_text_gives_empty_list(self):
        self.assertEqual(REAL.search(item_text="caviar")[0], [])


class TestSearchErrors(RepositoryTestCase):
    """Checks that invalid search input gives a clear message."""

    def test_limit_zero_and_negative(self):
        self.assert_repository_error(lambda: REAL.get_records(0), "must be 1 or more")
        self.assert_repository_error(lambda: REAL.get_records(-5), "must be 1 or more")

    def test_start_after_end(self):
        self.assert_repository_error(lambda: REAL.search(period=("2015-03-31", "2015-03-01")), "is after the end date")

    def test_invalid_member(self):
        self.assert_repository_error(lambda: REAL.search(member_text="abc"), "invalid member number")

    def test_blank_text_means_no_filter(self):
        self.assertEqual(len(REAL.search(member_text="  ", item_text="   ")[0]), 38006)

    def test_invalid_basket_sizes(self):
        self.assert_repository_error(lambda: REAL.search(min_size=0), "1 or more")
        self.assert_repository_error(lambda: REAL.search(max_size=0), "1 or more")
        self.assert_repository_error(lambda: REAL.search(min_size=5, max_size=4), "bigger than the largest")

    def test_invalid_item_total(self):
        self.assert_repository_error(lambda: REAL.search(min_item_total=0), "1 or more")


class TestAddItem(RepositoryTestCase):
    """Checks adding an item to a basket."""

    def test_add_to_existing_basket(self):
        repository = small_repository()
        repository.add_item("1808", "21-07-2015", "butter")
        self.assertEqual(len(member_records(repository, "1808")), 3)
        self.assertEqual(count_rows(repository, "transactions"), 3)

    def test_add_for_new_member_on_new_date_creates_member_and_basket(self):
        repository = small_repository()
        repository.add_item("5000", "01-01-2015", "whole milk", "4")
        self.assertEqual(member_records(repository, "5000"),
                         [{"basket_id": "5000_2015-01-01", "member_number": 5000, "date": "2015-01-01",
                           "item": "whole milk", "quantity": 4}])
        self.assertEqual(count_rows(repository, "members"), 4)

    def test_item_name_is_tidied_before_matching(self):
        repository = small_repository()
        repository.add_item("2552", "05-01-2015", " Whole Milk ")
        self.assertEqual(len(member_records(repository, "2552")), 2)

    def test_quantity_one_is_the_smallest_accepted(self):
        repository = small_repository()
        repository.add_item("2552", "05-01-2015", "yogurt", "1")
        self.assertEqual(count_rows(repository, "basket_items"), 5)

    def test_quantity_zero_negative_and_text_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.add_item("2552", "05-01-2015", "yogurt", "0"), "must be 1 or more")
        self.assert_repository_error(lambda: repository.add_item("2552", "05-01-2015", "yogurt", "-1"), "must be 1 or more")
        self.assert_repository_error(lambda: repository.add_item("2552", "05-01-2015", "yogurt", "two"), "whole number")

    def test_duplicate_item_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.add_item("1808", "21-07-2015", "yogurt"),
                                     "Update its quantity instead")

    def test_unknown_item_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.add_item("1808", "21-07-2015", "whole mlik"), "not a known item")

    def test_invalid_member_and_date_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.add_item("0", "21-07-2015", "butter"), "invalid member number")
        self.assert_repository_error(lambda: repository.add_item("1808", "29-02-2015", "butter"), "invalid date")

    def test_failed_add_leaves_nothing_behind(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.add_item("1808", "21-07-2015", "yogurt"), "already in")
        self.assert_repository_error(lambda: repository.add_item("7777", "02-02-2015", "whole mlik"), "not a known item")
        self.assertEqual(count_rows(repository, "members"), 3)
        self.assertEqual(count_rows(repository, "transactions"), 3)
        self.assertEqual(count_rows(repository, "basket_items"), 4)


class TestUpdateAndDelete(RepositoryTestCase):
    """Checks changing quantities and removing items."""

    def test_update_quantity(self):
        repository = small_repository()
        repository.update_quantity("1808", "21-07-2015", "yogurt", "5")
        quantities = {r["item"]: r["quantity"] for r in member_records(repository, "1808")}
        self.assertEqual(quantities, {"whole milk": 1, "yogurt": 5})

    def test_update_missing_item_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.update_quantity("1808", "21-07-2015", "butter", "2"),
                                     "is not in member 1808's basket")
        self.assert_repository_error(lambda: repository.update_quantity("1808", "22-07-2015", "yogurt", "2"),
                                     "is not in member 1808's basket")

    def test_update_to_zero_suggests_delete(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.update_quantity("1808", "21-07-2015", "yogurt", "0"),
                                     "delete it instead")

    def test_delete_one_of_two_items_keeps_basket(self):
        repository = small_repository()
        repository.delete_item("1808", "21-07-2015", "yogurt")
        self.assertEqual([r["item"] for r in member_records(repository, "1808")], ["whole milk"])
        self.assertEqual(count_rows(repository, "transactions"), 3)

    def test_delete_last_item_removes_basket_but_keeps_member(self):
        repository = small_repository()
        repository.delete_item("2552", "05-01-2015", "tropical fruit")
        self.assertEqual(member_records(repository, "2552"), [])
        self.assertEqual(count_rows(repository, "transactions"), 2)
        self.assertEqual(count_rows(repository, "members"), 3)

    def test_delete_missing_item_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.delete_item("1808", "21-07-2015", "butter"),
                                     "is not in member 1808's basket")
        self.assertEqual(count_rows(repository, "basket_items"), 4)



class TestChangesAreSaved(RepositoryTestCase):
    """Checks that add, update and delete are each committed, by closing and reopening a database file."""

    PATH = "test_data/test_repository.db"

    def reopen_and_read(self, database: DatabaseManager) -> tuple[DatabaseManager, list[tuple]]:
        """Closes the database, opens it again with a new connection and returns it with its records."""
        database.close()
        reopened = DatabaseManager(self.PATH)
        records = BasketRepository(reopened).get_records(10)
        return reopened, [(r["member_number"], r["item"], r["quantity"]) for r in records]

    def test_each_change_survives_reopening_the_database(self):
        if os.path.exists(self.PATH):
            os.remove(self.PATH)
        database = DatabaseManager(self.PATH)
        database.create_tables()
        database.load_records(small_repository().get_records(10))

        BasketRepository(database).add_item("5000", "01-01-2015", "butter", "2")
        database, saved = self.reopen_and_read(database)
        self.assertTrue((5000, "butter", 2) in saved, "the added item was not saved")

        BasketRepository(database).update_quantity("1808", "21-07-2015", "yogurt", "7")
        database, saved = self.reopen_and_read(database)
        self.assertTrue((1808, "yogurt", 7) in saved, "the new quantity was not saved")

        BasketRepository(database).delete_item("2552", "05-01-2015", "tropical fruit")
        database, saved = self.reopen_and_read(database)
        self.assertTrue((2552, "tropical fruit", 1) not in saved, "the deletion was not saved")

        database.close()
        os.remove(self.PATH)


def quantities(repository: BasketRepository, member_text: str, date_text: str) -> dict[str, int]:
    """Returns one basket as item → quantity."""
    return {record["item"]: record["quantity"] for record in repository.get_basket(member_text, date_text)}


class TestBasketChanges(RepositoryTestCase):
    """Checks apply_basket_changes (several changes in one transaction) and basket_difference."""

    def test_mixed_changes_all_applied(self):
        repository = small_repository()
        repository.apply_basket_changes("1808", "21-07-2015", [("update", "yogurt", "3"), ("remove", "whole milk", ""),
                                                               ("add", "butter", "2")])
        self.assertEqual(quantities(repository, "1808", "21-07-2015"), {"yogurt": 3, "butter": 2})

    def test_one_bad_change_stores_nothing(self):
        repository = small_repository()
        for changes, expected in (([("update", "yogurt", "3"), ("add", "whole milk", "1")], "already in"),
                                  ([("remove", "yogurt", ""), ("add", "whole mlik", "1")], "not a known item"),
                                  ([("add", "butter", "1"), ("update", "yogurt", "0")], "delete it instead"),
                                  ([("add", "butter", "1"), ("remove", "tropical fruit", "")], "is not in member 1808"),
                                  ([("add", "butter", "1"), ("add", "Butter ", "2")], "more than once"),
                                  ([("add", "butter", "1"), ("replace", "yogurt", "1")], "'replace' is not a change")):
            self.assert_repository_error(lambda: repository.apply_basket_changes("1808", "21-07-2015", changes),
                                         expected)
        self.assertEqual(quantities(repository, "1808", "21-07-2015"), {"whole milk": 1, "yogurt": 2})
        self.assertEqual(count_rows(repository, "basket_items"), 4)

    def test_failure_while_writing_rolls_everything_back(self):
        repository = small_repository()
        original = repository.connection

        class FailsOnInsert:
            """Wraps the connection so the first INSERT fails after the UPDATE has already run (like a disk error
            halfway through a save). `with` still uses the real connection's transaction."""
            def execute(self, sql, *parameters):
                if sql.startswith("INSERT INTO basket_items"):
                    raise RepositoryError("simulated failure")
                return original.execute(sql, *parameters)

            def __enter__(self):
                return original.__enter__()

            def __exit__(self, *details):
                return original.__exit__(*details)

        repository.connection = FailsOnInsert()
        self.assert_repository_error(lambda: repository.apply_basket_changes(
            "1808", "21-07-2015", [("update", "yogurt", "9"), ("add", "butter", "1")]), "simulated failure")
        repository.connection = original
        self.assertEqual(quantities(repository, "1808", "21-07-2015"), {"whole milk": 1, "yogurt": 2})

    def test_removing_every_item_deletes_the_basket_but_keeps_the_member(self):
        repository = small_repository()
        repository.apply_basket_changes("1808", "21-07-2015", [("remove", "whole milk", ""), ("remove", "yogurt", "")])
        self.assertEqual((count_rows(repository, "transactions"), count_rows(repository, "members")), (2, 3))

    def test_new_member_and_basket_with_two_items(self):
        repository = small_repository()
        repository.apply_basket_changes("6000", "02-02-2015", [("add", "butter", "1"), ("add", "yogurt", "2")])
        self.assertEqual(quantities(repository, "6000", "02-02-2015"), {"butter": 1, "yogurt": 2})
        self.assertEqual((count_rows(repository, "members"), count_rows(repository, "transactions")), (4, 4))

    def test_update_or_remove_on_a_missing_basket_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.apply_basket_changes("1808", "01-01-2015",
                                                                             [("update", "yogurt", "2")]), "is not in")
        self.assertEqual(count_rows(repository, "transactions"), 3)

    def test_no_changes_refused(self):
        self.assert_repository_error(lambda: small_repository().apply_basket_changes("1808", "21-07-2015", []),
                                     "no changes to save")

    def test_invalid_member_or_date_checked_first(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.apply_basket_changes("abc", "21-07-2015", []),
                                     "invalid member number")
        self.assert_repository_error(lambda: repository.apply_basket_changes("1808", "31-02-2015", []), "invalid date")

    def test_difference_finds_each_kind_of_change(self):
        before, after = {"whole milk": 1, "yogurt": 2, "soda": 1}, {"yogurt": 3, "soda": 1, "butter": 2}
        self.assertEqual(small_repository().basket_difference(before, after),
                         [("remove", "whole milk", ""), ("update", "yogurt", "3"), ("add", "butter", "2")])

    def test_difference_of_identical_baskets_is_nothing(self):
        self.assertEqual(small_repository().basket_difference({"yogurt": 2}, {"yogurt": 2}), [])
        self.assertEqual(small_repository().basket_difference({}, {}), [])

    def test_save_then_undo_restores_the_exact_basket(self):
        repository = small_repository()
        before = quantities(repository, "1808", "21-07-2015")
        after = {"yogurt": 5, "butter": 1, "tropical fruit": 2}
        repository.apply_basket_changes("1808", "21-07-2015", repository.basket_difference(before, after))
        self.assertEqual(quantities(repository, "1808", "21-07-2015"), after)
        repository.apply_basket_changes("1808", "21-07-2015", repository.basket_difference(after, before))
        self.assertEqual(quantities(repository, "1808", "21-07-2015"), before)

    def test_undo_of_a_deleted_basket_recreates_it(self):
        repository = small_repository()
        before = quantities(repository, "1808", "21-07-2015")
        repository.apply_basket_changes("1808", "21-07-2015", repository.basket_difference(before, {}))
        self.assertEqual(quantities(repository, "1808", "21-07-2015"), {})
        repository.apply_basket_changes("1808", "21-07-2015", repository.basket_difference({}, before))
        self.assertEqual(quantities(repository, "1808", "21-07-2015"), before)


class TestJumpPage(RepositoryTestCase):
    """Checks jump_page and member_trips. The small fixture's baskets oldest first: 3000 on 2014-06-01,
    2552 on 2015-01-05, 1808 on 2015-07-21 (one basket per page when the page size is 1)."""

    def jump(self, *arguments, **options) -> tuple:
        """Returns (page, date, member) of a jump on the small fixture."""
        page, row = small_repository().jump_page(*arguments, **options)
        return page, row["date"], row["member_number"]

    def test_exact_date_oldest_first(self):
        self.assertEqual(self.jump("Baskets", "Oldest first", 1, date="2015-01-05"), (2, "2015-01-05", 2552))

    def test_first_and_last_day(self):
        self.assertEqual(self.jump("Baskets", "Oldest first", 1, date="2014-06-01")[0], 1)
        self.assertEqual(self.jump("Baskets", "Oldest first", 1, date="2015-07-21")[0], 3)

    def test_day_without_baskets_goes_to_the_next_day_with_some(self):
        self.assertEqual(self.jump("Baskets", "Oldest first", 1, date="2014-12-25"), (2, "2015-01-05", 2552))
        self.assertEqual(self.jump("Baskets", "Newest first", 1, date="2015-03-01"), (2, "2015-01-05", 2552))

    def test_date_beyond_the_data_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.jump_page("Baskets", "Oldest first", 1, date="2015-08-01"),
                                     "2015-08-01 or later")
        self.assert_repository_error(lambda: repository.jump_page("Baskets", "Newest first", 1, date="2014-01-01"),
                                     "2014-01-01 or earlier")

    def test_member_jump_and_next_member(self):
        self.assertEqual(self.jump("Baskets", "Member number", 1, member=2552), (2, "2015-01-05", 2552))
        self.assertEqual(self.jump("Baskets", "Member number", 1, member=2000), (2, "2015-01-05", 2552))
        self.assert_repository_error(lambda: small_repository().jump_page("Baskets", "Member number", 1, member=5000),
                                     "member 5000 or a higher member number")

    def test_items_view_and_page_size(self):
        # items oldest first: butter (3000), tropical fruit (2552), whole milk and yogurt (1808)
        self.assertEqual(self.jump("Items", "Oldest first", 2, date="2015-07-21"), (2, "2015-07-21", 1808))
        self.assertEqual(self.jump("Items", "Oldest first", 3, date="2015-07-21"), (1, "2015-07-21", 1808))

    def test_wrong_order_view_or_page_size_refused(self):
        repository = small_repository()
        self.assert_repository_error(lambda: repository.jump_page("Baskets", "Largest basket", 1, date="2015-01-05"),
                                     "needs the Oldest first or Newest first order")
        self.assert_repository_error(lambda: repository.jump_page("Items", "Oldest first", 1, member=1808),
                                     "needs the Member number order")
        self.assert_repository_error(lambda: repository.jump_page("Trips", "Oldest first", 1, date="2015-01-05"),
                                     "is not a view")
        self.assert_repository_error(lambda: repository.jump_page("Baskets", "Oldest first", 0, date="2015-01-05"),
                                     "must be 1 or more")

    def test_jump_on_the_real_data_lands_where_the_day_starts(self):
        repository = BasketRepository(REAL_DATABASE)
        page, row = repository.jump_page("Baskets", "Oldest first", 25, date="2015-03-01")
        baskets = repository.all_baskets("Oldest first")
        first = [index for index, basket in enumerate(baskets) if basket["date"] >= "2015-03-01"][0]
        self.assertEqual((page, row["date"]), (first // 25 + 1, "2015-03-01"))
        self.assertTrue(baskets[first - 1]["date"] < "2015-03-01")
        self.assertTrue(row in repository.get_baskets_page(page, 25, "Oldest first"))

    def test_member_trips(self):
        repository = small_repository()
        repository.add_item("1808", "01-01-2015", "butter")
        self.assertEqual(repository.member_trips(1808), ["2015-01-01", "2015-07-21"])
        self.assertEqual(repository.member_trips(9999), [])

if __name__ == "__main__":
    unittest.main()
