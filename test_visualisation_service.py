"""Unit tests for VisualisationService. Run from the project folder: python -m unittest test_visualisation_service -v"""

import os
import unittest

import matplotlib.pyplot as plt
from matplotlib.colors import to_hex

from co_occurrence_graph import CoOccurrenceGraph
from visualisation_service import VisualisationError, VisualisationService

CHARTS = VisualisationService()


def small_graph() -> CoOccurrenceGraph:
    """milk-bread in 3 baskets, milk-eggs in 1, butter on its own."""
    graph = CoOccurrenceGraph()
    for basket in (["milk", "bread"], ["milk", "bread"], ["milk", "bread", "eggs"], ["butter"]):
        graph.add_basket(basket)
    return graph


def graph_of_known_lift() -> CoOccurrenceGraph:
    """5 baskets: a+b together in 2 (lift 10/9), a+c in 1 (lift 5/3), b alone, d alone."""
    graph = CoOccurrenceGraph()
    for basket in (["a", "b"], ["a", "b"], ["a", "c"], ["b"], ["d"]):
        graph.add_basket(basket)
    return graph


class VisualisationTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises VisualisationError."""

    def assert_nothing_to_chart(self, action):
        """Calls action() and asserts it raises VisualisationError with the 'nothing to chart' message."""
        message = ""
        try:
            action()
        except VisualisationError as error:
            message = str(error)
        self.assertTrue("nothing to chart" in message, f"Expected a 'nothing to chart' error, got '{message}'")


class TestCharts(VisualisationTestCase):
    """Checks that each chart draws one mark per data row with the right title and order."""

    def test_top_items_chart_has_one_bar_per_item_largest_on_top(self):
        figure = CHARTS.top_items_chart([("whole milk", 2502), ("soda", 1514), ("yogurt", 1334)])
        axes = figure.axes[0]
        self.assertEqual(len(axes.patches), 3)
        self.assertEqual(axes.get_title(), "Most frequently purchased items")
        self.assertEqual([label.get_text() for label in axes.get_yticklabels()], ["yogurt", "soda", "whole milk"])
        plt.close(figure)

    def test_member_activity_chart(self):
        figure = CHARTS.member_activity_chart([(3737, 11, 33), (2271, 11, 31)])
        self.assertEqual(len(figure.axes[0].patches), 2)
        self.assertEqual(figure.axes[0].get_xlabel(), "Baskets (shopping trips)")
        plt.close(figure)

    def test_activity_chart_has_one_point_per_row(self):
        rows = [("2014-01", 665), ("2014-02", 620), ("2014-03", 640)]
        figure = CHARTS.activity_chart(rows)
        self.assertEqual(list(figure.axes[0].lines[0].get_ydata()), [665, 620, 640])
        plt.close(figure)

    def test_activity_chart_limits_labels_for_long_series(self):
        rows = [(f"day {number}", number) for number in range(728)]
        figure = CHARTS.activity_chart(rows, "Baskets per day")
        self.assertEqual(len(figure.axes[0].lines[0].get_ydata()), 728)
        self.assertTrue(len(figure.axes[0].get_xticks()) <= 25)
        plt.close(figure)

    def test_year_comparison_chart_has_two_labelled_lines(self):
        rows = [("Jan", 665, 622), ("Feb", 623, 546), ("Mar", 608, 573)]
        figure = CHARTS.year_comparison_chart(rows, 2014, 2015)
        lines = figure.axes[0].lines
        self.assertEqual([list(line.get_ydata()) for line in lines], [[665, 623, 608], [622, 546, 573]])
        self.assertEqual([text.get_text() for text in figure.axes[0].get_legend().get_texts()], ["2014", "2015"])
        plt.close(figure)

    def test_item_trend_chart_has_one_line_per_item(self):
        rows = [{"Month": "2015-01", "whole milk": 80, "yogurt": 40}, {"Month": "2015-02", "whole milk": 95, "yogurt": 38}]
        figure = CHARTS.item_trend_chart(rows)
        self.assertEqual([list(line.get_ydata()) for line in figure.axes[0].lines], [[80, 95], [40, 38]])
        self.assertEqual([text.get_text() for text in figure.axes[0].get_legend().get_texts()], ["whole milk", "yogurt"])
        plt.close(figure)

    def test_weekday_chart(self):
        rows = [("Mon", 3), ("Tue", 5), ("Wed", 0), ("Thu", 2), ("Fri", 1), ("Sat", 4), ("Sun", 6)]
        figure = CHARTS.weekday_chart(rows)
        axes = figure.axes[0]
        self.assertEqual([bar.get_height() for bar in axes.patches], [3, 5, 0, 2, 1, 4, 6])
        self.assertEqual([label.get_text() for label in axes.get_xticklabels()], ["Mon", "Tue", "Wed", "Thu", "Fri",
                                                                                  "Sat", "Sun"])
        plt.close(figure)

    def test_activity_chart_y_label_for_item_trend(self):
        figure = CHARTS.activity_chart([("2015-01", 80), ("2015-02", 95)], "Whole milk per month", "Units")
        self.assertEqual((figure.axes[0].get_title(), figure.axes[0].get_ylabel()), ("Whole milk per month", "Units"))
        plt.close(figure)

    def test_basket_size_chart(self):
        figure = CHARTS.basket_size_chart({1: 205, 2: 10012, 3: 2727})
        heights = [bar.get_height() for bar in figure.axes[0].patches]
        self.assertEqual(heights, [205, 10012, 2727])
        plt.close(figure)

    def test_co_occurrence_chart_shows_item_neighbours_and_weights(self):
        figure = CHARTS.co_occurrence_chart(small_graph(), "milk", 5)
        labels = sorted([text.get_text() for text in figure.axes[0].texts])
        self.assertEqual(labels, ["1", "3", "bread", "eggs", "milk"])  # node names plus baskets-together labels
        plt.close(figure)

    def test_co_occurrence_chart_respects_k(self):
        figure = CHARTS.co_occurrence_chart(small_graph(), "milk", 1)
        self.assertEqual(sorted([text.get_text() for text in figure.axes[0].texts]), ["3", "bread", "milk"])
        plt.close(figure)

    def test_group_chart_shows_group_and_only_strong_links(self):
        graph = small_graph()  # milk-bread 3 baskets, milk-eggs 1, bread-eggs 1
        figure = CHARTS.group_chart(graph, "milk", ["bread", "eggs"], 2)
        labels = sorted([text.get_text() for text in figure.axes[0].texts])
        self.assertEqual(labels, ["bread", "eggs", "milk"])
        edges = [collection for collection in figure.axes[0].collections if len(collection.get_paths()) > 0]
        self.assertEqual(len(edges[0].get_paths()), 1)  # only milk–bread reaches 2 baskets
        plt.close(figure)

    def test_co_occurrence_chart_by_lift_labels_lift_values(self):
        graph = graph_of_known_lift()
        figure = CHARTS.co_occurrence_chart(graph, "a", 5, by_lift=True)
        labels = sorted([text.get_text() for text in figure.axes[0].texts])
        self.assertEqual(labels, ["1.11", "1.67", "a", "b", "c"])  # lifts 10/9 and 5/3, worked by hand
        self.assertEqual(figure.axes[0].get_title(), "A — strongest links (lift)")
        plt.close(figure)

    def test_co_occurrence_chart_respects_minimum_together(self):
        figure = CHARTS.co_occurrence_chart(graph_of_known_lift(), "a", 5, by_lift=True, min_together=2)
        self.assertEqual(sorted([text.get_text() for text in figure.axes[0].texts]), ["1.11", "a", "b"])
        plt.close(figure)

    def test_co_occurrence_chart_with_no_partner_above_minimum_is_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.co_occurrence_chart(graph_of_known_lift(), "a", 5, True, 3))

    def test_one_row_is_enough(self):
        plt.close(CHARTS.top_items_chart([("whole milk", 1)]))
        plt.close(CHARTS.basket_size_chart({2: 1}))



class TestRepeatChart(VisualisationTestCase):
    """Checks the repeat-purchase chart (D-65)."""

    ROWS = [{"item": "milk", "repeat_rate": 50.0, "expected_rate": 63.5},
            {"item": "bread", "repeat_rate": 0.0, "expected_rate": 45.2}]

    def test_two_bars_per_item_with_first_row_at_the_top(self):
        figure = CHARTS.repeat_chart(self.ROWS)
        axes = figure.axes[0]
        self.assertEqual(len(axes.patches), 4)
        self.assertEqual([label.get_text() for label in axes.get_yticklabels()], ["bread", "milk"])
        self.assertEqual([text.get_text() for text in axes.get_legend().get_texts()],
                         ["Bought again (%)", "Expected by chance (%)"])
        plt.close(figure)

    def test_empty_rows_are_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.repeat_chart([]))


class TestSegmentChart(VisualisationTestCase):
    """Checks the member segment chart (D-68)."""

    ROWS = [{"segment": "Regulars", "members": 719, "share": 18.4}, {"segment": "Lapsed", "members": 415, "share": 10.6}]

    def test_one_coloured_bar_per_segment_with_its_share(self):
        figure = CHARTS.segment_chart(self.ROWS)
        axes = figure.axes[0]
        self.assertEqual([label.get_text() for label in axes.get_yticklabels()], ["Lapsed", "Regulars"])
        self.assertEqual([to_hex(bar.get_facecolor()).upper() for bar in axes.patches], ["#FF7A59", "#C6F24E"])
        self.assertEqual([text.get_text() for text in axes.texts], ["10.6%", "18.4%"])
        plt.close(figure)

    def test_empty_rows_are_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.segment_chart([]))


class TestScaleChart(VisualisationTestCase):
    """Checks the scale-test chart (D-69)."""

    STAGES = (("load_ms", "Loading", "O(R)"), ("graph_ms", "Graph", "O(Σk²)"))
    RESULTS = [{"records": 100, "load_ms": 1.0, "graph_ms": 0.0}, {"records": 1000, "load_ms": 10.0, "graph_ms": 5.0}]

    def test_one_line_per_stage_on_log_scales(self):
        figure = CHARTS.scale_chart(self.RESULTS, self.STAGES)
        axes = figure.axes[0]
        self.assertEqual([line.get_label() for line in axes.lines], ["Loading", "Graph"])
        self.assertEqual((axes.get_xscale(), axes.get_yscale()), ("log", "log"))
        self.assertEqual(list(axes.lines[1].get_ydata()), [0.001, 5.0])  # a zero time is drawn at 0.001 ms
        plt.close(figure)

    def test_empty_results_are_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.scale_chart([], self.STAGES))


class TestPaperLegends(VisualisationTestCase):
    """Checks a saved bar chart's legend boxes take the printed colours, like its bars (D-83)."""

    def test_legend_box_matches_its_bars(self):
        figure = CHARTS.repeat_chart([{"item": "milk", "repeat_rate": 30.0, "expected_rate": 20.0, "habit": 1.5}])
        CHARTS.paper(figure)
        axes = figure.axes[0]
        legend_box = axes.get_legend().get_patches()[0]
        self.assertEqual(to_hex(legend_box.get_facecolor()), to_hex(axes.patches[0].get_facecolor()))
        self.assertEqual(to_hex(legend_box.get_facecolor()).upper(), CHARTS.PAPER_SWAPS["#C6F24E"])
        plt.close(figure)

