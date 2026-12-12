"""Reads the system's configuration file, settings.txt (brief extension "use a configuration file"; D-64).

The file holds one setting per line as `name = value`; blank lines and lines starting with # are ignored. It is read
with the taught open() and string methods, so no configuration library is needed. Every value is checked, and a
mistake is reported with its line number, so a typing error in the file cannot silently change how the system works.
"""

import os

from basket_errors import BasketSystemError


class SettingsError(BasketSystemError):
    """Raised when the settings file has a line that cannot be understood or a value that is not allowed."""


class Settings:
    """The settings in use: the defaults below, replaced by any value given in the settings file."""

    # name: (default value, kind, what it controls). Kinds: "text" (any text) or "number" (a whole number of 1 or more).
    DEFAULTS = {
        "database_path": ("output/basket.db", "text", "The SQLite database file the dashboard opens."),
        "output_folder": ("output", "text", "Where exports, charts, uploads and the activity log are saved."),
        "dataset_path": ("data/Supermarket_dataset_PAI.csv", "text", "The CSV file the Load data page offers first."),
        "min_shared_baskets": (20, "number", "The fewest baskets two items must share before a link counts for "
                                             "lift and suggestions (smaller numbers let chance pairs through)."),
        "rows_per_page": (25, "number", "How many rows View records shows on each page at first."),
    }

    def __init__(self, path: str | None = None):
        """Starts from the defaults and reads the file at `path` if it exists. With no path, or no file at that
        path, the defaults are used and `from_file` is False, so the system still runs."""
        self.path = path
        self.values = {name: default for name, (default, _, _) in self.DEFAULTS.items()}
        self.from_file = path is not None and os.path.exists(path)
        self.changed: list[str] = []  # names whose value came from the file
        if self.from_file:
            with open(path, encoding="utf-8") as file:
                lines = file.readlines()
            for number, line in enumerate(lines, start=1):
                self.read_line(line, number)

    def read_line(self, line: str, number: int) -> None:
        """Reads one line of the file: skips blanks and # notes, otherwise checks and stores `name = value`."""
        text = line.strip()
        if text == "" or text.startswith("#"):
            return
        if "=" not in text:
            raise SettingsError(f"Line {number} of the settings file should look like 'name = value' (got '{text}').")
        name, value = text.split("=", 1)
        name, value = name.strip(), value.strip()
        if name not in self.DEFAULTS:
            raise SettingsError(f"Line {number} of the settings file names an unknown setting '{name}'. "
                                f"Known settings: {', '.join(self.DEFAULTS)}.")
        if name in self.changed:
            raise SettingsError(f"Line {number} of the settings file sets '{name}' a second time.")
        self.values[name] = self.checked(name, value, number)
        self.changed.append(name)

    def checked(self, name: str, value: str, number: int):
        """Returns the value in the right form for its kind, or raises SettingsError saying what is wrong."""
        if value == "":
            raise SettingsError(f"Line {number} of the settings file gives no value for '{name}'.")
        if self.DEFAULTS[name][1] == "number":
            if not value.isdigit() or int(value) < 1:
                raise SettingsError(f"Line {number} of the settings file: '{name}' must be a whole number of 1 or "
                                    f"more (got '{value}').")
            return int(value)
        return value

    def get(self, name: str):
        """Returns the value of one setting."""
        if name not in self.values:
            raise SettingsError(f"There is no setting called '{name}'.")
        return self.values[name]

    def rows(self) -> list[dict]:
        """One row per setting for display: its name, value, whether it came from the file, and what it controls."""
        return [{"Setting": name, "Value": self.values[name],
                 "From": "settings file" if name in self.changed else "default", "What it controls": about}
                for name, (_, _, about) in self.DEFAULTS.items()]
