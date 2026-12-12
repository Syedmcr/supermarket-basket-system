"""Measures the graph and heap algorithms on data of different sizes, so their Big-O costs can be checked against
real timings (R-5.3; design D-58)."""

import time

from basket_analytics import BasketAnalytics
from basket_date_tree import BasketDateTree
from basket_errors import BasketSystemError
from co_occurrence_graph import CoOccurrenceGraph
from ranking_heap import RankingHeap


class TimerError(BasketSystemError):
    """Raised when a measurement cannot be made, with a message the user can act on."""


class AlgorithmTimer:
    """Times building the co-occurrence graph, a breadth-first search, basket suggestions, and top-k pairs by a
    heap against a full sort, for one period at a time, and compares how the times grow with the data."""

    TOP_K = 10
    SUGGEST_FOR = ["whole milk", "rolls/buns"]  # the Basket builder's starting basket

    def __init__(self, analytics: BasketAnalytics, repeats: int = 5):
        """Keeps the analytics whose records are measured and how many runs each time is averaged over."""
        self.check_repeats(repeats)
        self.analytics = analytics
        self.repeats = repeats

    def check_repeats(self, repeats: int) -> None:
        """Raises TimerError unless repeats is a whole number of 1 or more."""
        if not isinstance(repeats, int) or repeats < 1:
            raise TimerError(f"The number of runs must be a whole number of 1 or more (got {repeats}).")

    def average_ms(self, task, repeats: int) -> float:
        """Runs a task `repeats` times and returns its average time in milliseconds."""
        self.check_repeats(repeats)
        start = time.perf_counter()
        for _ in range(repeats):
            task()
        return (time.perf_counter() - start) * 1000 / repeats

    def basket_pairs(self, records: list[dict]) -> int:
        """Counts the item pairs inside baskets, Σ k(k−1)/2 over basket sizes k: the work of building the graph,
        whose Big-O is O(Σk²)."""
        baskets = {}
        for record in records:
            baskets.setdefault(record["basket_id"], set()).add(record["item"])
        return sum(len(items) * (len(items) - 1) // 2 for items in baskets.values())

    def measure(self, period: tuple[str, str] | None, label: str) -> dict:
        """Times each algorithm on the records of one period and returns the sizes that drive each Big-O cost with
        the average times in milliseconds. The records are fetched once first, so database time is not counted."""
        where, parameters = self.analytics.where_period(period)
        records = self.analytics.repository.run_record_query(where, parameters)
        if len(records) == 0:
            raise TimerError(f"There are no baskets in {label} to measure.")
        graph = CoOccurrenceGraph()
        graph.add_records(records)
        start_item = self.SUGGEST_FOR[0] if self.SUGGEST_FOR[0] in graph.adjacency else sorted(graph.adjacency)[0]
        basket = [item for item in self.SUGGEST_FOR if item in graph.adjacency] or [start_item]
        pairs = [(first, second, weight) for first, neighbours in graph.adjacency.items()
                 for second, weight in neighbours.items() if first < second]
        key = lambda pair: (-pair[2], pair[0], pair[1])
        size = graph.summary()
        return {"label": label, "baskets": graph.basket_total, "basket_pairs": self.basket_pairs(records),
                "items": size["items"], "links": size["links"], "graph_size": size["items"] + size["links"],
                "build_ms": self.average_ms(lambda: CoOccurrenceGraph().add_records(records), self.repeats),
                "bfs_ms": self.average_ms(lambda: graph.related_items(start_item, 1), self.repeats),
                "suggest_ms": self.average_ms(lambda: graph.suggest_for(basket, 5, 1), self.repeats),
                "sort_ms": self.average_ms(lambda: sorted(pairs, key=key)[:self.TOP_K], self.repeats),
                "heap_ms": self.average_ms(lambda: RankingHeap(pairs, key).take_best(self.TOP_K), self.repeats),
                "same_top_k": RankingHeap(pairs, key).take_best(self.TOP_K) == sorted(pairs, key=key)[:self.TOP_K]}

    def growth(self, smaller: dict, larger: dict, size_key: str, time_key: str) -> tuple[float, float]:
        """Returns how many times bigger the larger measurement's size and time are than the smaller one's."""
        if smaller[size_key] == 0 or smaller[time_key] <= 0:
            raise TimerError("The smaller measurement must have a size and a time above zero to compare growth.")
        return larger[size_key] / smaller[size_key], larger[time_key] / smaller[time_key]

    def in_line(self, size_ratio: float, time_ratio: float) -> bool:
        """True when the time grew by between half and twice as much as the size did, i.e. roughly in proportion,
        as a linear Big-O in that size predicts. Timings on a shared computer vary, so the band is wide."""
        return size_ratio / 2 <= time_ratio <= size_ratio * 2

    # ----- date search: tree, SQLite index and a plain scan (D-66) ------------------------------

    def heap_versus_sort(self, k: int) -> dict:
        """Picks the k most-shared item pairs of all data two ways — the RankingHeap (heapify O(n), then k pops
        O(k log n)) and sorting every pair (O(n log n)) — and returns n, k, both average times, the top pairs and
        whether the two answers are the same (D-84)."""
        if not isinstance(k, int) or k < 1:
            raise TimerError(f"The number of pairs to pick must be a whole number of 1 or more (got {k}).")
        graph = self.analytics.graph_for(None)
        pairs = [(first, second, together) for first, neighbours in graph.adjacency.items()
                 for second, together in neighbours.items() if first < second]
        key = lambda pair: (-pair[2], pair[0], pair[1])  # most shared baskets first, ties alphabetical
        by_heap = RankingHeap(pairs, key).take_best(k)
        return {"pairs": len(pairs), "k": min(k, len(pairs)), "top": by_heap,
                "same": by_heap == sorted(pairs, key=key)[:k],
                "heap_ms": self.average_ms(lambda: RankingHeap(pairs, key).take_best(k), self.repeats),
                "sort_ms": self.average_ms(lambda: sorted(pairs, key=key)[:k], self.repeats)}

    def date_pairs(self) -> list[tuple[str, int]]:
        """Every basket's (date, ID), oldest first."""
        return list(self.analytics.connection.execute(
            "SELECT transaction_date, transaction_id FROM transactions ORDER BY transaction_date, transaction_id;"))

    def date_search(self, start: str, end: str) -> dict:
        """Finds every basket from start to end three ways and times each: the balanced date tree, SQLite using its
        date index, and a plain scan of every (date, ID) pair. Also builds a tree by inserting the dates in order,
        which makes a chain, to show why balance matters. Checks that all three give the same baskets."""
        pairs = self.date_pairs()
        if len(pairs) == 0:
            raise TimerError("There are no baskets to search.")
        balanced = BasketDateTree()
        balanced.build_balanced(pairs)
        chain = BasketDateTree()
        for date, basket_id in pairs:
            chain.insert(date, basket_id)
        tree_result = balanced.range_search(start, end)
        chain_result = chain.range_search(start, end)
        sql = "SELECT transaction_id FROM transactions WHERE transaction_date BETWEEN ? AND ? ORDER BY transaction_date;"
        connection = self.analytics.connection
        sql_baskets = [row[0] for row in connection.execute(sql, (start, end))]
        scan = lambda: [basket_id for date, basket_id in pairs if start <= date <= end]
        return {"start": start, "end": end, "baskets": len(tree_result["baskets"]), "dates": balanced.dates,
                "records_scanned": len(pairs),
                "balanced_height": balanced.height(), "balanced_visited": tree_result["visited"],
                "chain_height": chain.height(), "chain_visited": chain_result["visited"],
                "tree_ms": self.average_ms(lambda: balanced.range_search(start, end), self.repeats),
                "chain_ms": self.average_ms(lambda: chain.range_search(start, end), self.repeats),
                "sql_ms": self.average_ms(lambda: connection.execute(sql, (start, end)).fetchall(), self.repeats),
                "scan_ms": self.average_ms(scan, self.repeats),
                "build_ms": self.average_ms(lambda: BasketDateTree().build_balanced(pairs), self.repeats),
                "same_baskets": sorted(tree_result["baskets"]) == sorted(sql_baskets) == sorted(scan())
                                == sorted(chain_result["baskets"])}
