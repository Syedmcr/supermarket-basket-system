"""Unit tests for Page and its ten child classes. Run from the project folder: python -m unittest test_page -v
What each page draws is checked headlessly with Streamlit's AppTest (see BUILD_LOG); these tests check the class
structure the dashboard relies on."""

import unittest

from basket_analytics import BasketAnalytics
from co_occurrence_graph import CoOccurrenceGraph
from page import Page
from page_activity_log import ActivityLogPage
from page_charts import ChartsPage
from page_edit_baskets import EditBasketsPage
from page_load_data import LoadDataPage
from page_members import MembersPage
from page_overview import SHORTCUTS, OverviewPage
from page_relationships import RelationshipsPage
from page_search import SearchPage
from page_sql import SqlPage
from page_statistics import StatisticsPage
from page_view_records import ViewRecordsPage

PAGE_CLASSES = (OverviewPage, LoadDataPage, ViewRecordsPage, SearchPage, EditBasketsPage, StatisticsPage, MembersPage,
                ChartsPage, RelationshipsPage, SqlPage, ActivityLogPage)


class TestPages(unittest.TestCase):
    """Checks inheritance, overriding and the titles and icons shown in the navigation bar."""

    def test_every_page_is_a_child_of_page(self):
        for page_class in PAGE_CLASSES:
            self.assertTrue(issubclass(page_class, Page), page_class.__name__)

    def test_every_page_overrides_draw(self):
        for page_class in PAGE_CLASSES:
            self.assertTrue(page_class.draw is not Page.draw, page_class.__name__)

    def test_titles_in_navigation_order_and_unique(self):
        titles = [page_class.title for page_class in PAGE_CLASSES]
        self.assertEqual(titles, ["Overview", "Load data", "View records", "Search and filter", "Edit baskets",
                                  "Statistics", "Members", "Charts", "Item relationships", "SQL queries", "Activity log"])
        self.assertEqual(len(set(titles)), len(titles))

    def test_every_page_has_a_material_icon(self):
        for page_class in PAGE_CLASSES:
            self.assertTrue(page_class.icon.startswith(":material/") and page_class.icon.endswith(":"),
                            page_class.__name__)

    def test_every_page_has_a_short_guide(self):
        for page_class in PAGE_CLASSES:
            self.assertTrue(3 <= len(page_class.guide) <= 4, page_class.__name__)
            for step in page_class.guide:
                self.assertTrue(len(step) > 0 and step.endswith("."), f"{page_class.__name__}: {step}")

    def test_parent_has_no_guide(self):
        self.assertEqual(Page.guide, ())

    def test_shortcuts_open_real_pages(self):
        titles = [page_class.title for page_class in PAGE_CLASSES]
        for label, icon, title in SHORTCUTS:
            self.assertIn(title, titles, label)

    def test_parent_draw_must_be_overridden(self):
        message = ""
        try:
            Page(None).draw()
        except NotImplementedError as error:
            message = str(error)
        self.assertEqual(message, "Page must define draw().")

    def test_children_share_the_parent_helpers_and_system(self):
        page = ChartsPage("the system")
        self.assertEqual(page.system, "the system")
        self.assertTrue(page.show_error.__func__ is Page.show_error)  # inherited, not copied


class FakeSystem:
    """Just enough of BasketSystem for the Overview helpers that only need the month names."""
    analytics = BasketAnalytics


class TestOverviewHelpers(unittest.TestCase):
    """Checks the Overview's change text and month labels, including the first and last month and a zero change."""

    def setUp(self):
        self.page = OverviewPage(FakeSystem())

    def test_month_label_first_and_last_month(self):
        self.assertEqual(self.page.month_label("2014-01"), "Jan 2014")
        self.assertEqual(self.page.month_label("2015-12"), "Dec 2015")

    def test_change_whole_numbers(self):
        self.assertEqual(self.page.change({"baskets": 6982}, {"baskets": 7981}, (None, "2014"), "baskets"),
                         "-999 vs 2014")
        self.assertEqual(self.page.change({"baskets": 8000}, {"baskets": 6000}, (None, "2014"), "baskets"),
                         "+2,000 vs 2014")

    def test_change_decimals_and_zero(self):
        self.assertEqual(self.page.change({"average_basket": 2.86}, {"average_basket": 2.26}, (None, "2014"),
                                          "average_basket"), "+0.60 vs 2014")
        self.assertEqual(self.page.change({"members": 5}, {"members": 5}, (None, "2014"), "members"), "+0 vs 2014")

    def test_no_change_without_an_earlier_period(self):
        self.assertIsNone(self.page.change({"baskets": 14963}, None, None, "baskets"))


