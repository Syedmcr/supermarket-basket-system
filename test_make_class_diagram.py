"""Unit tests for the class-diagram generator. Run from the project folder: python -m unittest test_make_class_diagram -v"""

import os
import unittest

import make_class_diagram as diagram

CLASSES = diagram.collect_classes(diagram.project_modules())


class TestCollecting(unittest.TestCase):
    """Checks that the classes and their links match the code."""

    def test_modules_leave_out_tests_and_evidence_scripts(self):
        modules = diagram.project_modules()
        self.assertTrue("basket_system" in modules and "app" in modules)
        self.assertTrue(all(not name.startswith(("test_", "make_")) for name in modules))

    def test_every_class_in_the_code_is_found(self):
        written = []
        for module in diagram.project_modules():
            with open(module + ".py", encoding="utf-8") as file:
                written += [line[6:].split("(")[0].split(":")[0] for line in file if line.startswith("class ")]
        self.assertEqual(sorted(written), sorted(CLASSES))
        self.assertTrue(all(name.endswith("Error") for name, info in CLASSES.items() if info["error"]))

    def test_composition_of_the_system(self):
        self.assertEqual(CLASSES["BasketSystem"]["creates"],
                         ["ActivityLogger", "BasketAnalytics", "BasketRepository", "DataCleaner", "DataLoader",
                          "DatabaseManager", "QueryLibrary", "ReportExporter", "Settings", "VisualisationService"])
        self.assertEqual(CLASSES["BasketDateTree"]["creates"], ["DateNode"])

    def test_every_page_inherits_page(self):
        pages = [name for name, info in CLASSES.items() if info["bases"] == ["Page"]]
        page_modules = [name for name in os.listdir(".") if name.startswith("page_") and name.endswith(".py")]
        self.assertEqual(len(pages), len(page_modules))  # one page class per page_*.py module
        self.assertTrue("Page" not in CLASSES["Dashboard"]["creates"])  # st.Page(…) is Streamlit's, not ours

    def test_given_from_init_type_hints(self):
        self.assertEqual(CLASSES["Page"]["given"], ["BasketSystem"])
        self.assertEqual(CLASSES["BasketRepository"]["given"], ["DatabaseManager"])

    def test_methods_are_the_class_own(self):
        self.assertTrue("range_search" in CLASSES["BasketDateTree"]["methods"])
        self.assertTrue("show_guide" not in CLASSES["MembersPage"]["methods"])  # inherited from Page

    def test_creates_ignores_attribute_calls_and_longer_names(self):
        self.assertTrue(diagram.creates("x = Page(system)", "Page"))
        self.assertFalse(diagram.creates("st.Page(draw)", "Page"))
        self.assertFalse(diagram.creates("MembersPage(system)", "Page"))


class TestOutput(unittest.TestCase):
    """Checks the Mermaid text, the panels, the rows and the picture."""

    def test_mermaid_text(self):
        text = diagram.mermaid(CLASSES)
        self.assertTrue(text.startswith("classDiagram\n"))
        self.assertTrue("    Page <|-- MembersPage\n" in text)
        self.assertTrue("    BasketSystem *-- BasketAnalytics : creates\n" in text)
        self.assertTrue("    Page o-- BasketSystem : is given\n" in text)
        self.assertTrue("class SettingsError" not in text and "SettingsError" in text)  # only in the note

    def test_panels_cover_every_class(self):
        (_, dashboard), (_, system) = diagram.panels(CLASSES)
        shown = set(name for name, info in CLASSES.items() if not info["error"])
        self.assertEqual(set(dashboard) | set(system), shown)
        self.assertTrue("MembersPage" in dashboard and "MembersPage" not in system)
        self.assertTrue("BasketSystem" in dashboard and "BasketSystem" in system)

    def test_rows_put_creators_above(self):
        (_, _), (_, system) = diagram.panels(CLASSES)
        rows = diagram.layers(CLASSES, system)
        self.assertTrue(rows["BasketSystem"] < rows["BasketAnalytics"] < rows["CoOccurrenceGraph"] < rows["RankingHeap"])
        place = diagram.positions(CLASSES, system)
        self.assertTrue(all(0 < x < 1 for x, _ in place.values()))

    def test_picture_is_written(self):
        os.makedirs("test_data", exist_ok=True)
        path = "test_data/class_diagram.png"
        diagram.draw(CLASSES, path)
        self.assertTrue(os.path.getsize(path) > 10000)
        os.remove(path)


if __name__ == "__main__":
    unittest.main()
