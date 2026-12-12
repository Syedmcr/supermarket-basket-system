"""Tests how well the item suggestions predict real purchases, against simple baselines (requirements R-4.7, R-5.3;
design D-61).

Method ("hold-one-out" on a date split, so nothing is learned from the future):
1. The co-occurrence graph is built only from baskets dated before a cutoff (the training baskets).
2. Every later basket with at least two different items becomes test cases: each of its items is hidden in turn,
   and each method is asked to suggest items for the rest of the basket.
3. A method scores a "hit" when the hidden item is among its first k suggestions. The hit rate at k is the share
   of test cases with a hit. The same test cases are given to every method, so their hit rates can be compared.
"""

from datetime import datetime

from basket_errors import BasketSystemError
from co_occurrence_graph import CoOccurrenceGraph
from data_cleaner import DataCleaner
from ranking_heap import RankingHeap


class EvaluationError(BasketSystemError):
    """Raised when the suggestions cannot be tested with the given cutoff date or numbers."""


class RecommendationEvaluator:
    """Compares three ways of suggesting items for a basket, and random guessing, on baskets the graph has not seen."""

    K_VALUES = (1, 3, 5, 10)
    POPULAR, TOGETHER, LIFT = "Most popular items", "Bought together most", "Lift suggestions (the dashboard's)"
    METHODS = (POPULAR, TOGETHER, LIFT)
    RANDOM = "Random guess"

    def __init__(self, records: list[dict]):
        """Keeps the cleaned basket records (each with basket_id, date and item) that are split and tested."""
        self.records = records

    # ----- splitting the data --------------------------------------------------------------------

    def check_cutoff(self, cutoff: str) -> None:
        """Raises EvaluationError unless the cutoff is a real date written as YYYY-MM-DD."""
        try:
            datetime.strptime(cutoff, DataCleaner.DATE_FORMAT_OUT)
        except (ValueError, TypeError):
            raise EvaluationError(f"The cutoff must be a real date written as YYYY-MM-DD (got '{cutoff}').")

    def split(self, cutoff: str) -> tuple[list[dict], list[dict]]:
        """Returns (records before the cutoff, records on or after it). Dates are YYYY-MM-DD text, so they compare in
        date order. Raises EvaluationError if either side is empty. O(n) for n records."""
        self.check_cutoff(cutoff)
        training = [record for record in self.records if record["date"] < cutoff]
        testing = [record for record in self.records if record["date"] >= cutoff]
        if len(training) == 0:
            raise EvaluationError(f"There are no baskets before {cutoff} to learn from. Choose a later cutoff.")
        if len(testing) == 0:
            raise EvaluationError(f"There are no baskets on or after {cutoff} to test on. Choose an earlier cutoff.")
        return training, testing

    def test_cases(self, graph: CoOccurrenceGraph, testing: list[dict]) -> tuple[list[tuple[list[str], str]], dict]:
        """Turns the test baskets into (rest of the basket, hidden item) cases, hiding each item in turn. Baskets with
        one item have nothing left to suggest from, and an item never seen before the cutoff cannot be suggested by
        any method, so both are skipped and counted. Returns the cases and the skipped counts. O(Σk²) for baskets of
        k items."""
        cases = []
        skipped = {"single_item_baskets": 0, "unseen_items": 0}
        for items in DataCleaner().group_baskets(testing).values():
            basket = sorted(set(items))
            if len(basket) < 2:
                skipped["single_item_baskets"] += 1
                continue
            for hidden in basket:
                if hidden not in graph.adjacency:
                    skipped["unseen_items"] += 1
                    continue
                cases.append(([item for item in basket if item != hidden], hidden))
        return cases, skipped

    # ----- the three suggestion methods ----------------------------------------------------------

    def popular_ranking(self, graph: CoOccurrenceGraph, basket: list[str], k: int) -> list[str]:
        """Baseline: the k items in the most training baskets, leaving out items already in the basket. It ignores
        what is in the basket. O(V + k log V) with the heap for V items."""
        candidates = [(item, count) for item, count in graph.item_baskets.items() if item not in basket]
        return [item for item, _ in RankingHeap(candidates, graph.strongest_key).take_best(k)]

    def together_ranking(self, graph: CoOccurrenceGraph, basket: list[str], k: int) -> list[str]:
        """Graph method: each item not in the basket scores the number of baskets it shares with the basket's items,
        added up; the k highest scores are suggested. O(b·d + k log c) for b basket items with up to d neighbours,
        giving c candidates."""
        scores = {}
        for item in basket:
            for other, together in graph.adjacency.get(item, {}).items():
                if other not in basket:
                    scores[other] = scores.get(other, 0) + together
        return [item for item, _ in RankingHeap(list(scores.items()), graph.strongest_key).take_best(k)]

    def lift_ranking(self, graph: CoOccurrenceGraph, basket: list[str], k: int, min_together: int) -> list[str]:
        """The dashboard's own suggestions (Basket builder and View records): CoOccurrenceGraph.suggest_for, which
        keeps only links with lift above 1 in at least `min_together` shared baskets, so it may suggest fewer than
        k items."""
        return [suggestion["item"] for suggestion in graph.suggest_for(basket, k, min_together)]

    def random_chance(self, graph: CoOccurrenceGraph, basket: list[str], k: int) -> float:
        """The exact chance that k items picked at random from the items not in the basket include the hidden one:
        k ÷ the number of candidates (1 if there are k or fewer). Worked out, not simulated, so it never varies."""
        candidates = len([item for item in graph.adjacency if item not in basket])
        return min(k, candidates) / candidates if candidates > 0 else 0.0

    # ----- the test ------------------------------------------------------------------------------

    def evaluate(self, cutoff: str = "2015-07-01", min_together: int = 20) -> dict:
        """Runs the whole test and returns the training and test sizes, the skipped counts, and for every method its
        hit rate (%) at each k in K_VALUES and the average number of suggestions it gave at the largest k. Each method
        ranks once at the largest k; a hit at position p counts for every k above p, because a ranking's first k
        items are the same whatever the largest k. O(T × (V + k log V)) for T test cases, dominated by the lift
        method's suggest_for."""
        if not isinstance(min_together, int) or min_together < 1:
            raise EvaluationError(f"The minimum number of shared baskets must be 1 or more (got {min_together}).")
        training, testing = self.split(cutoff)
        graph = CoOccurrenceGraph()
        graph.add_records(training)
        cases, skipped = self.test_cases(graph, testing)
        if len(cases) == 0:
            raise EvaluationError(f"No basket from {cutoff} on has two or more items seen before {cutoff}, so there "
                                  f"is nothing to test. Choose another cutoff.")
        largest = max(self.K_VALUES)
        hits = {method: [0] * largest for method in self.METHODS}  # hits[method][p]: hidden item at position p
        given = {method: 0 for method in self.METHODS}
        chance = {k: 0.0 for k in self.K_VALUES}
        for basket, hidden in cases:
            rankings = {self.POPULAR: self.popular_ranking(graph, basket, largest),
                        self.TOGETHER: self.together_ranking(graph, basket, largest),
                        self.LIFT: self.lift_ranking(graph, basket, largest, min_together)}
            for method, ranking in rankings.items():
                given[method] += len(ranking)
                if hidden in ranking:
                    hits[method][ranking.index(hidden)] += 1
            for k in self.K_VALUES:
                chance[k] += self.random_chance(graph, basket, k)
        hit_rates = {method: {k: 100 * sum(hits[method][:k]) / len(cases) for k in self.K_VALUES}
                     for method in self.METHODS}
        hit_rates[self.RANDOM] = {k: 100 * chance[k] / len(cases) for k in self.K_VALUES}
        return {"cutoff": cutoff, "min_together": min_together, "training_baskets": graph.basket_total,
                "test_baskets": len(DataCleaner().group_baskets(testing)), "cases": len(cases), "skipped": skipped,
                "hit_rates": hit_rates,
                "average_given": {method: given[method] / len(cases) for method in self.METHODS}}

    def findings(self, result: dict, k: int = 5) -> list[str]:
        """Plain-English findings for one k: the best method, how the graph methods compare with the popularity
        baseline and with random guessing, and why the lift suggestions score low when they give fewer than k."""
        if k not in self.K_VALUES:
            raise EvaluationError(f"Findings are given for k in {self.K_VALUES} (got {k}).")
        rates = {method: rates_by_k[k] for method, rates_by_k in result["hit_rates"].items()}
        best = min(self.METHODS, key=lambda method: (-rates[method], self.METHODS.index(method)))
        popular, together, lift = rates[self.POPULAR], rates[self.TOGETHER], rates[self.LIFT]
        lines = [f"Best at {k}: **{best}** found the hidden item {rates[best]:.1f}% of the time, against "
                 f"{rates[self.RANDOM]:.1f}% for a random guess."]
        if together > popular:
            lines.append(f"Using the basket helps: *bought together most* beats suggesting the most popular items "
                         f"({together:.1f}% vs {popular:.1f}%).")
        else:
            lines.append(f"Using the basket does not help here: *bought together most* ({together:.1f}%) does no "
                         f"better than suggesting the most popular items to everyone ({popular:.1f}%). Popular items "
                         f"such as whole milk are in so many baskets that they dominate both lists.")
        shortfall = result["average_given"][self.LIFT]
        if shortfall < max(self.K_VALUES):
            lines.append(f"The lift suggestions ({lift:.1f}%) aim at a different goal: items bought with the basket "
                         f"*more often than chance*, which are the less obvious items worth recommending. They "
                         f"leave out the popular items shoppers buy anyway, and give only {shortfall:.1f} suggestions "
                         f"on average (at most {max(self.K_VALUES)}), because few links pass the lift and "
                         f"{result['min_together']}-basket tests.")
        if lift < rates[self.RANDOM]:
            lines.append(f"As a predictor of the next item, the lift suggestions do worse than a random guess at {k} "
                         f"({lift:.1f}% vs {rates[self.RANDOM]:.1f}%), so they should be shown as \"worth trying\" "
                         f"ideas, not as what the customer will buy.")
        return lines