def chain_graph() -> CoOccurrenceGraph:
    """a-b and b-c are bought together in 3 baskets each, c-d in 1, and e alone (8 baskets)."""
    graph = CoOccurrenceGraph()
    for basket in (["a", "b"], ["a", "b"], ["a", "b"], ["b", "c"], ["b", "c"], ["b", "c"], ["c", "d"], ["e"]):
        graph.add_basket(basket)
    return graph


class TestBasketBuilderRows(unittest.TestCase):
    """Checks the Basket builder's table rows against lifts worked out by hand on chain_graph():
    a-b lift = (3/3) / (6/8) = 1.33; c-d lift = (1/4) / (1/8) = 2.0; c-b lift = (3/4) / (6/8) = 1.0 (not above 1)."""

    def setUp(self):
        self.graph = chain_graph()
        self.page = RelationshipsPage(None)

    def rows(self, basket, k=5, minimum=1):
        return self.page.suggestion_rows(self.graph, self.graph.suggest_for(basket, k, minimum), len(basket))

    def test_one_item_basket(self):
        self.assertEqual(self.rows(["a"]), [{"Suggest": "b", "Because of": "a", "Bought together": 3, "Lift": 1.33,
                                             "Linked to": "1 of your 1 item"}])

    def test_two_item_basket_ranked_by_lift(self):
        rows = self.rows(["a", "c"])
        self.assertEqual([row["Suggest"] for row in rows], ["d", "b"])
        self.assertEqual(rows[0], {"Suggest": "d", "Because of": "c", "Bought together": 1, "Lift": 2.0,
                                   "Linked to": "1 of your 2 items"})

    def test_k_of_one_keeps_only_the_best(self):
        self.assertEqual([row["Suggest"] for row in self.rows(["a", "c"], k=1)], ["d"])

    def test_minimum_shared_baskets_removes_weak_links(self):
        self.assertEqual([row["Suggest"] for row in self.rows(["a", "c"], minimum=2)], ["b"])

    def test_item_with_no_links_and_whole_basket_give_no_rows(self):
        self.assertEqual(self.rows(["e"]), [])
        self.assertEqual(self.rows(["a", "b", "c", "d", "e"]), [])

    def test_empty_suggestions_give_empty_table(self):
        self.assertEqual(self.page.suggestion_rows(self.graph, [], 0), [])


class TestBentoTiles(unittest.TestCase):
    """Checks that every coloured tile on the Overview has a style in bento.css (D-62), so renaming a tile's key
    cannot silently lose its colour."""

    def test_every_tile_key_has_a_style(self):
        with open("page_overview.py", encoding="utf-8") as file:
            source = file.read()
        with open("bento.css", encoding="utf-8") as file:
            styles = file.read()
        keys = [part.split('"')[0] for part in source.split('key="tile_')[1:]]
        self.assertEqual(len(keys), 3)
        for key in keys:
            prefix = "tile_" + key.split("_")[0]
            self.assertIn(f'[class*="st-key-{prefix}"]', styles, key)

    def test_styles_only_colour_tiles_and_primary_buttons(self):
        with open("bento.css", encoding="utf-8") as file:
            rules = [line for line in file if line.rstrip().endswith("{") or line.rstrip().endswith(",")]
        self.assertTrue(len(rules) >= 3)
        outside = [rule for rule in rules if "st-key-tile_" not in rule]
        self.assertEqual(outside, ['button[data-testid="stBaseButton-primary"] {\n'])  # dark text on lime buttons


if __name__ == "__main__":
    unittest.main()
