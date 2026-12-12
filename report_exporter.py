"""Exports filtered records and statistics tables to CSV files (extension features in requirement R-7)."""

import csv
import os

from basket_errors import BasketSystemError


class ExportError(BasketSystemError):
    """Raised when an export cannot be written."""


class ReportExporter:
    """Writes records and report tables as CSV files into one export folder."""

    RECORD_COLUMNS = ["basket_id", "member_number", "date", "item", "quantity"]

    def __init__(self, export_folder: str):
        """Remembers the folder exports go into; it is created when the first file is written."""
        self.export_folder = export_folder

    def export_records(self, records: list[dict], filename: str) -> str:
        """Writes basket records (e.g. a filtered search result) to a CSV file and returns its path."""
        return self.export_table(self.RECORD_COLUMNS, [[record[column] for column in self.RECORD_COLUMNS]
                                                       for record in records], filename)

    def export_table(self, headers: list[str], rows: list, filename: str) -> str:
        """Writes a header row and data rows (e.g. a statistics table) to a CSV file and returns its path."""
        if not filename.endswith(".csv") or os.sep in filename:
            raise ExportError(f"The export file name must be a plain name ending in .csv (got '{filename}').")
        path = os.path.join(self.export_folder, filename)
        try:
            os.makedirs(self.export_folder, exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="") as file:
                writer = csv.writer(file)  # quotes any value containing a comma, so the file stays valid
                writer.writerow(headers)
                for row in rows:
                    writer.writerow(row)
        except OSError as error:
            raise ExportError(f"The export could not be saved to '{path}' ({error}).")
        return path
