"""Brings every part of the Supermarket Basket Data Management and AI-Ready Analytics System together
(requirements R-1.2, R-6.2). The dashboard talks only to this class, so the program's logic stays testable
without a screen. SQL queries for the dashboard live in QueryLibrary (self.queries).
"""

import os

from activity_logger import ActivityLogger
from basket_analytics import BasketAnalytics
from basket_repository import BasketRepository
from data_cleaner import DataCleaner
from data_loader import DataLoadError, DataLoader
from database_manager import DatabaseManager
from query_library import QueryLibrary
from report_exporter import ReportExporter
from settings import Settings
from visualisation_service import VisualisationService


class BasketSystem:
    """Owns one database connection and the services built on it (composition)."""

    def __init__(self, database_path: str, output_folder: str, settings: Settings | None = None):
        """Creates the output folder if needed, opens the database (creating its tables) and sets up every service.
        `settings` are the values from settings.txt (D-64); without them the defaults are used."""
        self.settings = settings if settings is not None else Settings()
        os.makedirs(output_folder, exist_ok=True)
        self.output_folder = output_folder
        self.database = DatabaseManager(database_path)
        self.database.create_tables()
        self.repository = BasketRepository(self.database)
        self.analytics = BasketAnalytics(self.database)
        self.queries = QueryLibrary(self.database)
        self.charts = VisualisationService()
        self.exporter = ReportExporter(f"{output_folder}/exports")
        self.logger = ActivityLogger(f"{output_folder}/logs")

    def load_dataset(self, csv_path: str) -> dict:
        """Loads, cleans and stores the CSV, replacing any data already stored (load or refresh, R-6.2).
        Returns the cleaning report with the stored table counts added under 'table_counts'."""
        cleaner = DataCleaner()
        records = cleaner.clean(DataLoader(csv_path).load())
        report = cleaner.report
        report["table_counts"] = self.database.load_records(records)
        self.logger.log_action(f"Loaded '{csv_path}': {report['rows_read']} rows read, "
                               f"{len(report['rows_set_aside'])} set aside, {report['records_out']} records stored")
        return report

    def check_dataset(self, csv_path: str, sample_size: int = 10) -> dict:
        """Reads and cleans a CSV without touching the database, so it can be checked before it replaces the data.
        Returns the cleaning 'report', a 'sample' of the first rows before and after cleaning, what 'would_store'
        (records, baskets, members, items, first and last date) and a 'profile' of each column (D-77)."""
        cleaner = DataCleaner()
        rows = DataLoader(csv_path).load()
        records = cleaner.clean(rows)
        sample = []
        for row_number, row in enumerate(rows[:sample_size], start=2):  # row 1 of the file is the header
            try:
                member_number, date, item = cleaner.clean_row(row)
                result = "kept"
            except ValueError as error:
                member_number, date, item, result = None, None, None, f"set aside: {error}"  # shown blank
            sample.append({"row": row_number, "member (raw)": row["Member_number"], "date (raw)": row["Date"],
                           "item (raw)": row["itemDescription"], "member": member_number, "date": date,
                           "item": item, "result": result})
        dates = sorted({record["date"] for record in records})
        would_store = {"records": len(records), "baskets": len({record["basket_id"] for record in records}),
                       "members": len({record["member_number"] for record in records}),
                       "items": len({record["item"] for record in records}),
                       "first_date": dates[0] if dates else None, "last_date": dates[-1] if dates else None}
        return {"report": cleaner.report, "sample": sample, "would_store": would_store,
                "profile": cleaner.profile(rows), "rejections": cleaner.rejections(rows)}

    def load_history(self) -> dict:
        """Returns the last successful load recorded in the activity log ('last_load', None if there is none) and
        the basket edits made since then ('edits_since'), which loading again would undo."""
        entries, _ = self.logger.read_entries()
        last_load, edits = None, []
        for entry in entries:
            if entry["level"] == "INFO" and entry["message"].startswith("Loaded '"):
                last_load, edits = entry, []
            elif entry["area"] == "Edits":
                edits.append(entry)
        return {"last_load": last_load, "edits_since": edits}

    def save_upload(self, file_name: str, content: bytes) -> str:
        """Saves a CSV file uploaded through the dashboard into output/uploads and returns its path, so it can
        be loaded with load_dataset() exactly like a file already on disk."""
        if not file_name.endswith(".csv") or os.sep in file_name:
            raise DataLoadError(f"Please upload a .csv file (got '{file_name}').")
        folder = os.path.join(self.output_folder, "uploads")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, file_name)
        with open(path, "wb") as file:
            file.write(content)
        self.logger.log_action(f"Uploaded '{file_name}' ({len(content)} bytes)")
        return path

    def has_data(self) -> bool:
        """Returns True if the database holds at least one basket item."""
        return self.database.table_counts()["basket_items"] > 0

    def close(self) -> None:
        """Closes the database connection."""
        self.database.close()
