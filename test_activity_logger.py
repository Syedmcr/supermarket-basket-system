"""Unit tests for ActivityLogger. Run from the project folder: python -m unittest test_activity_logger -v"""

import os
import unittest
from datetime import datetime

from activity_logger import ActivityLogger, LoggerError

LOG_FOLDER = "test_data/logs"
LOG_PATH = LOG_FOLDER + "/test_activity.log"

# A hand-written log: 7 readable entries over three days (5 actions, 2 errors, one error repeated), plus 2 broken
# lines that must be skipped and counted.
SAMPLE_LINES = [
    "2015-03-01 09:00:00 | INFO | Loaded 'data/Supermarket_dataset_PAI.csv': 38765 rows read",
    "2015-03-01 09:05:00 | INFO | Searched — Filters: member 1808 (17 records)",
    "2015-03-01 09:06:00 | ERROR | 'whole mlik' is not a known item.",
    "not a log line at all",
    "2015-03-02 10:00:00 | INFO | Add an item: member 1808, 21-07-2015, butter, quantity 1",
    "2015-03-02 10:01:00 | ERROR | 'whole mlik' is not a known item.",
    "2015-03-02 10:02:00 | WARNING | an unknown level",
    "2015-03-04 11:00:00 | INFO | Ran SQL query 'Most bought items' with [10] (10 rows)",
    "2015-03-04 11:30:00 | INFO | Something new nobody mapped",
]


def fresh_logger() -> ActivityLogger:
    """Returns a logger whose test log file and folder have been removed first."""
    if os.path.exists(LOG_PATH):
        os.remove(LOG_PATH)
    if os.path.exists(LOG_FOLDER):
        os.rmdir(LOG_FOLDER)
    return ActivityLogger(LOG_FOLDER, "test_activity.log")


def sample_logger() -> ActivityLogger:
    """Returns a logger whose file holds SAMPLE_LINES."""
    logger = fresh_logger()
    os.makedirs(LOG_FOLDER)
    with open(LOG_PATH, "w", encoding="utf-8") as file:
        file.write("\n".join(SAMPLE_LINES) + "\n")
    return logger


def tidy_up() -> None:
    """Deletes the test log file and folder."""
    fresh_logger()


def sample_entries() -> list[dict]:
    """Reads the sample log and tidies up."""
    entries, _ = sample_logger().read_entries()
    tidy_up()
    return entries


class TestWritingTheLog(unittest.TestCase):
    """Checks what is written to the log."""

    def test_action_line_format(self):
        logger = fresh_logger()
        logger.log_action("Loaded dataset")
        with open(LOG_PATH, encoding="utf-8") as file:
            line = file.read().rstrip("\n")
        tidy_up()
        timestamp, level, message = line.split(" | ")
        datetime.strptime(timestamp, ActivityLogger.TIMESTAMP_FORMAT)  # raises ValueError if the format is wrong
        self.assertEqual((level, message), ("INFO", "Loaded dataset"))

    def test_error_entry_read_back(self):
        logger = fresh_logger()
        logger.log_error("'whole mlik' is not a known item.")
        entry = logger.read_entries()[0][0]
        tidy_up()
        self.assertEqual((entry["level"], entry["area"], entry["message"]),
                         ("ERROR", "Problems", "'whole mlik' is not a known item."))
        self.assertEqual(entry["date"], entry["time"][:10])

    def test_entries_are_appended_and_read_oldest_first(self):
        logger = fresh_logger()
        for number in range(1, 4):
            logger.log_action(f"action {number}")
        messages = [entry["message"] for entry in logger.read_entries()[0]]
        tidy_up()
        self.assertEqual(messages, ["action 1", "action 2", "action 3"])

    def test_line_breaks_are_kept_on_one_line(self):
        logger = fresh_logger()
        logger.log_action("first line\nsecond   line")
        entries = logger.read_entries()[0]
        tidy_up()
        self.assertEqual([entry["message"] for entry in entries], ["first line second line"])

    def test_log_folder_is_created_when_missing(self):
        logger = fresh_logger()
        logger.log_action("first entry")
        created = os.path.exists(LOG_PATH)
        tidy_up()
        self.assertTrue(created)


