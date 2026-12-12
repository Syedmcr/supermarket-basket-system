"""Creates the SQLite basket database and loads the cleaned records (requirements R-3.1 to R-3.4, R-3.10, R-3.11)."""

import sqlite3

from basket_errors import BasketSystemError


class DatabaseError(BasketSystemError):
    """Raised when the cleaned records cannot be saved to the database."""


class DatabaseManager:
    """Owns the database connection, the four-table schema and the bulk loading of cleaned records."""

    TABLES_IN_LOAD_ORDER = ("members", "items", "transactions", "basket_items")

    SCHEMA = (
        """CREATE TABLE IF NOT EXISTS members (
            member_number INTEGER NOT NULL,
            PRIMARY KEY (member_number)
        );""",
        """CREATE TABLE IF NOT EXISTS items (
            item_id INTEGER NOT NULL,
            item_name TEXT NOT NULL UNIQUE,
            PRIMARY KEY (item_id AUTOINCREMENT)
        );""",
        """CREATE TABLE IF NOT EXISTS transactions (
            transaction_id INTEGER NOT NULL,
            basket_code TEXT NOT NULL UNIQUE,
            member_number INTEGER NOT NULL,
            transaction_date TEXT NOT NULL,
            PRIMARY KEY (transaction_id AUTOINCREMENT),
            FOREIGN KEY (member_number) REFERENCES members (member_number)
        );""",
        """CREATE TABLE IF NOT EXISTS basket_items (
            basket_item_id INTEGER NOT NULL,
            transaction_id INTEGER NOT NULL,
            item_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            PRIMARY KEY (basket_item_id AUTOINCREMENT),
            FOREIGN KEY (transaction_id) REFERENCES transactions (transaction_id),
            FOREIGN KEY (item_id) REFERENCES items (item_id),
            UNIQUE (transaction_id, item_id)
        );""",
        "CREATE INDEX IF NOT EXISTS idx_transactions_member ON transactions (member_number);",
        "CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions (transaction_date);",
        "CREATE INDEX IF NOT EXISTS idx_basket_items_item ON basket_items (item_id);",
        # The real rule for a basket: one member shops at most once per date (D-63). A unique index enforces it on
        # the member and date columns themselves, not only on basket_code (which is made from them), and it is added
        # to an existing database the next time it opens, without reloading the data.
        "CREATE UNIQUE INDEX IF NOT EXISTS idx_transactions_member_date ON transactions (member_number, transaction_date);",
    )

    def __init__(self, db_path: str):
        """Opens the database (":memory:" for a temporary one) and switches on foreign-key enforcement."""
        self.connection = sqlite3.connect(db_path)
        self.connection.execute("PRAGMA foreign_keys = ON;")

    def create_tables(self) -> None:
        """Creates the four tables and four indexes if they do not already exist."""
        with self.connection:
            for statement in self.SCHEMA:
                self.connection.execute(statement)

    def load_records(self, records: list[dict]) -> dict[str, int]:
        """Replaces all stored data with the cleaned records in one transaction and returns each table's row count."""
        try:
            with self.connection:
                self.clear_tables()
                self.connection.executemany("INSERT INTO members (member_number) VALUES (?);",
                                            [(number,) for number in sorted(set([r["member_number"] for r in records]))])
                self.connection.executemany("INSERT INTO items (item_name) VALUES (?);",
                                            [(name,) for name in sorted(set([r["item"] for r in records]))])
                baskets = sorted(set([(r["basket_id"], r["member_number"], r["date"]) for r in records]))
                self.connection.executemany(
                    "INSERT INTO transactions (basket_code, member_number, transaction_date) VALUES (?, ?, ?);", baskets)

                item_ids = {name: item_id for name, item_id in
                            self.connection.execute("SELECT item_name, item_id FROM items;").fetchall()}
                transaction_ids = {code: transaction_id for code, transaction_id in
                                   self.connection.execute("SELECT basket_code, transaction_id FROM transactions;").fetchall()}
                self.connection.executemany(
                    "INSERT INTO basket_items (transaction_id, item_id, quantity) VALUES (?, ?, ?);",
                    [(transaction_ids[r["basket_id"]], item_ids[r["item"]], r["quantity"]) for r in records])
        except sqlite3.Error as error:
            raise DatabaseError(f"The records could not be saved to the database ({error}). "
                                f"No changes were made; the previous data is unchanged.")
        return self.table_counts()

    def basket_snapshot(self, transaction_id: int) -> tuple[int, int]:
        """(item rows, units) in one basket, as this connection sees them now — inside a transaction if one is
        open."""
        return self.connection.execute("SELECT COUNT(*), COALESCE(SUM(quantity), 0) FROM basket_items "
                                       "WHERE transaction_id = ?;", (transaction_id,)).fetchone()

    def rollback_demo(self, basket_code: str, fail: bool = True) -> dict:
        """Shows atomicity on a real basket without changing it (D-79). Inside one transaction: step 1 adds 1 to
        every quantity, step 2 deletes the first item, then step 3 either inserts a row for an item that does not
        exist — the foreign key refuses it, a real error — or (fail=False) the user cancels. Either way ROLLBACK
        undoes steps 1 and 2. The rollback is in a `finally`, so the stored data can never be left changed.
        Returns the basket before, after each step (as seen inside the transaction) and after the rollback, and
        what ended the transaction."""
        row = self.connection.execute("SELECT transaction_id FROM transactions WHERE basket_code = ?;",
                                      (basket_code,)).fetchone()
        if row is None:
            raise DatabaseError(f"There is no basket '{basket_code}'. Choose a member and a date with a basket.")
        transaction_id = row[0]
        steps = [("Before: the stored basket", "", self.basket_snapshot(transaction_id))]
        ended = ""
        try:
            self.connection.execute("BEGIN;")
            sql = "UPDATE basket_items SET quantity = quantity + 1 WHERE transaction_id = ?;"
            self.connection.execute(sql, (transaction_id,))
            steps.append(("1. Add 1 to every quantity", sql, self.basket_snapshot(transaction_id)))
            sql = ("DELETE FROM basket_items WHERE transaction_id = ? AND item_id = "
                   "(SELECT MIN(item_id) FROM basket_items WHERE transaction_id = ?);")
            self.connection.execute(sql, (transaction_id, transaction_id))
            steps.append(("2. Delete the first item", sql, self.basket_snapshot(transaction_id)))
            if fail:
                sql = "INSERT INTO basket_items (transaction_id, item_id, quantity) VALUES (?, -1, 1);"
                try:
                    self.connection.execute(sql, (transaction_id,))
                except sqlite3.IntegrityError as error:
                    ended = f"Step 3 failed: {error} (item -1 does not exist)"
                    steps.append(("3. Add an item that does not exist", sql, None))
            else:
                ended = "The user cancelled before COMMIT"
        finally:
            self.connection.rollback()
        steps.append(("After ROLLBACK", "ROLLBACK;", self.basket_snapshot(transaction_id)))
        return {"steps": steps, "ended": ended, "unchanged": steps[0][2] == steps[-1][2]}

    def clear_tables(self) -> None:
        """Deletes every row, child tables first so no foreign key is left pointing at a deleted row."""
        for table in reversed(self.TABLES_IN_LOAD_ORDER):
            self.connection.execute(f"DELETE FROM {table};")  # table names are fixed constants, never user input

    def table_counts(self) -> dict[str, int]:
        """Returns the number of rows in each of the four tables."""
        return {table: self.connection.execute(f"SELECT COUNT(*) FROM {table};").fetchone()[0]
                for table in self.TABLES_IN_LOAD_ORDER}

    def close(self) -> None:
        """Closes the database connection."""
        self.connection.close()
