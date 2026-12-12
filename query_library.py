"""A library of parameterised SQL queries and a safe read-only query box (requirements R-3.9, R-6.2 "run SQL
queries", R-8 "example SQL queries and outputs"; exceptions E-8, E-9).

Every value a user supplies goes into the SQL as a ? parameter, never into the SQL text. Typed queries must be a
single SELECT and run with SQLite's query_only setting on, so SQLite itself refuses any change to the data.
Any query's plan (EXPLAIN QUERY PLAN, E-9) can be shown and read in plain English, to check that the indexes are
used (D-58).
"""

import sqlite3
import time

from basket_errors import BasketSystemError
from database_manager import DatabaseManager


class QueryError(BasketSystemError):
    """Raised when a query cannot be run, with a message the user can act on."""


class QueryLibrary:
    """Runs the library's queries with user-chosen values, and typed read-only SELECT queries."""

    JOIN_ITEMS = """FROM basket_items
JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
JOIN items ON basket_items.item_id = items.item_id"""

    # Each query: group, the business question it answers, the SQL skills it shows, its column headings, its SQL
    # with ? placeholders, and one parameter per ? as (label, kind, default). Kinds: "number" (whole number of 1 or
    # more), "text" (exact text), "contains" (text matched anywhere with LIKE) and "date" (YYYY-MM-DD).
    QUERIES = {
        "Most bought items": {
            "group": "Items", "question": "Which items sell the most units?",
            "skills": ["JOIN", "GROUP BY", "SUM", "ORDER BY", "LIMIT"], "headings": ["item", "units"],
            "sql": f"SELECT items.item_name, SUM(basket_items.quantity) AS units\n{JOIN_ITEMS}\n"
                   "GROUP BY items.item_name\nORDER BY units DESC, items.item_name\nLIMIT ?;",
            "parameters": [("How many items", "number", 10)]},
        "Items whose name contains…": {
            "group": "Items", "question": "Which items match a word, and how many units of each sold?",
            "skills": ["JOIN", "LIKE", "GROUP BY", "SUM"], "headings": ["item", "units"],
            "sql": f"SELECT items.item_name, SUM(basket_items.quantity) AS units\n{JOIN_ITEMS}\n"
                   "WHERE items.item_name LIKE ?\nGROUP BY items.item_name\nORDER BY units DESC;",
            "parameters": [("Name contains", "contains", "milk")]},
        "Items in at least N baskets": {
            "group": "Items", "question": "Which items appear in many different baskets?",
            "skills": ["JOIN", "GROUP BY", "COUNT", "HAVING"], "headings": ["item", "baskets"],
            "sql": f"SELECT items.item_name, COUNT(*) AS baskets\n{JOIN_ITEMS}\n"
                   "GROUP BY items.item_name\nHAVING COUNT(*) >= ?\nORDER BY baskets DESC, items.item_name;",
            "parameters": [("At least this many baskets", "number", 1000)]},
        "Members with at least N trips": {
            "group": "Members", "question": "Which members shop most often?",
            "skills": ["GROUP BY", "COUNT", "HAVING", "ORDER BY"], "headings": ["member_number", "trips"],
            "sql": "SELECT member_number, COUNT(*) AS trips\nFROM transactions\nGROUP BY member_number\n"
                   "HAVING COUNT(*) >= ?\nORDER BY trips DESC, member_number;",
            "parameters": [("At least this many trips", "number", 9)]},
        "One member's baskets": {
            "group": "Members", "question": "What did one member buy on each trip?",
            "skills": ["JOIN", "WHERE", "GROUP BY", "COUNT", "ORDER BY"],
            "headings": ["basket_code", "date", "different_items", "units"],
            "sql": "SELECT transactions.basket_code, transactions.transaction_date, COUNT(*) AS different_items,\n"
                   f"       SUM(basket_items.quantity) AS units\n{JOIN_ITEMS}\nWHERE transactions.member_number = ?\n"
                   "GROUP BY transactions.basket_code\nORDER BY transactions.transaction_date;",
            "parameters": [("Member number", "number", 1808)]},
        "Members who have no baskets": {
            "group": "Members", "question": "Which registered members have no shopping trips left (e.g. after deletes)?",
            "skills": ["LEFT JOIN", "IS NULL"], "headings": ["member_number"],
            "sql": "SELECT members.member_number\nFROM members\n"
                   "LEFT JOIN transactions ON members.member_number = transactions.member_number\n"
                   "WHERE transactions.transaction_id IS NULL\nORDER BY members.member_number;",
            "parameters": []},
        "Largest baskets": {
            "group": "Baskets", "question": "Which shopping trips had the most different items?",
            "skills": ["JOIN", "GROUP BY", "COUNT", "ORDER BY", "LIMIT"],
            "headings": ["basket_code", "member_number", "date", "different_items"],
            "sql": "SELECT transactions.basket_code, transactions.member_number, transactions.transaction_date,\n"
                   f"       COUNT(*) AS different_items\n{JOIN_ITEMS}\nGROUP BY transactions.basket_code\n"
                   "ORDER BY different_items DESC, transactions.basket_code\nLIMIT ?;",
            "parameters": [("How many baskets", "number", 10)]},
        "Baskets containing an item": {
            "group": "Baskets", "question": "Who bought a particular item, and when?",
            "skills": ["JOIN", "WHERE", "ORDER BY", "LIMIT"],
            "headings": ["basket_code", "member_number", "date", "quantity"],
            "sql": "SELECT transactions.basket_code, transactions.member_number, transactions.transaction_date,\n"
                   f"       basket_items.quantity\n{JOIN_ITEMS}\nWHERE items.item_name = ?\n"
                   "ORDER BY transactions.transaction_date DESC, transactions.member_number\nLIMIT ?;",
            "parameters": [("Item (exact name)", "text", "whole milk"), ("How many baskets", "number", 20)]},
        "Baskets per day between two dates": {
            "group": "Time", "question": "How busy was each day in a period?",
            "skills": ["WHERE", "BETWEEN", "GROUP BY", "COUNT"], "headings": ["date", "baskets"],
            "sql": "SELECT transaction_date, COUNT(*) AS baskets\nFROM transactions\n"
                   "WHERE transaction_date BETWEEN ? AND ?\nGROUP BY transaction_date\nORDER BY transaction_date;",
            "parameters": [("From", "date", "2015-12-01"), ("To", "date", "2015-12-31")]},
        "Busiest days": {
            "group": "Time", "question": "Which days had the most shopping trips?",
            "skills": ["GROUP BY", "COUNT", "ORDER BY", "LIMIT"], "headings": ["date", "baskets"],
            "sql": "SELECT transaction_date, COUNT(*) AS baskets\nFROM transactions\nGROUP BY transaction_date\n"
                   "ORDER BY baskets DESC, transaction_date\nLIMIT ?;",
            "parameters": [("How many days", "number", 10)]},
    }
    TYPED_ROW_LIMIT = 1000

    # Data-integrity checks (D-70): each SELECT returns the rows that break one rule, so no rows means it passed.
    # "problem": should never happen, because the schema forbids it; "note": can happen after edits and is shown
    # for information. The schema's keys already enforce the problems; these checks show that it worked.
    CHECKS = {
        "Baskets with no items": {
            "kind": "problem", "why": "A shopping trip with nothing bought should have been deleted with its last item.",
            "headings": ["transaction_id", "member_number", "date"],
            "sql": "SELECT transactions.transaction_id, transactions.member_number, transactions.transaction_date\n"
                   "FROM transactions\nLEFT JOIN basket_items ON basket_items.transaction_id = transactions.transaction_id\n"
                   "WHERE basket_items.basket_item_id IS NULL;"},
        "Baskets whose member is missing": {
            "kind": "problem", "why": "Every basket must belong to a member in the members table (foreign key).",
            "headings": ["transaction_id", "member_number"],
            "sql": "SELECT transactions.transaction_id, transactions.member_number\nFROM transactions\n"
                   "LEFT JOIN members ON members.member_number = transactions.member_number\n"
                   "WHERE members.member_number IS NULL;"},
        "Basket lines whose basket or item is missing": {
            "kind": "problem", "why": "Every line must point at a real basket and a real item (foreign keys).",
            "headings": ["basket_item_id", "transaction_id", "item_id"],
            "sql": "SELECT basket_items.basket_item_id, basket_items.transaction_id, basket_items.item_id\n"
                   "FROM basket_items\n"
                   "LEFT JOIN transactions ON transactions.transaction_id = basket_items.transaction_id\n"
                   "LEFT JOIN items ON items.item_id = basket_items.item_id\n"
                   "WHERE transactions.transaction_id IS NULL OR items.item_id IS NULL;"},
        "Quantities below 1": {
            "kind": "problem", "why": "A line records at least one unit; removing an item deletes the line.",
            "headings": ["basket_item_id", "quantity"],
            "sql": "SELECT basket_item_id, quantity\nFROM basket_items\nWHERE quantity < 1;"},
        "The same item twice in one basket": {
            "kind": "problem", "why": "Repeats are stored as a quantity on one line, UNIQUE(transaction_id, item_id).",
            "headings": ["transaction_id", "item_id", "lines"],
            "sql": "SELECT transaction_id, item_id, COUNT(*) AS lines\nFROM basket_items\n"
                   "GROUP BY transaction_id, item_id\nHAVING COUNT(*) > 1;"},
        "Two baskets for one member on one date": {
            "kind": "problem", "why": "A basket is one member's shopping on one date (unique index, D-63).",
            "headings": ["member_number", "date", "baskets"],
            "sql": "SELECT member_number, transaction_date, COUNT(*) AS baskets\nFROM transactions\n"
                   "GROUP BY member_number, transaction_date\nHAVING COUNT(*) > 1;"},
        "Dates not in YYYY-MM-DD form": {
            "kind": "problem", "why": "Dates are stored as YYYY-MM-DD so they sort and compare correctly as text.",
            "headings": ["transaction_id", "date"],
            "sql": "SELECT transaction_id, transaction_date\nFROM transactions\n"
                   "WHERE transaction_date NOT GLOB '[0-9][0-9][0-9][0-9]-[01][0-9]-[0-3][0-9]';"},
        "Items in no basket": {
            "kind": "note", "why": "Can happen after edits remove every purchase of an item; the item is kept.",
            "headings": ["item_id", "item_name"],
            "sql": "SELECT items.item_id, items.item_name\nFROM items\n"
                   "LEFT JOIN basket_items ON basket_items.item_id = items.item_id\n"
                   "WHERE basket_items.basket_item_id IS NULL;"},
        "Members with no baskets": {
            "kind": "note", "why": "Can happen after edits delete a member's last basket; the member is kept.",
            "headings": ["member_number"],
            "sql": "SELECT members.member_number\nFROM members\n"
                   "LEFT JOIN transactions ON transactions.member_number = members.member_number\n"
                   "WHERE transactions.transaction_id IS NULL;"}}

    def __init__(self, database: DatabaseManager):
        """Keeps the database whose connection the queries run on."""
        self.database = database
        self.connection = database.connection

    def names(self, group: str | None = None) -> list[str]:
        """Returns the names of the library's queries, or only those in one group."""
        return [name for name, query in self.QUERIES.items() if group is None or query["group"] == group]

    def groups(self) -> list[str]:
        """Returns the query groups in the order they first appear."""
        groups = []
        for query in self.QUERIES.values():
            if query["group"] not in groups:
                groups.append(query["group"])
        return groups

    def run(self, name: str, values: list | None = None) -> dict:
        """Runs a library query with the given values (the defaults if None) and returns its headings, rows,
        SQL, the values sent and how long it took in milliseconds."""
        query, values = self.checked_values(name, values)
        start = time.perf_counter()
        rows = self.connection.execute(query["sql"], values).fetchall()
        return {"headings": query["headings"], "rows": rows, "sql": query["sql"], "values": values,
                "milliseconds": (time.perf_counter() - start) * 1000}

    def checked_values(self, name: str, values: list | None) -> tuple[dict, list]:
        """Checks a library query's name and values (the defaults if None) and returns the query and the values
        ready to send, with 'contains' text wrapped in % signs for LIKE."""
        if name not in self.QUERIES:
            raise QueryError(f"There is no query called '{name}'.")
        query = self.QUERIES[name]
        values = [default for _, _, default in query["parameters"]] if values is None else list(values)
        if len(values) != len(query["parameters"]):
            raise QueryError(f"'{name}' needs {len(query['parameters'])} value(s) (got {len(values)}).")
        for (label, kind, _), value in zip(query["parameters"], values):
            if kind == "number" and (not isinstance(value, int) or value < 1):
                raise QueryError(f"'{label}' must be a whole number of 1 or more (got {value}).")
            if kind in ("text", "contains") and str(value).strip() == "":
                raise QueryError(f"Please fill in '{label}'.")
        dates = [value for (_, kind, _), value in zip(query["parameters"], values) if kind == "date"]
        if len(dates) == 2 and dates[0] > dates[1]:
            raise QueryError(f"The start date {dates[0]} is after the end date {dates[1]}.")
        return query, [f"%{str(value).strip().lower()}%" if kind == "contains" else value
                       for (_, kind, _), value in zip(query["parameters"], values)]

    def run_checks(self, examples: int = 5) -> list[dict]:
        """Runs every data-integrity check and returns, for each: its name, kind, why it matters, SQL, headings,
        how many rows break the rule, the first `examples` of them and whether it passed (no rows)."""
        results = []
        for name, check in self.CHECKS.items():
            try:
                rows = self.connection.execute(check["sql"]).fetchall()
            except sqlite3.Error as error:
                raise QueryError(f"The check '{name}' could not be run ({error}).") from None
            results.append({"name": name, "kind": check["kind"], "why": check["why"], "sql": check["sql"],
                            "headings": check["headings"], "count": len(rows), "examples": rows[:examples],
                            "passed": len(rows) == 0})
        return results

    def run_typed(self, text: str) -> dict:
        """Runs one SELECT typed by the user, read-only, returning at most TYPED_ROW_LIMIT rows. SQLite's
        query_only setting (exception E-8) is switched on for the query, so any attempt to change data is refused
        by the database itself, even if it is disguised."""
        sql = self.checked_select(text)
        start = time.perf_counter()
        try:
            self.connection.execute("PRAGMA query_only = ON;")
            cursor = self.connection.execute(sql)
            rows = cursor.fetchmany(self.TYPED_ROW_LIMIT + 1)
            headings = [column[0] for column in cursor.description]
        except sqlite3.Error as error:
            raise QueryError(f"SQLite could not run that query: {error}.")
        finally:
            self.connection.execute("PRAGMA query_only = OFF;")
        return {"headings": headings, "rows": rows[:self.TYPED_ROW_LIMIT], "sql": sql, "values": [],
                "milliseconds": (time.perf_counter() - start) * 1000, "cut_short": len(rows) > self.TYPED_ROW_LIMIT}

    def checked_select(self, text: str) -> str:
        """Returns a typed query without its final semicolon, or raises QueryError unless it is one SELECT."""
        sql = text.strip()
        if sql.endswith(";"):
            sql = sql[:-1].strip()
        if sql == "":
            raise QueryError("Type a SELECT query first.")
        if ";" in sql:
            raise QueryError("Only one statement can be run at a time. Remove the extra semicolon (;).")
        if not sql.lower().startswith("select"):
            raise QueryError("Only SELECT queries can be run here. This box reads data; it cannot change it.")
        return sql

    def plan(self, name: str, values: list | None = None) -> list[tuple[int, str]]:
        """Returns how SQLite will run a library query (EXPLAIN QUERY PLAN, E-9) as (depth, step) pairs in order,
        without running the query itself."""
        query, values = self.checked_values(name, values)
        return self.plan_steps(query["sql"], values)

    def plan_typed(self, text: str) -> list[tuple[int, str]]:
        """Returns the plan of one typed SELECT, worked out with the database read-only (E-8)."""
        sql = self.checked_select(text)
        try:
            self.connection.execute("PRAGMA query_only = ON;")
            return self.plan_steps(sql, [])
        except sqlite3.Error as error:
            raise QueryError(f"SQLite could not plan that query: {error}.")
        finally:
            self.connection.execute("PRAGMA query_only = OFF;")

    def plan_steps(self, sql: str, values: list) -> list[tuple[int, str]]:
        """Runs EXPLAIN QUERY PLAN and turns its (id, parent, unused, detail) rows into (depth, detail) pairs; a
        step's depth is one more than its parent's, so the steps can be indented as a tree."""
        depths = {0: -1}
        steps = []
        for step_id, parent, _, detail in self.connection.execute("EXPLAIN QUERY PLAN " + sql, values).fetchall():
            depths[step_id] = depths.get(parent, -1) + 1
            steps.append((depths[step_id], detail))
        return steps

    def explain_step(self, detail: str) -> str:
        """Explains one plan step in plain English, e.g. 'SEARCH transactions USING INDEX idx_transactions_member
        (member_number=?)' → 'Finds the matching rows of transactions through the index idx_transactions_member,
        without reading the whole table.'"""
        words = detail.split()
        table = words[1] if len(words) > 1 else ""
        if "USING INTEGER PRIMARY KEY" in detail or "USING PRIMARY KEY" in detail:
            return f"Looks up rows of {table} directly by their primary key."
        if "USING COVERING INDEX" in detail:
            index = detail.split("USING COVERING INDEX ")[1].split()[0]
            if words[0] == "SCAN":
                return (f"Reads all of {table} from the index {index}, which holds every column the query needs and "
                        f"is smaller than the table.")
            return f"Finds the matching rows of {table} in the index {index} alone, without reading the table."
        if "USING INDEX" in detail:
            index = detail.split("USING INDEX ")[1].split()[0]
            return f"Finds the matching rows of {table} through the index {index}, without reading the whole table."
        if words[:1] == ["SCAN"] and len(words) == 2:
            return f"Reads every row of {table}."
        if "TEMP B-TREE" in detail:
            purpose = detail.split("FOR ")[-1]
            return f"Builds a temporary sorted tree for {purpose}."
        return f"SQLite step: {detail}."

    def plan_summary(self, steps: list[tuple[int, str]]) -> str:
        """Sums up a plan in one sentence: which indexes it uses and which tables it reads in full."""
        indexes, full_reads = [], []
        for _, detail in steps:
            words = detail.split()
            if "INDEX " in detail:
                index = detail.split("INDEX ")[1].split()[0]
                if index not in indexes:
                    indexes.append(index)
            elif words[:1] == ["SCAN"] and len(words) == 2 and words[1] not in full_reads:
                full_reads.append(words[1])
        used = f"Uses {len(indexes)} index(es): {', '.join(indexes)}." if indexes else "Uses no index."
        read = f" Reads every row of: {', '.join(full_reads)}." if full_reads else " Reads no table in full."
        return used + read

    def schema(self) -> list[str]:
        """Returns the CREATE TABLE and CREATE INDEX statements exactly as DatabaseManager runs them."""
        return ["\n".join(line[8:] if line.startswith("        ") else line for line in statement.splitlines())
                for statement in DatabaseManager.SCHEMA]  # drop the 8-space indent the statements have in the code

    def table_counts(self) -> dict[str, int]:
        """Returns the number of rows in each table."""
        return self.database.table_counts()