class TestLorenzChart(VisualisationTestCase):
    """Checks the Lorenz curve chart (D-76)."""

    def test_equality_line_and_curve_in_percent(self):
        figure = CHARTS.lorenz_chart([(0.0, 0.0), (0.5, 0.2), (1.0, 1.0)], 0.3)
        axes = figure.axes[0]
        self.assertEqual([line.get_label() for line in axes.lines], ["Everyone the same", "Actual (Gini 0.30)"])
        self.assertEqual(list(axes.lines[1].get_ydata()), [0.0, 20.0, 100.0])
        plt.close(figure)

    def test_empty_curve_is_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.lorenz_chart([], 0.0))


class TestLiftHeatmap(VisualisationTestCase):
    """Checks the lift heat map (D-81)."""

    def test_cells_labels_and_centre(self):
        figure = CHARTS.lift_heatmap(["milk", "bread"], [[None, 1.5], [1.5, None]])
        axes = figure.axes[0]
        self.assertEqual([text.get_text() for text in axes.texts], ["1.50", "1.50"])  # no number on the diagonal
        self.assertEqual([label.get_text() for label in axes.get_yticklabels()], ["milk", "bread"])
        self.assertEqual(axes.images[0].norm.vcenter, 1)
        self.assertEqual(len(figure.axes), 2)  # the grid and its colour bar
        plt.close(figure)

    def test_empty_grid_is_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.lift_heatmap([], []))

