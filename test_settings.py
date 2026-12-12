"""Unit tests for Settings. Run from the project folder: python -m unittest test_settings -v"""

import os
import unittest

from basket_system import BasketSystem
from settings import Settings, SettingsError

FOLDER = "test_data"
PATH = FOLDER + "/test_settings.txt"


def settings_from(text: str) -> Settings:
    """Writes `text` as a settings file and reads it back."""
    os.makedirs(FOLDER, exist_ok=True)
    with open(PATH, "w", encoding="utf-8") as file:
        file.write(text)
    return Settings(PATH)


class SettingsTestCase(unittest.TestCase):
    """Removes the test file after each test and checks error messages."""

    def tearDown(self):
        if os.path.exists(PATH):
            os.remove(PATH)

    def assert_settings_error(self, text: str, expected: str):
        """Reading `text` must raise SettingsError whose message contains `expected`."""
        message = ""
        try:
            settings_from(text)
        except SettingsError as error:
            message = str(error)
        self.assertTrue(expected in message, f"Expected a SettingsError containing '{expected}', got '{message}'")


class TestDefaultsAndValidFiles(SettingsTestCase):
    """Checks the defaults and reading a correct file."""

    def test_no_path_gives_the_defaults(self):
        settings = Settings()
        self.assertFalse(settings.from_file)
        self.assertEqual(settings.get("min_shared_baskets"), 20)
        self.assertEqual(settings.get("database_path"), "output/basket.db")

    def test_missing_file_gives_the_defaults(self):
        settings = Settings(FOLDER + "/no_such_settings.txt")
        self.assertFalse(settings.from_file)
        self.assertEqual(settings.get("rows_per_page"), 25)

    def test_values_in_the_file_replace_defaults(self):
        settings = settings_from("min_shared_baskets = 5\nrows_per_page=50\n")
        self.assertTrue(settings.from_file)
        self.assertEqual(settings.get("min_shared_baskets"), 5)
        self.assertEqual(settings.get("rows_per_page"), 50)
        self.assertEqual(settings.get("output_folder"), "output")  # not in the file: still the default

    def test_numbers_become_whole_numbers_and_text_stays_text(self):
        settings = settings_from("rows_per_page = 30\ndataset_path = data/other file.csv\n")
        self.assertEqual(settings.get("rows_per_page"), 30)
        self.assertEqual(settings.get("dataset_path"), "data/other file.csv")  # spaces inside a value are kept

    def test_notes_blank_lines_and_spaces_are_ignored(self):
        settings = settings_from("# a note\n\n   \n   min_shared_baskets   =   7   \n# another\n")
        self.assertEqual(settings.get("min_shared_baskets"), 7)

    def test_value_may_contain_an_equals_sign(self):
        self.assertEqual(settings_from("dataset_path = data/a=b.csv\n").get("dataset_path"), "data/a=b.csv")

    def test_smallest_allowed_number(self):
        self.assertEqual(settings_from("min_shared_baskets = 1\n").get("min_shared_baskets"), 1)

    def test_rows_say_where_each_value_came_from(self):
        rows = settings_from("rows_per_page = 50\n").rows()
        self.assertEqual([row["Setting"] for row in rows], list(Settings.DEFAULTS))
        sources = {row["Setting"]: row["From"] for row in rows}
        self.assertEqual(sources["rows_per_page"], "settings file")
        self.assertEqual(sources["database_path"], "default")

    def test_project_settings_file_is_valid(self):
        settings = Settings("settings.txt")
        self.assertTrue(settings.from_file)
        self.assertEqual(settings.get("min_shared_baskets"), 20)
        self.assertEqual(settings.get("dataset_path"), "data/Supermarket_dataset_PAI.csv")

    def test_system_keeps_the_settings_or_defaults(self):
        settings = settings_from("min_shared_baskets = 9\n")
        system = BasketSystem(":memory:", "test_data/settings_output", settings)
        self.assertEqual(system.settings.get("min_shared_baskets"), 9)
        system.close()
        system = BasketSystem(":memory:", "test_data/settings_output")
        self.assertEqual(system.settings.get("min_shared_baskets"), 20)
        system.close()


class TestMistakesInTheFile(SettingsTestCase):
    """Checks that every kind of mistake is refused with its line number."""

    def test_line_without_equals(self):
        self.assert_settings_error("# note\nmin_shared_baskets 5\n", "Line 2")

    def test_unknown_setting(self):
        self.assert_settings_error("colour = green\n", "unknown setting 'colour'")

    def test_number_that_is_not_a_number(self):
        self.assert_settings_error("rows_per_page = twenty\n", "whole number of 1 or more")

    def test_zero_and_negative_numbers(self):
        self.assert_settings_error("min_shared_baskets = 0\n", "whole number of 1 or more")
        self.assert_settings_error("min_shared_baskets = -3\n", "whole number of 1 or more")

    def test_decimal_number(self):
        self.assert_settings_error("rows_per_page = 2.5\n", "whole number of 1 or more")

    def test_missing_value(self):
        self.assert_settings_error("database_path =\n", "gives no value for 'database_path'")

    def test_same_setting_twice(self):
        self.assert_settings_error("rows_per_page = 25\nrows_per_page = 50\n", "Line 2")

    def test_asking_for_an_unknown_setting(self):
        message = ""
        try:
            Settings().get("colour")
        except SettingsError as error:
            message = str(error)
        self.assertTrue("no setting called 'colour'" in message)


if __name__ == "__main__":
    unittest.main()
