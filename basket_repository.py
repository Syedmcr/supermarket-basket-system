"""Retrieves, searches, adds, updates and deletes basket records with SQL (requirements R-3.5 to R-3.8)."""

from basket_errors import BasketSystemError
from data_cleaner import DataCleaner
from database_manager import DatabaseManager


class RepositoryError(BasketSystemError):
    """Raised when a search or change cannot be carried out, with a message the user can act on."""


class BasketRepository:
    """Gives the rest of the program SQL access to basket records, identified by member, date and item."""

    RECORD_QUERY = """
        SELECT transactions.basket_code,
               transactions.member_number,
               transactions.transaction_date,
               items.item_name,
               basket_items.quantity
        FROM basket_items
        JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
        JOIN items ON basket_items.item_id = items.item_id
        {where}
        ORDER BY {order}
        {limit};"""

    # Fixed ORDER BY clauses the user can choose between by name; user input never reaches the SQL text.
    RECORD_SORTS = {
        "Oldest first": "transactions.transaction_date, transactions.member_number, items.item_name",
        "Newest first": "transactions.transaction_date DESC, transactions.member_number, items.item_name",
        "Member number": "transactions.member_number, transactions.transaction_date, items.item_name",
        "Item name": "items.item_name, transactions.transaction_date, transactions.member_number",
    }
    BASKET_SORTS = ("Oldest first", "Newest first", "Member number", "Largest basket")
    CHANGE_ACTIONS = ("add", "update", "remove")

    def __init__(self, database: DatabaseManager):
        """Keeps the database to query and a DataCleaner whose rules check user input."""
        self.connection = database.connection
        self.cleaner = DataCleaner()

    # ----- reading and searching -------------------------------------------------------------

    def get_records(self, limit: int, sort: str = "Oldest first") -> list[dict]:
        """Returns the first `limit` records in the chosen order (one of RECORD_SORTS)."""
        if limit < 1:
            raise RepositoryError(f"The number of records to show must be 1 or more (got {limit}).")
        return self.run_record_query("", (limit,), "LIMIT ?", self.check_sort(sort, list(self.RECORD_SORTS)))

    def record_count(self) -> int:
        """Returns how many basket records are stored (used to work out how many pages there are)."""
        return self.connection.execute("SELECT COUNT(*) FROM basket_items;").fetchone()[0]

    def get_records_page(self, page_number: int, page_size: int, sort: str = "Oldest first") -> list[dict]:
        """Returns one page of records in the chosen order (page 1 is the first `page_size` records). SQL OFFSET is
        not in the course materials, so the rows up to the end of the page are fetched with LIMIT and the earlier
        pages are cut off with list slicing."""
        self.check_page(page_number, page_size)
        return self.get_records(page_number * page_size, sort)[(page_number - 1) * page_size:]

    def get_baskets_page(self, page_number: int, page_size: int, sort: str = "Oldest first") -> list[dict]:
        """Returns one page of baskets (one row per shopping trip, from baskets_from) in the chosen order
        (one of BASKET_SORTS). The baskets are grouped and sorted in Python, then the page is sliced out."""
        self.check_page(page_number, page_size)
        return self.all_baskets(sort)[(page_number - 1) * page_size:page_number * page_size]

    def all_baskets(self, sort: str = "Oldest first") -> list[dict]:
        """Returns every basket in the chosen order (one of BASKET_SORTS)."""
        self.check_sort(sort, list(self.BASKET_SORTS))
        baskets = self.baskets_from(self.get_all_records())  # already oldest first, then member number
        if sort == "Newest first":
            return sorted(baskets, key=lambda basket: (basket["date"], -basket["member_number"]), reverse=True)
        if sort == "Member number":
            return sorted(baskets, key=lambda basket: (basket["member_number"], basket["date"]))
        if sort == "Largest basket":
            return sorted(baskets, key=lambda basket: (-basket["basket_size"], basket["date"], basket["member_number"]))
        return baskets

    def jump_page(self, view: str, sort: str, page_size: int, date: str | None = None,
                  member: int | None = None) -> tuple[int, dict]:
        """Finds the page where a YYYY-MM-DD date (in a date sort) or a member number (in the member sort) starts,
        in the Baskets or Items view. Returns (page number, the first row shown there). If nothing matches
        exactly, the next row in the chosen order is used: the next day with baskets, or the next member number."""
        self.check_page(1, page_size)
        if view not in ("Baskets", "Items"):
            raise RepositoryError(f"'{view}' is not a view. Choose Baskets or Items.")
        rows = self.all_baskets(sort) if view == "Baskets" else self.get_records(self.record_count(), sort)
        if date is not None and sort == "Oldest first":
            matches = [index for index, row in enumerate(rows) if row["date"] >= date]
        elif date is not None and sort == "Newest first":
            matches = [index for index, row in enumerate(rows) if row["date"] <= date]
        elif member is not None and sort == "Member number":
            matches = [index for index, row in enumerate(rows) if row["member_number"] >= member]
        else:
            raise RepositoryError("Jump to a date needs the Oldest first or Newest first order; jump to a member "
                                  "needs the Member number order.")
        if len(matches) == 0:
            if date is None:
                target = f"member {member} or a higher member number"
            else:
                target = f"{date} or {'later' if sort == 'Oldest first' else 'earlier'}"
            raise RepositoryError(f"Nothing in the data comes at {target}.")
        return matches[0] // page_size + 1, rows[matches[0]]

    def member_trips(self, member_number: int) -> list[str]:
        """Returns the YYYY-MM-DD dates of a member's shopping trips, oldest first (empty if none)."""
        return [date for (date,) in self.connection.execute(
            "SELECT transaction_date FROM transactions WHERE member_number = ? ORDER BY transaction_date;",
            (member_number,))]

    def basket_count(self) -> int:
        """Returns how many baskets (shopping trips) are stored."""
        return self.connection.execute("SELECT COUNT(*) FROM transactions;").fetchone()[0]

    def date_range(self) -> tuple[str, str] | None:
        """Returns the first and last YYYY-MM-DD dates that have baskets, or None if there are none."""
        first, last = self.connection.execute(
            "SELECT MIN(transaction_date), MAX(transaction_date) FROM transactions;").fetchone()
        return None if first is None else (first, last)

    def get_basket_by_code(self, basket_code: str) -> list[dict]:
        """Returns the records of one basket from its code, e.g. '1808_2015-07-21' (empty if there is none)."""
        return self.run_record_query("WHERE transactions.basket_code = ?", (basket_code,))

    def check_page(self, page_number: int, page_size: int) -> None:
        """Raises RepositoryError if a page number or page size is below 1."""
        if page_number < 1 or page_size < 1:
            raise RepositoryError(f"The page number and page size must be 1 or more "
                                  f"(got page {page_number}, size {page_size}).")

    def check_sort(self, sort: str, choices: list[str]) -> str:
        """Returns the ORDER BY text for a record sort (or the name for a basket sort), refusing unknown choices."""
        if sort not in choices:
            raise RepositoryError(f"'{sort}' is not a sort order. Choose one of: {', '.join(choices)}.")
        return self.RECORD_SORTS.get(sort, sort)

    def get_basket(self, member_text: str, date_text: str) -> list[dict]:
        """Returns the records of one member's basket on one DD-MM-YYYY date (empty if there is no such basket)."""
        member_number, date = self.check_member(member_text), self.check_date(date_text)
        return self.run_record_query("WHERE transactions.member_number = ? AND transactions.transaction_date = ?",
                                     (member_number, date))

    def get_all_records(self) -> list[dict]:
        """Returns every record in date order (used to build the co-occurrence graph from the current data)."""
        return self.run_record_query("", ())

    def item_names(self) -> list[str]:
        """Returns every known item name in alphabetical order (offered as choices so users cannot mistype)."""
        return [name for (name,) in self.connection.execute("SELECT item_name FROM items ORDER BY item_name;")]

    def search(self, member_text: str = "", item_text: str = "", period: tuple[str, str] | None = None,
               min_size: int | None = None, max_size: int | None = None,
               min_item_total: int | None = None) -> tuple[list[dict], str, list]:
        """Combined search: every filter is optional and they all apply together (AND). Blank text means no
        filter. `period` is a (start, end) pair of YYYY-MM-DD dates. Basket size (different items in the whole
        basket) and item popularity (units bought in the period) are applied in Python after the SQL query,
        because filtering on them inside SQL needs subqueries, which the course materials do not cover.
        Returns (records, the SQL that was run, its parameter values)."""
        conditions, parameters = [], []
        if member_text.strip() != "":
            conditions.append("transactions.member_number = ?")
            parameters.append(self.check_member(member_text))
        if self.cleaner.tidy_item(item_text) != "":
            conditions.append("items.item_name LIKE ?")
            parameters.append(f"%{self.cleaner.tidy_item(item_text)}%")
        if period is not None:
            if period[0] > period[1]:
                raise RepositoryError(f"The start date {period[0]} is after the end date {period[1]}.")
            conditions.append("transactions.transaction_date BETWEEN ? AND ?")
            parameters.append(period[0])
            parameters.append(period[1])
        self.check_size_range(min_size, max_size)
        if min_item_total is not None and min_item_total < 1:
            raise RepositoryError(f"The minimum number of units bought must be 1 or more (got {min_item_total}).")

        where = "WHERE " + " AND ".join(conditions) if conditions else ""  # fixed clauses only; values are ? parameters
        records = self.run_record_query(where, tuple(parameters))
        if min_size is not None or max_size is not None:
            sizes = self.basket_sizes()
            records = [r for r in records if (min_size is None or sizes[r["basket_id"]] >= min_size)
                       and (max_size is None or sizes[r["basket_id"]] <= max_size)]
        if min_item_total is not None:
            popular = self.popular_items(min_item_total, period)
            records = [r for r in records if r["item"] in popular]
        sql = " ".join(self.RECORD_QUERY.format(where=where, limit="", order=self.RECORD_SORTS["Oldest first"]).split())
        return records, sql, parameters

    def check_size_range(self, min_size: int | None, max_size: int | None) -> None:
        """Raises RepositoryError if a basket-size limit is below 1 or the minimum is above the maximum."""
        for limit in (min_size, max_size):
            if limit is not None and limit < 1:
                raise RepositoryError(f"Basket sizes must be 1 or more (got {limit}).")
        if min_size is not None and max_size is not None and min_size > max_size:
            raise RepositoryError(f"The smallest basket size ({min_size}) is bigger than the largest ({max_size}).")

    def basket_sizes(self) -> dict[str, int]:
        """Returns {basket code: number of different items in the whole basket}."""
        return {code: size for code, size in self.connection.execute(
            """SELECT transactions.basket_code, COUNT(*)
               FROM basket_items
               JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
               GROUP BY transactions.basket_code;""")}

    def popular_items(self, min_total: int, period: tuple[str, str] | None = None) -> set[str]:
        """Returns the items bought at least `min_total` times (summed quantity) in the period, using HAVING."""
        where, parameters = ("WHERE transactions.transaction_date BETWEEN ? AND ?", period) if period else ("", ())
        return set([name for (name,) in self.connection.execute(
            f"""SELECT items.item_name
                FROM basket_items
                JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
                JOIN items ON basket_items.item_id = items.item_id
                {where}
                GROUP BY items.item_name
                HAVING SUM(basket_items.quantity) >= ?;""", tuple(parameters) + (min_total,))])

    def baskets_from(self, records: list[dict]) -> list[dict]:
        """Turns records into one row per basket: code, member, date, size of the whole basket and the items
        from the records (so a filtered search shows which items in each basket matched)."""
        sizes = self.basket_sizes()
        baskets: dict[str, dict] = {}
        for record in records:
            basket = baskets.setdefault(record["basket_id"], {
                "basket_id": record["basket_id"], "member_number": record["member_number"], "date": record["date"],
                "basket_size": sizes[record["basket_id"]], "matching_items": []})
            basket["matching_items"].append(record["item"])
        for basket in baskets.values():
            basket["matching_items"] = ", ".join(basket["matching_items"])
        return list(baskets.values())

    def run_record_query(self, where: str, parameters: tuple, limit: str = "", order: str = "") -> list[dict]:
        """Runs the shared record query with fixed WHERE / ORDER BY / LIMIT text (oldest first unless another
        RECORD_SORTS clause is given) and returns records as dictionaries."""
        sql = self.RECORD_QUERY.format(where=where, limit=limit, order=order or self.RECORD_SORTS["Oldest first"])
        rows = self.connection.execute(sql, parameters).fetchall()
        return [{"basket_id": basket_id, "member_number": member_number, "date": date, "item": item,
                 "quantity": quantity}
                for basket_id, member_number, date, item, quantity in rows]

    # ----- changing data ---------------------------------------------------------------------

    def add_item(self, member_text: str, date_text: str, item_text: str, quantity_text: str = "1") -> None:
        """Adds a known item to a member's basket on a date, creating the member and basket if they are new."""
        self.apply_basket_changes(member_text, date_text, [("add", item_text, quantity_text)])

    def update_quantity(self, member_text: str, date_text: str, item_text: str, quantity_text: str) -> None:
        """Changes the quantity of an item already in a member's basket on a date."""
        self.apply_basket_changes(member_text, date_text, [("update", item_text, quantity_text)])

    def delete_item(self, member_text: str, date_text: str, item_text: str) -> None:
        """Removes an item from a member's basket on a date, and removes the basket if it is now empty."""
        self.apply_basket_changes(member_text, date_text, [("remove", item_text, "")])

    def apply_basket_changes(self, member_text: str, date_text: str, changes: list[tuple[str, str, str]]) -> None:
        """Applies several changes to one member's basket on one DD-MM-YYYY date as a single transaction. Each
        change is (action, item, quantity text): action 'add', 'update' or 'remove' (the quantity is not used for
        'remove'). Every change is checked before anything is written, and the writes run inside one
        `with connection:` block, so either all changes are stored or none is. Adding to a basket that does not
        exist creates it (and the member if new); removing its last item deletes the basket but keeps the member."""
        member_number, date = self.check_member(member_text), self.check_date(date_text)
        if len(changes) == 0:
            raise RepositoryError("There are no changes to save.")
        in_basket = [record["item"] for record in self.get_basket(member_text, date_text)]
        checked, seen = [], []
        for action, item_text, quantity_text in changes:
            if action not in self.CHANGE_ACTIONS:
                raise RepositoryError(f"'{action}' is not a change. Use one of: {', '.join(self.CHANGE_ACTIONS)}.")
            item_id, item = self.check_known_item(item_text)
            if item in seen:
                raise RepositoryError(f"'{item}' appears more than once in these changes. Make one change per item.")
            seen.append(item)
            quantity = None
            if action != "remove":
                quantity = self.check_quantity(quantity_text, " To remove the item, delete it instead."
                                               if action == "update" else "")
            if action == "add" and item in in_basket:
                raise RepositoryError(f"'{item}' is already in member {member_number}'s basket on {date_text}. "
                                      f"Update its quantity instead.")
            if action != "add" and item not in in_basket:
                raise RepositoryError(f"'{item}' is not in member {member_number}'s basket on {date_text}.")
            checked.append((action, item_id, quantity))
        basket_code = self.cleaner.make_basket_id(member_number, date)
        with self.connection:
            transaction_id = self.find_transaction_id(basket_code)
            if transaction_id is None:  # a new basket: only possible when every change is an add
                if self.connection.execute("SELECT member_number FROM members WHERE member_number = ?;",
                                           (member_number,)).fetchone() is None:
                    self.connection.execute("INSERT INTO members (member_number) VALUES (?);", (member_number,))
                self.connection.execute(
                    "INSERT INTO transactions (basket_code, member_number, transaction_date) VALUES (?, ?, ?);",
                    (basket_code, member_number, date))
                transaction_id = self.find_transaction_id(basket_code)
            for action, item_id, quantity in checked:
                if action == "add":
                    self.connection.execute(
                        "INSERT INTO basket_items (transaction_id, item_id, quantity) VALUES (?, ?, ?);",
                        (transaction_id, item_id, quantity))
                elif action == "update":
                    self.connection.execute(
                        "UPDATE basket_items SET quantity = ? WHERE item_id = ? AND transaction_id = ?;",
                        (quantity, item_id, transaction_id))
                else:
                    self.connection.execute("DELETE FROM basket_items WHERE item_id = ? AND transaction_id = ?;",
                                            (item_id, transaction_id))
            if self.connection.execute("SELECT basket_item_id FROM basket_items WHERE transaction_id = ?;",
                                       (transaction_id,)).fetchone() is None:
                self.connection.execute("DELETE FROM transactions WHERE transaction_id = ?;", (transaction_id,))

    def basket_difference(self, before: dict[str, int], after: dict[str, int]) -> list[tuple[str, str, str]]:
        """Returns the changes that turn one basket into another (each a dictionary of item → quantity), in the
        form apply_basket_changes() takes: removes and quantity updates in `before`'s order, then adds in `after`'s.
        Used to save an edited basket, and with the two swapped to undo a save."""
        changes = []
        for item, quantity in before.items():
            if item not in after:
                changes.append(("remove", item, ""))
            elif after[item] != quantity:
                changes.append(("update", item, str(after[item])))
        for item, quantity in after.items():
            if item not in before:
                changes.append(("add", item, str(quantity)))
        return changes

    def find_transaction_id(self, basket_code: str) -> int | None:
        """Returns the database ID of a basket, or None if there is no such basket."""
        row = self.connection.execute("SELECT transaction_id FROM transactions WHERE basket_code = ?;",
                                      (basket_code,)).fetchone()
        return None if row is None else row[0]

    # ----- checking user input with the cleaner's rules --------------------------------------

    def check_member(self, member_text: str) -> int:
        """Returns a valid member number or raises RepositoryError."""
        try:
            return self.cleaner.parse_member_number(member_text)
        except ValueError as error:
            raise RepositoryError(f"Sorry, that is an {error}.")

    def check_date(self, date_text: str) -> str:
        """Returns a DD-MM-YYYY date as YYYY-MM-DD or raises RepositoryError."""
        try:
            return self.cleaner.parse_date(date_text)
        except ValueError as error:
            raise RepositoryError(f"Sorry, that is an {error}.")

    def check_known_item(self, item_text: str) -> tuple[int, str]:
        """Returns the ID and tidied name of an item already in the database, or raises RepositoryError."""
        item = self.cleaner.tidy_item(item_text)
        row = self.connection.execute("SELECT item_id FROM items WHERE item_name = ?;", (item,)).fetchone()
        if row is None:
            raise RepositoryError(f"'{item_text.strip()}' is not a known item. Check the spelling, or search the "
                                  f"item names first.")
        return row[0], item

    def check_quantity(self, quantity_text: str, zero_hint: str = "") -> int:
        """Returns the quantity as a whole number of 1 or more, or raises RepositoryError."""
        try:
            quantity = int(quantity_text)
        except ValueError:
            raise RepositoryError(f"The quantity must be a whole number (got '{quantity_text}').")
        if quantity < 1:
            raise RepositoryError(f"The quantity must be 1 or more (got {quantity}).{zero_hint}")
        return quantity