class TestMidnightColours(unittest.TestCase):
    """Checks that charts are painted onto the dark board of the "Midnight produce" theme (D-62)."""

    def test_bar_chart_has_dark_board_and_light_text(self):
        figure = CHARTS.top_items_chart([("whole milk", 5), ("soda", 3)])
        axes = figure.axes[0]
        self.assertEqual(figure.get_facecolor(), plt.matplotlib.colors.to_rgba(CHARTS.BOARD_COLOUR))
        self.assertEqual(axes.get_facecolor(), plt.matplotlib.colors.to_rgba(CHARTS.BOARD_COLOUR))
        self.assertEqual(axes.title.get_color(), CHARTS.TEXT_COLOUR)
        self.assertEqual(axes.patches[0].get_facecolor(), plt.matplotlib.colors.to_rgba(CHARTS.BAR_COLOUR))
        plt.close(figure)

    def test_legend_is_dark_with_light_text(self):
        figure = CHARTS.year_comparison_chart([("Jan", 1, 2), ("Feb", 3, 4)], 2014, 2015)
        legend = figure.axes[0].get_legend()
        self.assertEqual(legend.get_frame().get_facecolor()[:3], plt.matplotlib.colors.to_rgb(CHARTS.BOARD_COLOUR))
        self.assertEqual([text.get_color() for text in legend.get_texts()], [CHARTS.TEXT_COLOUR] * 2)
        plt.close(figure)

    def test_item_trend_lines_get_different_colours(self):
        figure = CHARTS.item_trend_chart([{"Month": "Jan", "milk": 1, "soda": 2}, {"Month": "Feb", "milk": 3, "soda": 4}])
        self.assertEqual([line.get_color() for line in figure.axes[0].lines], list(CHARTS.ITEM_COLOURS[:2]))
        plt.close(figure)

    def test_network_names_are_dark_on_lime_centre_and_light_elsewhere(self):
        figure = CHARTS.co_occurrence_chart(small_graph(), "milk", 2)
        colours = {text.get_text(): text.get_color() for text in figure.axes[0].texts
                   if text.get_text() in ("milk", "bread", "eggs")}
        self.assertEqual(colours, {"milk": CHARTS.DARK_TEXT_COLOUR, "bread": CHARTS.TEXT_COLOUR,
                                   "eggs": CHARTS.TEXT_COLOUR})
        plt.close(figure)


