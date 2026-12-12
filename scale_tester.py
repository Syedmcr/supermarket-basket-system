"""Scale test: copies the dataset several times over as if the store had more members, runs the whole pipeline on
each size and checks how the times grow (R-5.3, NFR scalability; design D-69).

Each copy keeps the same dates and items but gives every member a new number (copy × 10,000 + the old number), so
copy 10 is 10 times as many members, baskets and records with the same shopping patterns.

Run from the project folder to write evidence/scale_test.csv (takes under a minute):  python scale_tester.py
"""

import csv
import os
import time

from association_miner import AssociationMiner
from basket_analytics import BasketAnalytics
from basket_date_tree import BasketDateTree
from basket_errors import BasketSystemError
from co_occurrence_graph import CoOccurrenceGraph
from data_cleaner import DataCleaner
from data_loader import DataLoader
from database_manager import DatabaseManager


class ScaleError(BasketSystemError):
    """Raised for a copy count below 1, no rows to copy, or a results file that cannot be read or written."""


class ScaleTester:
    """Times cleaning, loading, three SQL queries, building the graph, the date tree and Apriori on copies of the
    raw rows, and compares each time's growth with the growth in size."""

    MEMBER_OFFSET = 10000  # larger than any member number in the dataset, so copies never share a member
    STAGES = (("clean_ms", "Cleaning", "O(R)"), ("load_ms", "Loading into SQLite", "O(R log R)"),
              ("member_query_ms", "Find one member's baskets (indexed)", "O(log R + m)"),
              ("month_query_ms", "Count one month's baskets (indexed)", "O(log R + m)"),
              ("top_items_ms", "Top 10 items over all data", "O(R)"), ("graph_ms", "Build the co-occurrence graph",
                                                                      "O(Σk²)"),
              ("tree_ms", "Build the date tree and search a week", "O(B + n log n)"),
              ("apriori_ms", "Apriori to trios", "O(B·k³) at most"))
    COLUMNS = ("copies", "rows", "records", "baskets", "members") + tuple(key for key, _, _ in STAGES)

    def __init__(self, raw_rows: list[dict]):
        """Keeps the raw rows (with Member_number, Date and itemDescription) that are copied."""
        if len(raw_rows) == 0:
            raise ScaleError("There are no rows to copy.")
        self.raw_rows = raw_rows

    def copied_rows(self, copies: int) -> list[dict]:
        """The raw rows `copies` times over; copy c adds c × MEMBER_OFFSET to every member number."""
        if not isinstance(copies, int) or copies < 1:
            raise ScaleError(f"The number of copies must be a whole number of 1 or more (got {copies}).")
        rows = []
        for copy in range(copies):
            for row in self.raw_rows:
                new_row = dict(row)
                new_row["Member_number"] = str(int(row["Member_number"]) + copy * self.MEMBER_OFFSET)
                rows.append(new_row)
        return rows

    def milliseconds(self, task, repeats: int = 1) -> tuple[float, object]:
        """Runs a task `repeats` times and returns (average milliseconds, its last result). Quick queries are
        repeated, because one run of a few microseconds is mostly timer noise."""
        start = time.perf_counter()
        for _ in range(repeats):
            result = task()
        return (time.perf_counter() - start) * 1000 / repeats, result

    def measure(self, copies: int) -> dict:
        """Runs every stage on `copies` copies (the two indexed queries 100 times, the rest once) and returns the
        sizes and the milliseconds for each stage. Apriori's fewest baskets grows with the copies (10 per copy), so
        it looks for the same patterns at every size."""
        rows = self.copied_rows(copies)
        result = {"copies": copies, "rows": len(rows)}
        cleaner = DataCleaner()
        result["clean_ms"], records = self.milliseconds(lambda: cleaner.clean(rows))
        database = DatabaseManager(":memory:")
        try:
            database.create_tables()
            result["load_ms"], counts = self.milliseconds(lambda: database.load_records(records))
            analytics = BasketAnalytics(database)
            connection = database.connection
            result["member_query_ms"], _ = self.milliseconds(lambda: connection.execute(
                "SELECT transaction_id, transaction_date FROM transactions WHERE member_number = ?;",
                (1808 + (copies - 1) * self.MEMBER_OFFSET,)).fetchall(), 100)
            result["month_query_ms"], _ = self.milliseconds(lambda: connection.execute(
                "SELECT COUNT(*) FROM transactions WHERE transaction_date BETWEEN ? AND ?;",
                ("2015-03-01", "2015-03-31")).fetchall(), 100)
            result["top_items_ms"], _ = self.milliseconds(lambda: analytics.item_frequency(10))
            stored = analytics.repository.run_record_query("", ())
            result["graph_ms"], _ = self.milliseconds(lambda: CoOccurrenceGraph().add_records(stored))
            pairs = connection.execute("SELECT transaction_date, transaction_id FROM transactions;").fetchall()
            result["tree_ms"], _ = self.milliseconds(lambda: self.build_and_search(pairs))
            result["apriori_ms"], _ = self.milliseconds(lambda: AssociationMiner(stored, 10 * copies).mine())
            result.update({"records": counts["basket_items"], "baskets": counts["transactions"],
                           "members": counts["members"]})
        finally:
            database.close()
        return result

    def build_and_search(self, pairs: list[tuple[str, int]]) -> int:
        """Builds a balanced date tree and finds one week's baskets; returns how many were found."""
        tree = BasketDateTree()
        tree.build_balanced(pairs)
        return len(tree.range_search("2015-03-01", "2015-03-07")["baskets"])

    @staticmethod
    def growth_rows(results: list[dict]) -> list[dict]:
        """For each stage: its Big-O, the time at the smallest and largest size, and how many times the time grew
        compared with how many times the records grew."""
        smallest, largest = results[0], results[-1]
        size_ratio = largest["records"] / smallest["records"]
        rows = []
        for key, name, big_o in ScaleTester.STAGES:
            ratio = largest[key] / smallest[key] if smallest[key] > 0 else 0.0
            rows.append({"stage": name, "big_o": big_o, "smallest_ms": smallest[key], "largest_ms": largest[key],
                         "time_ratio": round(ratio, 1), "size_ratio": round(size_ratio, 1)})
        return rows

    # ----- saving and reading the results -------------------------------------------------------

    def save(self, results: list[dict], path: str) -> None:
        """Writes the results to a CSV file, one row per size."""
        try:
            folder = os.path.dirname(path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(path, "w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(self.COLUMNS)
                for result in results:
                    writer.writerow([result[column] if isinstance(result[column], int) else
                                     round(result[column], 4) for column in self.COLUMNS])
        except OSError as error:
            raise ScaleError(f"The scale results could not be saved to {path} ({error}).") from None

    @staticmethod
    def read(path: str) -> list[dict]:
        """Reads saved results back: whole numbers for the sizes, milliseconds as decimals. [] if there is no file."""
        if not os.path.exists(path):
            return []
        try:
            with open(path, newline="", encoding="utf-8") as file:
                return [{column: int(value) if column in ScaleTester.COLUMNS[:5] else float(value)
                         for column, value in row.items()} for row in csv.DictReader(file)]
        except (OSError, ValueError, TypeError) as error:
            raise ScaleError(f"The saved scale results in {path} could not be read ({error}). Run "
                             f"python scale_tester.py again.") from None


if __name__ == "__main__":
    tester = ScaleTester(DataLoader("data/Supermarket_dataset_PAI.csv").load())
    measured = []
    for count in (1, 10, 50):
        print(f"Measuring {count} cop{'y' if count == 1 else 'ies'}…", flush=True)
        measured.append(tester.measure(count))
        print(measured[-1], flush=True)
    tester.save(measured, "evidence/scale_test.csv")
    for growth in tester.growth_rows(measured):
        print(growth)
