"""Records what users do and what goes wrong in a plain-text log file, and reads it back for review (extension
feature in requirement R-7). The log is append-only: nothing in the program edits or deletes entries, so it can be
trusted as an audit trail."""

import os
from collections import deque
from datetime import datetime

from basket_errors import BasketSystemError


class LoggerError(BasketSystemError):
    """Raised when the activity log is asked for something invalid, with a message the user can act on."""


class ActivityLogger:
    """Appends one timestamped line per user action or error, e.g.
    '2026-12-01 18:05:12 | INFO | Searched by member 1808 (17 records)', and reads the lines back as entries."""

    TIMESTAMP_FORMAT = "%Y-%m-%d %H:%M:%S"
    LEVELS = ("INFO", "ERROR")
    # Every action message the program writes starts with fixed wording, so its opening words tell which part of the
    # dashboard it came from. Checked in order; anything else is "Other". Errors always belong to "Problems".
    AREAS = (("Loaded", "Data loading"), ("Uploaded", "Data loading"), ("Checked", "Data checks"),
             ("Add an item", "Edits"), ("Change a quantity", "Edits"), ("Delete an item", "Edits"),
             ("Viewed overview", "Overview"), ("Viewed baskets", "View records"), ("Viewed items", "View records"),
             ("Searched", "Search"), ("Viewed statistics", "Statistics"), ("Viewed chart", "Charts"),
             ("Explored item", "Item relationships"), ("Ran ", "SQL queries"), ("Exported", "Exports"))
    DATA_CHANGE_AREAS = ("Data loading", "Edits")

    def __init__(self, log_folder: str, file_name: str = "activity.log"):
        """Remembers where the log file goes; the folder is created when the first entry is written."""
        self.log_folder = log_folder
        self.log_path = os.path.join(log_folder, file_name)

    def log_action(self, message: str) -> None:
        """Records something the user did."""
        self.write_entry("INFO", message)

    def log_error(self, message: str) -> None:
        """Records an error the user was shown."""
        self.write_entry("ERROR", message)

    def write_entry(self, level: str, message: str) -> None:
        """Appends one line; line breaks inside the message are replaced so every entry stays on one line."""
        os.makedirs(self.log_folder, exist_ok=True)
        one_line = " ".join(message.split())
        with open(self.log_path, "a", encoding="utf-8") as file:
            file.write(f"{datetime.now().strftime(self.TIMESTAMP_FORMAT)} | {level} | {one_line}\n")

    def area_of(self, level: str, message: str) -> str:
        """Returns the part of the dashboard an entry came from."""
        if level == "ERROR":
            return "Problems"
        for opening, area in self.AREAS:
            if message.startswith(opening):
                return area
        return "Other"

    def read_entries(self) -> tuple[list[dict], int]:
        """Reads the whole log, oldest first, as entries with 'time', 'date', 'level', 'area' and 'message'.
        Returns (entries, number of unreadable lines skipped); a missing log file gives ([], 0)."""
        if not os.path.exists(self.log_path):
            return [], 0
        entries, unreadable = [], 0
        with open(self.log_path, "r", encoding="utf-8") as file:
            for line in file:
                parts = line.rstrip("\n").split(" | ", 2)
                try:
                    datetime.strptime(parts[0], self.TIMESTAMP_FORMAT)
                except ValueError:
                    unreadable = unreadable + 1
                    continue
                if len(parts) < 3 or parts[1] not in self.LEVELS:
                    unreadable = unreadable + 1
                    continue
                entries.append({"time": parts[0], "date": parts[0][:10], "level": parts[1],
                                "area": self.area_of(parts[1], parts[2]), "message": parts[2]})
        return entries, unreadable

    def filter_entries(self, entries: list[dict], level: str = "All", areas: list[str] | None = None,
                       start: str | None = None, end: str | None = None, text: str = "",
                       newest_first: bool = True) -> list[dict]:
        """Keeps the entries matching every filter given: level ('All', 'INFO' or 'ERROR'), any of the areas,
        a YYYY-MM-DD date range including both end days, and text found anywhere in the message (any case)."""
        if level != "All" and level not in self.LEVELS:
            raise LoggerError(f"Level must be All, INFO or ERROR (got '{level}').")
        if start is not None and end is not None and start > end:
            raise LoggerError(f"The start date {start} is after the end date {end}.")
        text = text.strip().lower()
        kept = [entry for entry in entries
                if (level == "All" or entry["level"] == level)
                and (areas is None or entry["area"] in areas)
                and (start is None or entry["date"] >= start)
                and (end is None or entry["date"] <= end)
                and text in entry["message"].lower()]
        return list(reversed(kept)) if newest_first else kept

    def summary(self, entries: list[dict]) -> dict:
        """Counts entries, actions, errors and data changes, and gives the first and last entry times."""
        errors = len([entry for entry in entries if entry["level"] == "ERROR"])
        changes = len([entry for entry in entries if entry["area"] in self.DATA_CHANGE_AREAS])
        return {"entries": len(entries), "actions": len(entries) - errors, "errors": errors, "data_changes": changes,
                "first": entries[0]["time"] if entries else None, "last": entries[-1]["time"] if entries else None}

    def per_day(self, entries: list[dict]) -> list[tuple[str, int, int]]:
        """Returns (date, actions, errors) for every day with entries, in date order."""
        days = {}
        for entry in entries:
            if entry["date"] not in days:
                days[entry["date"]] = [0, 0]
            position = 1 if entry["level"] == "ERROR" else 0
            days[entry["date"]][position] = days[entry["date"]][position] + 1
        return [(date, counts[0], counts[1]) for date, counts in sorted(days.items())]

    def per_area(self, entries: list[dict]) -> list[tuple[str, int]]:
        """Returns (area, entries) with the busiest area first (ties alphabetical)."""
        counts = {}
        for entry in entries:
            counts[entry["area"]] = counts.get(entry["area"], 0) + 1
        return sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))

    def problems(self, entries: list[dict]) -> list[tuple[str, int, str]]:
        """Groups identical error messages: (message, times shown, last shown), most frequent first, then the
        most recent."""
        grouped = {}
        for entry in entries:
            if entry["level"] == "ERROR":
                times, _ = grouped.get(entry["message"], (0, ""))
                grouped[entry["message"]] = (times + 1, entry["time"])  # entries are oldest first, so this is the last
        rows = [(message, times, last) for message, (times, last) in grouped.items()]
        rows.sort(key=lambda row: row[2], reverse=True)
        rows.sort(key=lambda row: row[1], reverse=True)  # stable sort: most frequent first, ties most recent first
        return rows

    def error_bursts(self, entries: list[dict], minutes: int = 10, at_least: int = 3) -> list[dict]:
        """Finds bursts: stretches where at least `at_least` errors were shown within `minutes` of each other
        (D-73). A sliding window over the errors in time order, kept in a deque (queue): each new error joins the
        back, errors more than `minutes` older leave the front, and whenever the window holds enough errors they
        form a burst; bursts that overlap are merged. Every error joins and leaves once, so O(E) for E errors.
        Returns, newest first: start, end, errors in it, minutes it lasted, its most shown message and its areas."""
        if not isinstance(minutes, int) or minutes < 1 or not isinstance(at_least, int) or at_least < 2:
            raise LoggerError("A burst needs a window of 1 or more minutes and at least 2 errors.")
        errors = [entry for entry in entries if entry["level"] == "ERROR"]
        window: deque = deque()
        bursts: list[dict] = []
        for index, entry in enumerate(errors):
            moment = datetime.strptime(entry["time"], self.TIMESTAMP_FORMAT)
            window.append((moment, index))
            while (moment - window[0][0]).total_seconds() > minutes * 60:
                window.popleft()
            if len(window) < at_least:
                continue
            if len(bursts) > 0 and window[0][0] <= bursts[-1]["last"]:
                bursts[-1]["last"] = moment  # overlaps the previous burst: extend it
            else:
                bursts.append({"first": window[0][0], "last": moment, "members": set()})
            bursts[-1]["members"].update(position for _, position in window)
        rows = []
        for burst in bursts:
            members = [errors[position] for position in sorted(burst["members"])]
            counts: dict[str, int] = {}
            for member in members:
                counts[member["message"]] = counts.get(member["message"], 0) + 1
            common = max(counts.items(), key=lambda pair: (pair[1], pair[0]))[0]
            rows.append({"start": members[0]["time"], "end": members[-1]["time"], "errors": len(members),
                         "minutes": round((burst["last"] - burst["first"]).total_seconds() / 60, 1),
                         "message": common, "areas": sorted(set(member["area"] for member in members))})
        rows.reverse()
        return rows