class TestPaperColours(unittest.TestCase):
    """Checks that saved charts are repainted for paper: white background, dark text, darker lime and sky blue."""

    def rgb(self, colour):
        return tuple(round(part, 3) for part in plt.matplotlib.colors.to_rgb(colour))

    def test_bars_are_white_backed_with_dark_lime(self):
        figure = CHARTS.top_items_chart([("whole milk", 5), ("soda", 3)])
        CHARTS.paper(figure)
        axes = figure.axes[0]
        self.assertEqual(self.rgb(figure.get_facecolor()), self.rgb(CHARTS.PAPER_COLOUR))
        self.assertEqual(axes.title.get_color(), CHARTS.PAPER_TEXT_COLOUR)
        self.assertEqual(self.rgb(axes.patches[0].get_facecolor()), self.rgb("#5E8C00"))
        plt.close(figure)

    def test_lines_and_legend_use_printed_colours(self):
        figure = CHARTS.year_comparison_chart([("Jan", 1, 2), ("Feb", 3, 4)], 2014, 2015)
        CHARTS.paper(figure)
        axes = figure.axes[0]
        self.assertEqual([self.rgb(line.get_color()) for line in axes.lines],
                         [self.rgb(CHARTS.COMPARE_COLOUR), self.rgb("#5E8C00")])  # coral stays, lime darkens
        self.assertEqual([self.rgb(handle.get_color()) for handle in axes.get_legend().get_lines()],
                         [self.rgb(CHARTS.COMPARE_COLOUR), self.rgb("#5E8C00")])
        plt.close(figure)

    def test_network_gets_light_circles_dark_names_and_darker_links(self):
        figure = CHARTS.co_occurrence_chart(small_graph(), "milk", 2)
        CHARTS.paper(figure)
        axes = figure.axes[0]
        circles = [collection for collection in axes.collections if len(collection.get_facecolor()) > 0][0]
        self.assertEqual(sorted(plt.matplotlib.colors.to_hex(colour).upper() for colour in circles.get_facecolor()),
                         sorted([CHARTS.CENTRE_NODE_COLOUR, CHARTS.PAPER_NODE_COLOUR, CHARTS.PAPER_NODE_COLOUR]))
        self.assertEqual({text.get_color() for text in axes.texts}, {CHARTS.PAPER_TEXT_COLOUR})
        links = [collection for collection in axes.collections if len(collection.get_facecolor()) == 0][0]
        self.assertEqual({self.rgb(colour) for colour in links.get_edgecolor()}, {self.rgb("#2A8CC4")})
        plt.close(figure)

    def test_screen_chart_stays_dark_until_saved(self):
        figure = CHARTS.top_items_chart([("whole milk", 5)])
        self.assertEqual(self.rgb(figure.get_facecolor()), self.rgb(CHARTS.BOARD_COLOUR))
        plt.close(figure)


