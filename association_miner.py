"""Apriori: finds item sets of up to three items bought together in at least a minimum number of baskets, and the
rules "baskets with A and B also have C" (R-5; design D-67).

Apriori's idea: a set can only be frequent if every smaller set inside it is frequent. So pairs are built only from
frequent items, and a trio is counted only if all three of its pairs are frequent; the rest are pruned without
counting them. The pair-based graph (CoOccurrenceGraph) answers "A → C"; this answers "A and B together → C".
"""

from itertools import combinations

from basket_errors import BasketSystemError


class MiningError(BasketSystemError):
    """Raised for a minimum below 1 or records with nothing to mine."""


class AssociationMiner:
    """Apriori over the baskets of a list of records (each with "basket_id" and "item")."""

    def __init__(self, records: list[dict], min_baskets: int = 10):
        """Groups the records into baskets (sets of items) and keeps the fewest baskets a set must be in."""
        if not isinstance(min_baskets, int) or min_baskets < 1:
            raise MiningError(f"The fewest baskets must be a whole number of 1 or more (got {min_baskets}).")
        grouped: dict = {}
        for record in records:
            grouped.setdefault(record["basket_id"], set()).add(record["item"])
        if len(grouped) == 0:
            raise MiningError("There are no baskets to mine. Choose a period with data.")
        self.baskets = list(grouped.values())
        self.min_baskets = min_baskets
        self.counts: dict[tuple, int] = {}  # every frequent set (sorted tuple) → baskets containing it
        self.levels: list[dict] = []

    # ----- Apriori -------------------------------------------------------------------------------

    def mine(self) -> list[dict]:
        """Runs the three levels and returns one row per level: candidates counted, candidates pruned before
        counting, and how many were frequent. The frequent sets and their counts are kept in self.counts."""
        self.counts, self.levels = {}, []
        singles: dict[tuple, int] = {}
        for basket in self.baskets:
            for item in basket:
                singles[(item,)] = singles.get((item,), 0) + 1
        frequent_items = self.keep_frequent(singles)
        self.record_level(1, len(singles), 0, frequent_items)
        pair_candidates = set(combinations(sorted(item for (item,) in frequent_items), 2))
        frequent_pairs = self.keep_frequent(self.count_candidates(pair_candidates, 2))
        self.record_level(2, len(pair_candidates), 0, frequent_pairs)
        trio_candidates, pruned = self.trio_candidates(set(frequent_pairs))
        frequent_trios = self.keep_frequent(self.count_candidates(trio_candidates, 3))
        self.record_level(3, len(trio_candidates), pruned, frequent_trios)
        return self.levels

    def trio_candidates(self, frequent_pairs: set[tuple]) -> tuple[set[tuple], int]:
        """The Apriori join and prune: two frequent pairs that share their first item, (a, b) and (a, c), join into
        (a, b, c); it is kept only if (b, c) is also frequent. Returns the candidates and how many were pruned."""
        by_first: dict[str, list[str]] = {}
        for first, second in frequent_pairs:
            by_first.setdefault(first, []).append(second)
        candidates, pruned = set(), 0
        for first, seconds in by_first.items():
            for second, third in combinations(sorted(seconds), 2):
                if (second, third) in frequent_pairs:
                    candidates.add((first, second, third))
                else:
                    pruned += 1
        return candidates, pruned

    def count_candidates(self, candidates: set[tuple], size: int) -> dict[tuple, int]:
        """Counts the baskets containing each candidate: each basket's sets of `size` items, from its items that
        are in some candidate, are looked up in the candidate set."""
        useful = set(item for candidate in candidates for item in candidate)
        counts = {candidate: 0 for candidate in candidates}
        for basket in self.baskets:
            items = sorted(item for item in basket if item in useful)
            for subset in combinations(items, size):
                if subset in counts:
                    counts[subset] += 1
        return counts

    def keep_frequent(self, counts: dict[tuple, int]) -> dict[tuple, int]:
        """Keeps the sets in at least min_baskets baskets and remembers their counts."""
        frequent = {items: count for items, count in counts.items() if count >= self.min_baskets}
        self.counts.update(frequent)
        return frequent

    def record_level(self, size: int, candidates: int, pruned: int, frequent: dict) -> None:
        self.levels.append({"size": size, "candidates": candidates, "pruned": pruned, "frequent": len(frequent)})

    # ----- rules ---------------------------------------------------------------------------------

    def trio_rules(self) -> list[dict]:
        """Every rule {A, B} → C from the frequent trios (three per trio), strongest lift first. Support = share of
        baskets with all three; confidence = baskets with all three ÷ baskets with A and B; lift = confidence ÷
        C's share of baskets. `best_pair_confidence` is the higher of A → C and B → C from the pairs alone, and
        `gain` is how many percentage points knowing both items adds to it: the honest test of whether the trio
        tells us more than the pair graph does."""
        if len(self.levels) == 0:
            self.mine()
        total = len(self.baskets)
        rules = []
        for trio, together in self.counts.items():
            if len(trio) != 3:
                continue
            for then in trio:
                first, second = [item for item in trio if item != then]
                confidence = together / self.counts[(first, second)]
                pair_confidence = max(self.counts[self.key(first, then)] / self.counts[(first,)],
                                      self.counts[self.key(second, then)] / self.counts[(second,)])
                rules.append({"if": (first, second), "then": then, "together": together,
                              "support": together / total, "confidence": confidence,
                              "lift": confidence / (self.counts[(then,)] / total),
                              "best_pair_confidence": pair_confidence,
                              "gain": 100 * (confidence - pair_confidence)})
        rules.sort(key=lambda rule: (-rule["lift"], -rule["together"], rule["if"], rule["then"]))
        return rules

    def key(self, first: str, second: str) -> tuple[str, str]:
        """A pair in the sorted order the counts use."""
        return (first, second) if first < second else (second, first)

    def trios_in_baskets(self) -> int:
        """How many different three-item sets appear in any basket: what counting every trio, with no pruning,
        would have to track."""
        seen = set()
        for basket in self.baskets:
            for trio in combinations(sorted(basket), 3):
                seen.add(trio)
        return len(seen)

    def findings(self, rules: list[dict]) -> list[str]:
        """Plain-English findings: the strongest trio rule and how many rules add to what the pairs say."""
        if len(rules) == 0:
            return [f"No three items were bought together in {self.min_baskets} or more baskets. Lower the fewest "
                    f"baskets or choose a longer period."]
        best = rules[0]
        adding = sum(1 for rule in rules if rule["gain"] >= 5)
        return [f"Strongest: baskets with {best['if'][0]} and {best['if'][1]} also had {best['then']} "
                f"{100 * best['confidence']:.0f}% of the time ({best['together']} baskets), {best['lift']:.2f}× its "
                f"usual rate.",
                f"{adding} of {len(rules)} trio rules raise the confidence by 5 points or more over the better of the "
                f"two pairs alone; the rest say little that the pair graph does not already say."]