class TestReadingTheLog(unittest.TestCase):
    """Checks reading, areas and skipped lines."""

    def test_no_log_file_yet_gives_nothing(self):
        self.assertEqual(fresh_logger().read_entries(), ([], 0))

    def test_broken_lines_are_skipped_and_counted(self):
        entries, unreadable = sample_logger().read_entries()
        tidy_up()
        self.assertEqual((len(entries), unreadable), (7, 2))

    def test_message_containing_the_separator_is_kept_whole(self):
        logger = sample_logger()
        with open(LOG_PATH, "a", encoding="utf-8") as file:
            file.write("2015-03-05 08:00:00 | INFO | Searched — a | b (3 records)\n")
        message = logger.read_entries()[0][-1]["message"]
        tidy_up()
        self.assertEqual(message, "Searched — a | b (3 records)")

    def test_areas_of_the_sample(self):
        self.assertEqual([entry["area"] for entry in sample_entries()],
                         ["Data loading", "Search", "Problems", "Edits", "Problems", "SQL queries", "Other"])

    def test_every_area_rule_matches_a_real_message(self):
        logger = fresh_logger()
        messages = {"Uploaded 'one_row.csv' (60 bytes)": "Data loading",
                    "Checked 'data/Supermarket_dataset_PAI.csv': 38765 rows read, 0 would be set aside": "Data checks",
                    "Change a quantity: member 1808, 21-07-2015, butter, quantity 2": "Edits",
                    "Delete an item: member 1808, 21-07-2015, butter": "Edits",
                    "Viewed overview for 2015": "Overview",
                    "Viewed baskets, newest first, page 1 of 599": "View records",
                    "Viewed items, oldest first, page 2 of 1521": "View records",
                    "Viewed statistics for all data": "Statistics",
                    "Viewed charts (Top items) for 2015": "Charts",
                    "Explored item relationships for whole milk (all data)": "Item relationships",
                    "Ran typed SELECT query (8 rows)": "SQL queries",
                    "Exported sql_result.csv": "Exports"}
        for message, area in messages.items():
            self.assertEqual(logger.area_of("INFO", message), area, message)

    def test_error_is_a_problem_whatever_it_says(self):
        self.assertEqual(fresh_logger().area_of("ERROR", "Exported nothing"), "Problems")


class TestFilteringTheLog(unittest.TestCase):
    """Checks every filter, alone and combined, with boundary dates."""

    def messages(self, **filters) -> list[str]:
        """Filters the sample entries and returns the messages' first two words."""
        kept = fresh_logger().filter_entries(sample_entries(), **filters)
        return [" ".join(entry["message"].split()[:2]) for entry in kept]

    def test_no_filters_gives_everything_newest_first(self):
        self.assertEqual(self.messages(), ["Something new", "Ran SQL", "'whole mlik'", "Add an", "'whole mlik'",
                                           "Searched —", "Loaded 'data/Supermarket_dataset_PAI.csv':"])

    def test_oldest_first(self):
        self.assertEqual(self.messages(newest_first=False)[0], "Loaded 'data/Supermarket_dataset_PAI.csv':")

    def test_level(self):
        self.assertEqual(len(self.messages(level="ERROR")), 2)
        self.assertEqual(len(self.messages(level="INFO")), 5)

    def test_areas(self):
        self.assertEqual(self.messages(areas=["Edits", "Data loading"]),
                         ["Add an", "Loaded 'data/Supermarket_dataset_PAI.csv':"])
        self.assertEqual(self.messages(areas=[]), [])

    def test_date_range_includes_both_end_days(self):
        self.assertEqual(self.messages(start="2015-03-02", end="2015-03-02"), ["'whole mlik'", "Add an"])
        self.assertEqual(len(self.messages(start="2015-03-01", end="2015-03-04")), 7)

    def test_day_without_entries_gives_nothing(self):
        self.assertEqual(self.messages(start="2015-03-03", end="2015-03-03"), [])

    def test_only_a_start_or_only_an_end(self):
        self.assertEqual(len(self.messages(start="2015-03-04")), 2)
        self.assertEqual(len(self.messages(end="2015-03-01")), 3)

    def test_text_ignores_case_and_spaces(self):
        self.assertEqual(self.messages(text="  MEMBER 1808 "), ["Add an", "Searched —"])
        self.assertEqual(self.messages(text="loaded"), ["Loaded 'data/Supermarket_dataset_PAI.csv':"])
        self.assertEqual(self.messages(text="zebra"), [])

    def test_filters_combine(self):
        self.assertEqual(self.messages(level="ERROR", start="2015-03-02", text="mlik"), ["'whole mlik'"])

    def test_invalid_filters_refused(self):
        logger = fresh_logger()
        for filters, expected in (({"level": "WARNING"}, "Level must be All, INFO or ERROR"),
                                  ({"start": "2015-03-04", "end": "2015-03-01"}, "is after the end date")):
            message = ""
            try:
                logger.filter_entries([], **filters)
            except LoggerError as error:
                message = str(error)
            self.assertTrue(expected in message, f"Expected '{expected}', got '{message}'")