class TestEmptyDataAndSaving(VisualisationTestCase):
    """Checks the 'nothing to chart' message and saving to a file."""

    def test_empty_data_is_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.top_items_chart([]))
        self.assert_nothing_to_chart(lambda: CHARTS.member_activity_chart([]))
        self.assert_nothing_to_chart(lambda: CHARTS.activity_chart([]))
        self.assert_nothing_to_chart(lambda: CHARTS.basket_size_chart({}))
        self.assert_nothing_to_chart(lambda: CHARTS.weekday_chart([]))
        self.assert_nothing_to_chart(lambda: CHARTS.year_comparison_chart([], 2014, 2015))
        self.assert_nothing_to_chart(lambda: CHARTS.item_trend_chart([]))

    def test_empty_group_is_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.group_chart(small_graph(), "milk", [], 2))

    def test_item_with_no_neighbours_is_refused(self):
        self.assert_nothing_to_chart(lambda: CHARTS.co_occurrence_chart(small_graph(), "butter", 5))

    def test_save_writes_a_png_file(self):
        path = "test_data/test_chart.png"
        if os.path.exists(path):
            os.remove(path)
        CHARTS.save(CHARTS.basket_size_chart({1: 5, 2: 9}), path)
        with open(path, "rb") as file:
            self.assertEqual(file.read(8), b"\x89PNG\r\n\x1a\n")
        os.remove(path)


if __name__ == "__main__":
    unittest.main()
