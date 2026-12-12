"""Cleans and prepares the raw basket rows (requirements R-2.3 to R-2.10)."""

from datetime import datetime


class DataCleaner:
    """Validates raw rows, standardises them, counts repeats and groups items into baskets."""

    DATE_FORMAT_IN = "%d-%m-%Y"
    DATE_FORMAT_OUT = "%Y-%m-%d"
    DATE_FORMAT_DISPLAY = "%a %d %b %Y"  # e.g. Tue 21 Jul 2015, for people to read on screen

    def __init__(self):
        """Starts with an empty cleaning report, filled in by clean()."""
        self.report = {}

    def clean(self, rows: list[dict[str, str | None]]) -> list[dict]:
        """Returns one clean record per member-date-item combination and fills in self.report."""
        quantities: dict[tuple[int, str, str], int] = {}
        set_aside: list[tuple[int, str]] = []
        names_changed: dict[str, int] = {}

        for row_number, row in enumerate(rows, start=2):  # row 1 of the file is the header
            try:
                member_number, date, item = self.clean_row(row)
            except ValueError as error:
                set_aside.append((row_number, f"{error}"))
                continue

            if item != row["itemDescription"]:
                names_changed[row["itemDescription"]] = names_changed.get(row["itemDescription"], 0) + 1

            key = (member_number, date, item)
            quantities[key] = quantities.get(key, 0) + 1

        records = [{"basket_id": self.make_basket_id(member_number, date),
                    "member_number": member_number,
                    "date": date,
                    "item": item,
                    "quantity": quantity}
                   for (member_number, date, item), quantity in quantities.items()]

        repeated = [quantity for quantity in quantities.values() if quantity > 1]
        self.report = {
            "rows_read": len(rows),
            "rows_set_aside": set_aside,
            "names_changed": names_changed,
            "repeated_rows": sum(repeated) - len(repeated),
            "repeated_combinations": len(repeated),
            "records_out": len(records),
        }
        return records

    def clean_row(self, row: dict[str, str | None]) -> tuple[int, str, str]:
        """Returns one raw row's (member number, YYYY-MM-DD date, tidied item), or raises ValueError saying why the
        row must be set aside."""
        self.check_not_missing(row)
        return (self.parse_member_number(row["Member_number"]), self.parse_date(row["Date"]),
                self.tidy_item(row["itemDescription"]))

    def check_not_missing(self, row: dict[str, str | None]) -> None:
        """Raises ValueError if any value in the row is missing or blank."""
        for column, value in row.items():
            if value is None or value.strip() == "":
                raise ValueError(f"missing value in column {column}")

    def parse_member_number(self, text: str) -> int:
        """Returns the member number as a whole number above zero, or raises ValueError."""
        try:
            member_number = int(text)
        except ValueError:
            raise ValueError(f"invalid member number '{text}' (must be a whole number)")
        if member_number <= 0:
            raise ValueError(f"invalid member number '{text}' (must be above zero)")
        return member_number

    def parse_date(self, text: str) -> str:
        """Converts a DD-MM-YYYY date into YYYY-MM-DD text, or raises ValueError if it is not a real date."""
        try:
            return datetime.strptime(text.strip(), self.DATE_FORMAT_IN).strftime(self.DATE_FORMAT_OUT)
        except ValueError:
            raise ValueError(f"invalid date '{text}' (expected a real date written as DD-MM-YYYY)")

    COLUMNS = ("Member_number", "Date", "itemDescription")

    def rejections(self, rows: list[dict[str, str | None]]) -> tuple[list[tuple], list[tuple[str, int]]]:
        """The rows the last clean() set aside, with their raw values: (row, reason, member, date, item), and how
        many were set aside for each kind of reason (the reason without the quoted value), most common first
        (D-78). Row r of the file is rows[r - 2], because row 1 is the header."""
        details, kinds = [], {}
        for row_number, reason in self.report.get("rows_set_aside", []):
            raw = rows[row_number - 2]
            details.append((row_number, reason, raw.get("Member_number"), raw.get("Date"),
                            raw.get("itemDescription")))
            kind = reason.split(" '")[0]
            kinds[kind] = kinds.get(kind, 0) + 1
        return details, sorted(kinds.items(), key=lambda pair: (-pair[1], pair[0]))

    def profile(self, rows: list[dict[str, str | None]]) -> list[dict]:
        """A profile of each of the three columns before cleaning (D-77): values filled in, missing, different raw
        values, values that fail the column's own cleaning rule (with up to three examples), the range of the valid
        values (lowest–highest member, earliest–latest date) or, for items, the most common name and how many
        names cleaning would change. One pass over the rows, O(n)."""
        profile = []
        for column in self.COLUMNS:
            filled = missing = 0
            raw_values: dict[str, int] = {}
            valid: list = []
            failures: list[str] = []
            for row in rows:
                value = row.get(column)
                if value is None or value.strip() == "":
                    missing += 1
                    continue
                filled += 1
                raw_values[value] = raw_values.get(value, 0) + 1
                try:
                    if column == "Member_number":
                        valid.append(self.parse_member_number(value))
                    elif column == "Date":
                        valid.append(self.parse_date(value))
                    else:
                        valid.append(self.tidy_item(value))
                except ValueError:
                    failures.append(value)
            entry = {"column": column, "filled": filled, "missing": missing, "different": len(raw_values),
                     "invalid": len(failures), "invalid_examples": list(dict.fromkeys(failures))[:3]}
            if len(valid) == 0:
                entry["summary"] = "no valid values"
            elif column == "Member_number":
                entry["summary"] = f"{min(valid)} to {max(valid)}"
            elif column == "Date":
                entry["summary"] = f"{self.display_date(min(valid))} to {self.display_date(max(valid))}"
            else:
                counts: dict[str, int] = {}
                for item in valid:
                    counts[item] = counts.get(item, 0) + 1
                common = min(counts, key=lambda item: (-counts[item], item))
                changed = sum(times for raw, times in raw_values.items() if self.tidy_item(raw) != raw)
                entry["summary"] = (f"{len(counts)} items after tidying; most common '{common}' "
                                    f"({counts[common]:,} rows); {changed:,} names changed by tidying")
            profile.append(entry)
        return profile

    def display_date(self, stored_date: str) -> str:
        """Turns a stored YYYY-MM-DD date into a readable one such as 'Tue 21 Jul 2015'."""
        return datetime.strptime(stored_date, self.DATE_FORMAT_OUT).strftime(self.DATE_FORMAT_DISPLAY)

    def tidy_item(self, text: str) -> str:
        """Trims spaces, collapses repeated spaces and lowercases an item name."""
        return " ".join(text.split()).lower()

    def make_basket_id(self, member_number: int, date: str) -> str:
        """Builds the basket identifier from the member number and the YYYY-MM-DD date."""
        return f"{member_number}_{date}"

    def group_baskets(self, records: list[dict]) -> dict[str, list[str]]:
        """Maps each basket identifier to the list of items in that basket."""
        baskets: dict[str, list[str]] = {}
        for record in records:
            baskets.setdefault(record["basket_id"], []).append(record["item"])
        return baskets
