"""Loads the supermarket basket dataset from a CSV file (requirements R-2.1 and R-2.2)."""

import csv

from basket_errors import BasketSystemError


class DataLoadError(BasketSystemError):
    """Raised when the basket CSV file cannot be loaded or lacks a required column."""


class DataLoader:
    """Reads the basket CSV file and checks that it has the required columns."""

    REQUIRED_COLUMNS = ("Member_number", "Date", "itemDescription")

    def __init__(self, csv_path: str):
        """Stores the path of the CSV file to load."""
        self.csv_path = csv_path

    def load(self) -> list[dict[str, str | None]]:
        """Returns one dictionary per row with the raw text of the three required columns (None if a row is too short)."""
        try:
            with open(self.csv_path, "r", encoding="utf-8") as file:
                reader = csv.DictReader(file)
                self.validate_columns(reader.fieldnames)
                return [{column: row[column] for column in self.REQUIRED_COLUMNS} for row in reader]
        except FileNotFoundError:
            raise DataLoadError(f"The data file '{self.csv_path}' could not be found. Check the file path and try again.")

    def validate_columns(self, header: list[str] | None) -> None:
        """Raises DataLoadError if the file is empty or any required column is missing from the header."""
        if header is None:
            raise DataLoadError(f"The data file '{self.csv_path}' is empty. It needs a header row with the columns: "
                                f"{', '.join(self.REQUIRED_COLUMNS)}.")

        missing = [column for column in self.REQUIRED_COLUMNS if column not in header]
        if missing:
            raise DataLoadError(f"The data file '{self.csv_path}' is missing the column(s): {', '.join(missing)}. "
                                f"Columns found: {', '.join(header)}.")
