"""Binary min-heap used to pick the top k of any ranking (requirement R-5.1, brief option B: priority queue or heap).

Every "top k" list in the system (strongest links, most common pairs, most connected items, best suggestions, most
active members) used to sort every row and keep the first k: O(n log n). The heap is built in O(n) and only the k
rows asked for are removed, each in O(log n), so a top-k list costs O(n + k log n). With k = 10 out of the 6,260
item pairs, that is in theory about 6,400 steps instead of about 79,000 (measured times, which are much closer,
are in evidence/graph_evidence.md).
"""

import heapq


class RankingHeap:
    """A priority queue of rows ordered by a sort key, smallest key first, e.g. key (-baskets together, item name)
    puts the strongest link first and breaks ties alphabetically, exactly as sorted() with the same key would.

    Stored as Python's list-based binary heap: each entry is (key, position, row). The position (the row's place
    in the input) breaks ties between equal keys, so equal rows come out in input order and rows themselves
    (e.g. dictionaries, which cannot be compared) are never compared."""

    def __init__(self, rows: list, key):
        """Builds the heap from the rows in O(n) with heapq.heapify. The input list is not changed."""
        self.entries = [(key(row), position, row) for position, row in enumerate(rows)]
        heapq.heapify(self.entries)

    def is_empty(self) -> bool:
        """Returns True when every row has been taken out."""
        return len(self.entries) == 0

    def pop_best(self):
        """Removes and returns the row with the smallest key. O(log n). Raises IndexError if the heap is empty."""
        _, _, row = heapq.heappop(self.entries)
        return row

    def take_best(self, k: int) -> list:
        """Removes and returns up to k rows, best first (all of them if fewer than k are left; none if k < 1).
        O(k log n)."""
        best = []
        while len(best) < k and not self.is_empty():
            best.append(self.pop_best())
        return best