class TestSummaries(unittest.TestCase):
    """Checks the key figures, per-day and per-area counts and grouped problems."""

    def test_summary(self):
        self.assertEqual(fresh_logger().summary(sample_entries()),
                         {"entries": 7, "actions": 5, "errors": 2, "data_changes": 2,
                          "first": "2015-03-01 09:00:00", "last": "2015-03-04 11:30:00"})

    def test_summary_of_nothing(self):
        self.assertEqual(fresh_logger().summary([]), {"entries": 0, "actions": 0, "errors": 0, "data_changes": 0,
                                                      "first": None, "last": None})

    def test_per_day(self):
        self.assertEqual(fresh_logger().per_day(sample_entries()),
                         [("2015-03-01", 2, 1), ("2015-03-02", 1, 1), ("2015-03-04", 2, 0)])

    def test_per_area_busiest_first_ties_alphabetical(self):
        self.assertEqual(fresh_logger().per_area(sample_entries()),
                         [("Problems", 2), ("Data loading", 1), ("Edits", 1), ("Other", 1), ("SQL queries", 1),
                          ("Search", 1)])

    def test_problems_grouped_with_last_time(self):
        self.assertEqual(fresh_logger().problems(sample_entries()),
                         [("'whole mlik' is not a known item.", 2, "2015-03-02 10:01:00")])

    def test_problems_ties_most_recent_first(self):
        entries = [{"time": "2015-03-01 09:00:00", "level": "ERROR", "message": "older"},
                   {"time": "2015-03-02 09:00:00", "level": "ERROR", "message": "newer"},
                   {"time": "2015-03-03 09:00:00", "level": "INFO", "message": "not a problem"}]
        self.assertEqual([row[0] for row in fresh_logger().problems(entries)], ["newer", "older"])

    def test_no_problems(self):
        self.assertEqual(fresh_logger().problems([]), [])



def error(time: str, message: str = "Bad date.") -> dict:
    """One ERROR entry at a time on 1 Dec 2026, as read_entries() gives it."""
    return {"time": f"2026-12-01 {time}", "date": "2026-12-01", "level": "ERROR", "area": "Problems",
            "message": message}


class TestErrorBursts(unittest.TestCase):
    """Checks the sliding-window bursts against timelines worked by hand (D-73)."""

    def setUp(self):
        self.logger = ActivityLogger(LOG_FOLDER, "unused.log")

    def test_three_errors_within_ten_minutes_make_a_burst(self):
        entries = [error("10:00:00"), error("10:04:00", "Other."), error("10:09:59")]
        self.assertEqual(self.logger.error_bursts(entries), [
            {"start": "2026-12-01 10:00:00", "end": "2026-12-01 10:09:59", "errors": 3, "minutes": 10.0,
             "message": "Bad date.", "areas": ["Problems"]}])

    def test_errors_spread_out_are_not_a_burst(self):
        entries = [error("10:00:00"), error("10:06:00"), error("10:12:00")]  # first and third 12 minutes apart
        self.assertEqual(self.logger.error_bursts(entries), [])

    def test_overlapping_windows_merge_and_info_is_ignored(self):
        entries = [error("10:00:00"), error("10:05:00"), dict(error("10:06:00"), level="INFO"),
                   error("10:09:00"), error("10:14:00"), error("10:18:00")]
        bursts = self.logger.error_bursts(entries)
        self.assertEqual([(row["start"][11:], row["end"][11:], row["errors"]) for row in bursts],
                         [("10:00:00", "10:18:00", 5)])

    def test_separate_bursts_newest_first(self):
        entries = [error(f"10:0{minute}:00") for minute in range(3)] + [error(f"11:0{minute}:00") for minute in range(4)]
        self.assertEqual([(row["start"][11:16], row["errors"]) for row in self.logger.error_bursts(entries)],
                         [("11:00", 4), ("10:00", 3)])

    def test_window_and_count_change_the_answer(self):
        entries = [error("10:00:00"), error("10:06:00"), error("10:12:00")]
        self.assertEqual(len(self.logger.error_bursts(entries, minutes=15)), 1)
        self.assertEqual(len(self.logger.error_bursts(entries, at_least=2)), 1)  # 10:00–10:12 chained in pairs

    def test_most_shown_message(self):
        entries = [error("10:00:00", "A."), error("10:01:00", "B."), error("10:02:00", "B.")]
        self.assertEqual(self.logger.error_bursts(entries)[0]["message"], "B.")

    def test_bad_settings(self):
        for minutes, at_least in ((0, 3), (10, 1), (2.5, 3)):
            message = ""
            try:
                self.logger.error_bursts([], minutes, at_least)
            except LoggerError as error_raised:
                message = str(error_raised)
            self.assertTrue("at least 2 errors" in message)

if __name__ == "__main__":
    unittest.main()
