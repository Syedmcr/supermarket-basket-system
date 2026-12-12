"""Unit tests for CoOccurrenceGraph. Run from the project folder: python -m unittest test_co_occurrence_graph -v"""

import unittest

from co_occurrence_graph import CoOccurrenceGraph, GraphError
from data_cleaner import DataCleaner
from data_loader import DataLoader

REAL_GRAPH = CoOccurrenceGraph()
REAL_GRAPH.add_records(DataCleaner().clean(DataLoader("data/Supermarket_dataset_PAI.csv").load()))


def graph_of(*baskets: list[str]) -> CoOccurrenceGraph:
    """Builds a graph from hand-written baskets."""
    graph = CoOccurrenceGraph()
    for basket in baskets:
        graph.add_basket(basket)
    return graph


def chain_graph() -> CoOccurrenceGraph:
    """a-b and b-c are strong (3 baskets each), c-d is weak (1 basket), e is on its own."""
    return graph_of(["a", "b"], ["a", "b"], ["a", "b"], ["b", "c"], ["b", "c"], ["b", "c"], ["c", "d"], ["e"])


class GraphTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises GraphError with the expected message."""

    def assert_graph_error(self, action, expected_text: str):
        """Calls action() and asserts it raises GraphError whose message contains expected_text."""
        message = ""
        try:
            action()
        except GraphError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestBuildingTheGraph(GraphTestCase):
    """Checks how baskets become nodes and weighted links."""

    def test_exact_adjacency_for_three_baskets(self):
        graph = graph_of(["milk", "bread"], ["milk", "bread", "eggs"], ["eggs"])
        self.assertEqual(graph.adjacency, {"bread": {"milk": 2, "eggs": 1},
                                           "milk": {"bread": 2, "eggs": 1},
                                           "eggs": {"bread": 1, "milk": 1}})

    def test_links_are_stored_both_ways_with_equal_weight(self):
        for item, neighbours in REAL_GRAPH.adjacency.items():
            for neighbour, weight in neighbours.items():
                self.assertEqual(REAL_GRAPH.adjacency[neighbour][item], weight)

    def test_item_bought_alone_is_a_node_without_links(self):
        self.assertEqual(graph_of(["eggs"]).adjacency, {"eggs": {}})

    def test_repeated_item_in_one_basket_counts_once(self):
        self.assertEqual(graph_of(["milk", "milk", "bread"]).adjacency, {"bread": {"milk": 1}, "milk": {"bread": 1}})

    def test_empty_graph(self):
        self.assertEqual(CoOccurrenceGraph().summary(), {"items": 0, "links": 0})

    def test_add_records_groups_by_basket(self):
        records = [{"basket_id": "1_2015-01-01", "item": "milk"}, {"basket_id": "1_2015-01-01", "item": "bread"},
                   {"basket_id": "2_2015-01-01", "item": "milk"}]
        graph = CoOccurrenceGraph()
        graph.add_records(records)
        self.assertEqual(graph.adjacency, {"bread": {"milk": 1}, "milk": {"bread": 1}})


class TestNeighbourRanking(GraphTestCase):
    """Checks also_bought, top_pairs and most_connected."""

    def test_also_bought_k_one(self):
        self.assertEqual(chain_graph().also_bought("b", 1), [("a", 3)])

    def test_also_bought_k_larger_than_neighbours_returns_all(self):
        self.assertEqual(chain_graph().also_bought("c", 10), [("b", 3), ("d", 1)])

    def test_ties_are_broken_alphabetically(self):
        self.assertEqual(chain_graph().also_bought("b", 2), [("a", 3), ("c", 3)])

    def test_isolated_item_has_no_neighbours(self):
        self.assertEqual(chain_graph().also_bought("e", 5), [])

    def test_top_pairs_lists_each_pair_once(self):
        self.assertEqual(chain_graph().top_pairs(10), [("a", "b", 3), ("b", "c", 3), ("c", "d", 1)])

    def test_most_connected(self):
        self.assertEqual(chain_graph().most_connected(2), [("b", 2), ("c", 2)])


class TestBreadthFirstSearch(GraphTestCase):
    """Checks related_items, the BFS over strong links."""

    def test_follows_strong_links_only(self):
        self.assertEqual(chain_graph().related_items("a", 2), ["b", "c"])

    def test_min_weight_equal_to_a_link_still_follows_it(self):
        self.assertEqual(chain_graph().related_items("a", 3), ["b", "c"])

    def test_min_weight_one_reaches_every_connected_item(self):
        self.assertEqual(chain_graph().related_items("a", 1), ["b", "c", "d"])

    def test_min_weight_above_every_link_gives_nothing(self):
        self.assertEqual(chain_graph().related_items("a", 4), [])

    def test_isolated_item_gives_nothing(self):
        self.assertEqual(chain_graph().related_items("e", 1), [])

    def test_breadth_first_order(self):
        # From "h": x and y are 1 step away; z (via x) and w (via y) are 2 steps away. Breadth-first explores
        # x's neighbours before y's, giving x, y, z, w. A depth-first stack would give x, y, w, z.
        graph = graph_of(["h", "x"], ["h", "x"], ["h", "y"], ["x", "z"], ["y", "w"])
        self.assertEqual(graph.related_items("h", 1), ["x", "y", "z", "w"])


class TestGraphErrors(GraphTestCase):
    """Checks plain-English errors for invalid queries."""

    def test_unknown_item(self):
        self.assert_graph_error(lambda: chain_graph().also_bought("zebra", 3), "'zebra' is not in the graph")
        self.assert_graph_error(lambda: chain_graph().related_items("zebra", 3), "'zebra' is not in the graph")

    def test_k_zero_refused(self):
        self.assert_graph_error(lambda: chain_graph().also_bought("a", 0), "must be 1 or more")
        self.assert_graph_error(lambda: chain_graph().top_pairs(0), "must be 1 or more")
        self.assert_graph_error(lambda: chain_graph().most_connected(0), "must be 1 or more")

    def test_min_weight_zero_refused(self):
        self.assert_graph_error(lambda: chain_graph().related_items("a", 0), "must be 1 or more")


def worked_example() -> CoOccurrenceGraph:
    """5 baskets: a is in 3, b in 3, c in 1, d in 1; a+b together in 2, a+c in 1, d always alone.
    Worked by hand: a→b support 2/5, confidence 2/3, lift (2/3)/(3/5) = 10/9; a→c lift (1/3)/(1/5) = 5/3."""
    return graph_of(["a", "b"], ["a", "b"], ["a", "c"], ["b"], ["d"])


class TestAssociationMeasures(GraphTestCase):
    """Checks support, confidence and lift against values worked out by hand."""

    def test_counts_baskets_per_item_and_in_total(self):
        graph = worked_example()
        self.assertEqual((graph.basket_total, graph.item_baskets), (5, {"a": 3, "b": 3, "c": 1, "d": 1}))

    def test_empty_basket_is_not_counted(self):
        graph = graph_of([], ["a"])
        self.assertEqual(graph.basket_total, 1)

    def test_association_worked_example(self):
        rule = worked_example().association("a", "b")
        self.assertEqual((rule["together"], rule["support"], rule["confidence"]), (2, 2 / 5, 2 / 3))
        self.assertTrue(abs(rule["lift"] - 10 / 9) < 1e-12)

    def test_confidence_depends_on_direction_but_lift_does_not(self):
        graph = worked_example()
        a_to_c, c_to_a = graph.association("a", "c"), graph.association("c", "a")
        self.assertEqual((a_to_c["confidence"], c_to_a["confidence"]), (1 / 3, 1.0))
        self.assertTrue(abs(a_to_c["lift"] - 5 / 3) < 1e-12 and abs(c_to_a["lift"] - 5 / 3) < 1e-12)

    def test_pair_never_bought_together_has_lift_zero(self):
        rule = worked_example().association("a", "d")
        self.assertEqual((rule["together"], rule["support"], rule["confidence"], rule["lift"]), (0, 0.0, 0.0, 0.0))

    def test_item_in_every_basket_has_lift_one(self):
        graph = graph_of(["x", "y"], ["x"], ["x", "z"])
        self.assertEqual(graph.association("y", "x")["lift"], 1.0)

    def test_also_bought_rules_sorted_by_together_or_lift(self):
        graph = worked_example()
        self.assertEqual([r["item"] for r in graph.also_bought_rules("a", 5)], ["b", "c"])
        self.assertEqual([r["item"] for r in graph.also_bought_rules("a", 5, "lift")], ["c", "b"])

    def test_minimum_together_filter(self):
        graph = worked_example()
        self.assertEqual([r["item"] for r in graph.also_bought_rules("a", 5, "lift", min_together=2)], ["b"])
        self.assertEqual(graph.also_bought_rules("a", 5, "lift", min_together=3), [])

    def test_strongest_pairs_each_once(self):
        pairs = worked_example().strongest_pairs(10)
        self.assertEqual([(p["first"], p["second"], p["together"]) for p in pairs], [("a", "b", 2), ("a", "c", 1)])
        self.assertEqual([(p["first"], p["second"]) for p in worked_example().strongest_pairs(10, "lift")],
                         [("a", "c"), ("a", "b")])

    def test_strongest_pairs_minimum_together_filter(self):
        pairs = worked_example().strongest_pairs(10, "lift", min_together=2)
        self.assertEqual([(p["first"], p["second"]) for p in pairs], [("a", "b")])

    def test_density(self):
        self.assertEqual(worked_example().density(), 2 / 6)  # 2 links out of 4×3/2 = 6 possible
        self.assertEqual(graph_of(["a"]).density(), 0.0)
        self.assertEqual(CoOccurrenceGraph().density(), 0.0)

    def test_invalid_rule_queries(self):
        graph = worked_example()
        self.assert_graph_error(lambda: graph.also_bought_rules("a", 5, "price"), "Sort by 'together' or 'lift'")
        self.assert_graph_error(lambda: graph.also_bought_rules("a", 5, min_together=0), "must be 1 or more")
        self.assert_graph_error(lambda: graph.association("a", "zebra"), "'zebra' is not in the graph")
        self.assert_graph_error(lambda: graph.strongest_pairs(0), "must be 1 or more")


class TestRealDataset(GraphTestCase):
    """Checks the graph built from the provided dataset against the earlier independent measurement."""

    def test_summary(self):
        self.assertEqual(REAL_GRAPH.summary(), {"items": 167, "links": 6260})

    def test_whole_milk_neighbours(self):
        self.assertEqual(len(REAL_GRAPH.adjacency["whole milk"]), 155)
        self.assertEqual(REAL_GRAPH.also_bought("whole milk", 5),
                         [("other vegetables", 222), ("rolls/buns", 209), ("soda", 174), ("yogurt", 167),
                          ("sausage", 134)])

    def test_whole_milk_rules_ranked_by_together_not_by_name(self):
        rules = REAL_GRAPH.also_bought_rules("whole milk", 3)
        self.assertEqual([(rule["item"], rule["together"]) for rule in rules],
                         [("other vegetables", 222), ("rolls/buns", 209), ("soda", 174)])

    def test_top_pair(self):
        self.assertEqual(REAL_GRAPH.top_pairs(1), [("other vegetables", "whole milk", 222)])

    def test_real_measures_match_independent_counts(self):
        self.assertEqual((REAL_GRAPH.basket_total, REAL_GRAPH.item_baskets["whole milk"]), (14963, 2363))
        rule = REAL_GRAPH.association("whole milk", "other vegetables")
        expected_lift = (222 / 2363) / (REAL_GRAPH.item_baskets["other vegetables"] / 14963)
        self.assertTrue(abs(rule["lift"] - expected_lift) < 1e-12)
        self.assertTrue(rule["lift"] < 1)  # bought together less often than chance, despite the high count

    def test_most_connected(self):
        self.assertEqual(REAL_GRAPH.most_connected(3), [("whole milk", 155), ("other vegetables", 153),
                                                        ("rolls/buns", 152)])



class TestSuggestions(GraphTestCase):
    """Checks suggest_for against lifts worked out by hand (see worked_example)."""

    def names(self, graph, basket, k=5, min_together=1) -> list[str]:
        """Returns just the suggested item names."""
        return [suggestion["item"] for suggestion in graph.suggest_for(basket, k, min_together)]

    def test_ranked_by_lift(self):
        suggestions = worked_example().suggest_for(["a"], 5, 1)
        self.assertEqual([s["item"] for s in suggestions], ["c", "b"])
        self.assertTrue(abs(suggestions[0]["lift"] - 5 / 3) < 1e-12 and suggestions[0]["because"] == "a")

    def test_items_already_in_the_basket_are_never_suggested(self):
        self.assertEqual(self.names(worked_example(), ["a", "b"]), ["c"])

    def test_minimum_shared_baskets(self):
        self.assertEqual(self.names(worked_example(), ["a"], min_together=2), ["b"])
        self.assertEqual(self.names(worked_example(), ["a"], min_together=3), [])

    def test_k_limits_the_list(self):
        self.assertEqual(self.names(worked_example(), ["a"], k=1), ["c"])

    def test_lift_of_one_or_less_is_not_suggested(self):
        self.assertEqual(self.names(graph_of(["x", "y"], ["x"], ["x", "z"]), ["y"]), [])

    def test_links_to_several_basket_items_are_counted(self):
        # 4 baskets: r is in 3; p-r and q-r each lift (2/2)/(3/4) = 4/3; p-q lift (1/2)/(2/4) = 1, not suggested
        graph = graph_of(["p", "q", "r"], ["p", "r"], ["q", "r"], ["s"])
        suggestion = graph.suggest_for(["p", "q"], 5, 1)
        self.assertEqual(len(suggestion), 1)
        self.assertEqual((suggestion[0]["item"], suggestion[0]["links"], suggestion[0]["because"]), ("r", 2, "p"))
        self.assertTrue(abs(suggestion[0]["lift"] - 4 / 3) < 1e-12)

    def test_strongest_link_is_kept_when_a_later_one_is_stronger(self):
        # 5 baskets: p in 2, q in 1, r in 2; p-r lift 1×5/(2×2) = 1.25, q-r lift 1×5/(1×2) = 2.5
        graph = graph_of(["p", "r"], ["p"], ["q", "r"], ["s"], ["s"])
        suggestion = graph.suggest_for(["p", "q"], 5, 1)[0]
        self.assertEqual((suggestion["item"], suggestion["because"], suggestion["links"]), ("r", "q", 2))
        self.assertTrue(abs(suggestion["lift"] - 2.5) < 1e-12)

    def test_isolated_unknown_or_empty_basket_gives_nothing(self):
        self.assertEqual(self.names(worked_example(), ["d"]), [])
        self.assertEqual(self.names(worked_example(), ["zebra"]), [])
        self.assertEqual(self.names(worked_example(), []), [])

    def test_invalid_k_or_minimum_refused(self):
        self.assert_graph_error(lambda: worked_example().suggest_for(["a"], 0), "must be 1 or more")
        self.assert_graph_error(lambda: worked_example().suggest_for(["a"], 3, 0), "must be 1 or more")

    def test_real_basket_suggestions_all_beat_chance(self):
        for suggestion in REAL_GRAPH.suggest_for(["whole milk", "yogurt", "rolls/buns"], 3):
            self.assertTrue(suggestion["lift"] > 1 and suggestion["item"] not in ("whole milk", "yogurt", "rolls/buns"))
            self.assertTrue(REAL_GRAPH.adjacency[suggestion["because"]][suggestion["item"]] >= 20)


class TestPairFeatures(unittest.TestCase):
    """Checks the machine-learning pair table against a small example worked by hand (D-80)."""

    def setUp(self):
        self.graph = CoOccurrenceGraph()
        for basket in (["bread", "milk"], ["bread", "milk", "eggs"], ["milk"], ["eggs", "jam"]):
            self.graph.add_basket(basket)

    def test_features_worked_by_hand(self):
        rows = self.graph.pair_features()
        self.assertEqual([(row["first"], row["second"]) for row in rows],
                         [("bread", "eggs"), ("bread", "milk"), ("eggs", "jam"), ("eggs", "milk")])
        bread_milk = rows[1]  # bread in 2 baskets, milk in 3, both in 2, of 4 baskets
        self.assertEqual((bread_milk["baskets_first"], bread_milk["baskets_second"], bread_milk["together"]),
                         (2, 3, 2))
        self.assertEqual((bread_milk["support"], bread_milk["confidence_first_to_second"],
                          bread_milk["confidence_second_to_first"]), (0.5, 1.0, 0.666667))
        self.assertEqual((bread_milk["lift"], bread_milk["jaccard"]), (1.333333, 0.666667))  # 1 ÷ (3/4); 2 ÷ 3
        self.assertEqual(list(bread_milk), list(CoOccurrenceGraph.PAIR_FEATURES))

    def test_minimum_and_bad_minimum(self):
        self.assertEqual([(row["first"], row["second"]) for row in self.graph.pair_features(2)], [("bread", "milk")])
        with self.assertRaises(GraphError):
            self.graph.pair_features(0)


class TestLiftMatrix(unittest.TestCase):
    """Checks the lift grid behind the heat map (D-81)."""

    def setUp(self):
        self.graph = CoOccurrenceGraph()
        for basket in (["bread", "milk"], ["bread", "milk", "eggs"], ["milk"], ["eggs", "jam"]):
            self.graph.add_basket(basket)

    def test_grid_worked_by_hand(self):
        items, matrix = self.graph.lift_matrix(3)  # milk 3 baskets, then bread and eggs 2 each (alphabetical)
        self.assertEqual(items, ["milk", "bread", "eggs"])
        self.assertEqual(matrix, [[None, 1.33, 0.67],   # milk–eggs: (1/3) ÷ (2/4)
                                  [1.33, None, 1.0],    # bread–eggs: (1/2) ÷ (2/4)
                                  [0.67, 1.0, None]])

    def test_symmetric_and_never_together_is_zero(self):
        items, matrix = self.graph.lift_matrix(10)
        self.assertEqual(len(items), 4)  # only 4 items exist
        for row in range(4):
            for column in range(4):
                self.assertEqual(matrix[row][column], matrix[column][row])
        self.assertEqual(matrix[items.index("jam")][items.index("milk")], 0.0)
        with self.assertRaises(GraphError):
            self.graph.lift_matrix(0)

if __name__ == "__main__":
    unittest.main()
