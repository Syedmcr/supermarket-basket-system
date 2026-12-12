"""Item co-occurrence graph and the algorithms that run on it (requirements R-5.1 to R-5.3, R-4.6, R-4.7).

Items are nodes. An undirected edge joins two items bought in the same basket, and its weight is the
number of baskets that contain both. Quantities are ignored: the graph records whether items appear together.
The graph also counts how many baskets contain each item, so it can give association-rule measures
(support, confidence and lift) that correct raw counts for how popular each item is.
"""

from collections import deque

from basket_errors import BasketSystemError
from data_cleaner import DataCleaner
from ranking_heap import RankingHeap


class GraphError(BasketSystemError):
    """Raised when a graph query is given an unknown item or an invalid number."""


class CoOccurrenceGraph:
    """Weighted adjacency list of items bought together, e.g. {"whole milk": {"yogurt": 167, ...}, ...}."""

    def __init__(self):
        """Starts with an empty graph."""
        self.adjacency: dict[str, dict[str, int]] = {}
        self.item_baskets: dict[str, int] = {}  # number of baskets each item is in
        self.basket_total = 0

    def add_basket(self, items: list[str]) -> None:
        """Adds one basket: every item becomes a node and every pair of different items gains 1 weight. O(k²)."""
        unique_items = sorted(set(items))
        if len(unique_items) == 0:
            return
        self.basket_total += 1
        for item in unique_items:
            self.adjacency.setdefault(item, {})
            self.item_baskets[item] = self.item_baskets.get(item, 0) + 1
        for i in range(len(unique_items)):
            for j in range(i + 1, len(unique_items)):
                first, second = unique_items[i], unique_items[j]
                self.adjacency[first][second] = self.adjacency[first].get(second, 0) + 1
                self.adjacency[second][first] = self.adjacency[second].get(first, 0) + 1

    def add_records(self, records: list[dict]) -> None:
        """Groups records into baskets with the cleaner's rule and adds every basket. O(Σk²) over basket sizes k."""
        for items in DataCleaner().group_baskets(records).values():
            self.add_basket(items)

    def summary(self) -> dict[str, int]:
        """Returns the number of items (nodes) and links (edges). O(V)."""
        return {"items": len(self.adjacency),
                "links": sum(len(neighbours) for neighbours in self.adjacency.values()) // 2}

    def also_bought(self, item: str, k: int) -> list[tuple[str, int]]:
        """Returns the item's k strongest neighbours as (item, baskets together), strongest first.
        O(d + k log d) with the heap, for d neighbours."""
        self.check_item(item)
        self.check_at_least_one(k, "number of items to show")
        return self.best(list(self.adjacency[item].items()), k, self.strongest_key)

    def top_pairs(self, k: int) -> list[tuple[str, str, int]]:
        """Returns the k pairs bought together most often as (item, item, baskets together). O(E + k log E)."""
        self.check_at_least_one(k, "number of pairs to show")
        pairs = [(first, second, weight)
                 for first, neighbours in self.adjacency.items()
                 for second, weight in neighbours.items() if first < second]  # each undirected edge once
        return self.best(pairs, k, lambda pair: (-pair[2], pair[0], pair[1]))

    def most_connected(self, k: int) -> list[tuple[str, int]]:
        """Returns the k items with the most different neighbours as (item, number of neighbours). O(V + k log V)."""
        self.check_at_least_one(k, "number of items to show")
        return self.best([(item, len(neighbours)) for item, neighbours in self.adjacency.items()], k,
                         self.strongest_key)

    def lift_matrix(self, k: int) -> tuple[list[str], list[list[float | None]]]:
        """The k items in the most baskets (picked with the heap) and the lift of every pair of them as a k × k grid,
        None on the diagonal (an item with itself). Lift is the same both ways round, so the grid is symmetric; 0
        means never bought together. O(V + k log V + k²) (D-81)."""
        self.check_at_least_one(k, "number of items to show")
        items = [item for item, _ in self.best(list(self.item_baskets.items()), k, self.strongest_key)]
        matrix = [[None if first == second else round(self.association(first, second)["lift"], 2)
                   for second in items] for first in items]
        return items, matrix

    def related_items(self, item: str, min_weight: int) -> list[str]:
        """Breadth-first search from the item, following only links bought together in at least `min_weight`
        baskets. Returns the strongly related items in the order they are reached (start item excluded). O(V + E)."""
        self.check_item(item)
        self.check_at_least_one(min_weight, "minimum number of shared baskets")
        visited = {item}
        reached: list[str] = []
        queue = deque([item])
        while queue:
            current = queue.popleft()  # dequeue
            for neighbour, weight in self.strongest_first(list(self.adjacency[current].items())):
                if weight >= min_weight and neighbour not in visited:
                    visited.add(neighbour)
                    reached.append(neighbour)
                    queue.append(neighbour)  # enqueue
        return reached

    def density(self) -> float:
        """Returns the share of all possible item pairs that are linked (0 to 1). O(V)."""
        items = len(self.adjacency)
        return self.summary()["links"] / (items * (items - 1) / 2) if items > 1 else 0.0

    # ----- association-rule measures --------------------------------------------------------------

    def association(self, item: str, other: str) -> dict:
        """Measures how strongly two items go together. O(1).
        support    = baskets with both / all baskets
        confidence = baskets with both / baskets with `item`   (of the baskets with item, the share that have other)
        lift       = confidence / (baskets with `other` / all baskets)   — above 1 means more often than chance"""
        self.check_item(item)
        self.check_item(other)
        together = self.adjacency[item].get(other, 0)
        confidence = together / self.item_baskets[item]
        return {"item": other, "together": together, "support": together / self.basket_total,
                "confidence": confidence, "lift": confidence / (self.item_baskets[other] / self.basket_total)}

    def suggest_for(self, basket: list[str], k: int, min_together: int = 20) -> list[dict]:
        """Suggests up to k items not in the basket that are bought with its items more often than chance:
        for each candidate, its strongest link (lift above 1, in at least `min_together` shared baskets) to any
        item in the basket. Ranked by that lift, then by how many basket items it is linked to, then by name.
        Each suggestion: {'item', 'lift', 'because' (the basket item it is most linked to), 'links'}.
        O(b·d) to collect candidates for b basket items with up to d neighbours each, then O(c + k log c) to rank
        c candidates with the heap."""
        self.check_at_least_one(k, "number of suggestions")
        self.check_at_least_one(min_together, "minimum number of shared baskets")
        best = {}
        for item in basket:
            if item not in self.adjacency:
                continue  # an item with no baskets in this period has no links to suggest from
            for other, together in self.adjacency[item].items():
                if other in basket or together < min_together:
                    continue
                lift = self.association(item, other)["lift"]
                if lift <= 1:
                    continue
                if other not in best:
                    best[other] = {"item": other, "lift": lift, "because": item, "links": 1}
                else:
                    best[other]["links"] = best[other]["links"] + 1
                    if lift > best[other]["lift"]:
                        best[other]["lift"], best[other]["because"] = lift, item
        return self.best(list(best.values()), k,
                         lambda suggestion: (-suggestion["lift"], -suggestion["links"], suggestion["item"]))

    def also_bought_rules(self, item: str, k: int, sort_by: str = "together", min_together: int = 1) -> list[dict]:
        """Returns the item's k best partners with their measures, sorted by baskets together or by lift, leaving
        out partners seen together in fewer than `min_together` baskets. O(d + k log d)."""
        self.check_item(item)
        self.check_at_least_one(k, "number of items to show")
        self.check_at_least_one(min_together, "minimum number of shared baskets")
        rules = [self.association(item, other) for other, together in self.adjacency[item].items()
                 if together >= min_together]
        return self.best_rules(rules, sort_by, k)

    def strongest_pairs(self, k: int, sort_by: str = "together", min_together: int = 1) -> list[dict]:
        """Returns the k strongest pairs, each once, with their measures (lift is the same both ways round).
        O(E + k log E)."""
        self.check_at_least_one(k, "number of pairs to show")
        self.check_at_least_one(min_together, "minimum number of shared baskets")
        pairs = []
        for first, neighbours in self.adjacency.items():
            for second, together in neighbours.items():
                if first < second and together >= min_together:
                    rule = self.association(first, second)
                    pairs.append({"first": first, "second": second, "together": together,
                                  "support": rule["support"], "lift": rule["lift"]})
        if sort_by == "lift":
            return self.best(pairs, k, lambda pair: (-pair["lift"], -pair["together"], pair["first"], pair["second"]))
        return self.best(pairs, k, lambda pair: (-pair["together"], pair["first"], pair["second"]))

    PAIR_FEATURES = ("first", "second", "baskets_first", "baskets_second", "together", "support",
                     "confidence_first_to_second", "confidence_second_to_first", "lift", "jaccard")

    def pair_features(self, min_together: int = 1) -> list[dict]:
        """Every pair bought together in at least min_together baskets, once each in alphabetical order, with the
        features a recommender is trained on (D-80): baskets with each item, baskets with both, support,
        confidence both ways, lift, and Jaccard = both ÷ either (shared baskets as a share of baskets with at
        least one of the two). Rounded to 6 decimals. O(E log E) for E pairs, for the sort."""
        self.check_at_least_one(min_together, "minimum number of shared baskets")
        rows = []
        for first, neighbours in self.adjacency.items():
            for second, together in neighbours.items():
                if first < second and together >= min_together:
                    forward, backward = self.association(first, second), self.association(second, first)
                    either = self.item_baskets[first] + self.item_baskets[second] - together
                    rows.append({"first": first, "second": second, "baskets_first": self.item_baskets[first],
                                 "baskets_second": self.item_baskets[second], "together": together,
                                 "support": round(forward["support"], 6),
                                 "confidence_first_to_second": round(forward["confidence"], 6),
                                 "confidence_second_to_first": round(backward["confidence"], 6),
                                 "lift": round(forward["lift"], 6), "jaccard": round(together / either, 6)})
        rows.sort(key=lambda row: (row["first"], row["second"]))
        return rows

    def best_rules(self, rules: list[dict], sort_by: str, k: int) -> list[dict]:
        """Returns the k best partner rules by baskets together (default) or by lift, breaking ties alphabetically."""
        if sort_by not in ("together", "lift"):
            raise GraphError(f"Sort by 'together' or 'lift' (got '{sort_by}').")
        if sort_by == "lift":
            return self.best(rules, k, lambda rule: (-rule["lift"], -rule["together"], rule["item"]))
        return self.best(rules, k, lambda rule: (-rule["together"], rule["item"]))

    def best(self, rows: list, k: int, key) -> list:
        """Returns the k rows with the smallest key, best first, using a RankingHeap. O(n + k log n)."""
        return RankingHeap(rows, key).take_best(k)

    def strongest_key(self, pair: tuple[str, int]) -> tuple[int, str]:
        """Ranking key for an (item, number) pair: the largest number first, ties broken alphabetically."""
        return (-pair[1], pair[0])

    def strongest_first(self, pairs: list[tuple[str, int]]) -> list[tuple[str, int]]:
        """Sorts all (item, number) pairs by number, largest first, breaking ties alphabetically so results never
        vary. A full sort, because the breadth-first search visits every neighbour in this order. O(d log d)."""
        return sorted(pairs, key=self.strongest_key)

    def check_item(self, item: str) -> None:
        """Raises GraphError if the item is not in the graph."""
        if item not in self.adjacency:
            raise GraphError(f"'{item}' is not in the graph. Check the spelling, or that the data has been loaded.")

    def check_at_least_one(self, number: int, description: str) -> None:
        """Raises GraphError if a count or limit is below 1."""
        if number < 1:
            raise GraphError(f"The {description} must be 1 or more (got {number}).")
