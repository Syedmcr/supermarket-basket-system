"""A binary search tree of basket dates, for finding every basket between two dates (R-5.x; design D-66).

Each node holds one date (YYYY-MM-DD, which sorts correctly as text) and the IDs of the baskets on that date. Smaller
dates go left, larger dates go right, as in the week 2 binary-search-tree lab. Walking the tree uses a stack (the
week 2 stack lab) instead of recursion, so a tree as deep as the number of dates cannot hit Python's recursion limit.
"""

from collections import deque
from datetime import datetime

from basket_errors import BasketSystemError


class DateTreeError(BasketSystemError):
    """Raised for a date that is not YYYY-MM-DD or a range that ends before it starts."""


class DateNode:
    """One date in the tree, the baskets bought on it, and its left (earlier) and right (later) children."""

    def __init__(self, date: str):
        self.date = date
        self.baskets: list[int] = []
        self.left: DateNode | None = None
        self.right: DateNode | None = None

    def __repr__(self) -> str:
        return f"DateNode(date='{self.date}', baskets={len(self.baskets)})"


class BasketDateTree:
    """Binary search tree keyed by date. Insert, find and range search cost O(h) to reach the dates, where h is the
    tree's height: about log₂(n) for n dates when balanced, but n when dates are inserted in order (a chain)."""

    def __init__(self):
        self.root: DateNode | None = None
        self.dates = 0
        self.baskets = 0

    # ----- building ------------------------------------------------------------------------------

    def insert(self, date: str, basket_id: int) -> None:
        """Adds a basket under its date, making a new node if the date is new. Walks down from the root: O(h)."""
        self.check_date(date)
        self.baskets += 1
        if self.root is None:
            self.root = DateNode(date)
            self.root.baskets.append(basket_id)
            self.dates = 1
            return
        node = self.root
        while True:
            if date == node.date:
                node.baskets.append(basket_id)
                return
            if date < node.date:
                if node.left is None:
                    node.left = DateNode(date)
                    node = node.left
                    break
                node = node.left
            else:
                if node.right is None:
                    node.right = DateNode(date)
                    node = node.right
                    break
                node = node.right
        node.baskets.append(basket_id)
        self.dates += 1

    def build_balanced(self, pairs: list[tuple[str, int]]) -> None:
        """Replaces the tree with a balanced one from (date, basket ID) pairs: the dates are grouped and sorted, the
        middle date becomes the root and each half is built the same way, so the height is about log₂(n).
        O(R + n log n) for R pairs and n dates."""
        groups: dict[str, list[int]] = {}
        for date, basket_id in pairs:
            self.check_date(date)
            groups.setdefault(date, []).append(basket_id)
        ordered = sorted(groups)
        self.root, self.dates, self.baskets = None, len(ordered), len(pairs)
        if len(ordered) == 0:
            return
        # each stack entry: (lowest index, highest index, parent node, side of the parent)
        stack = [(0, len(ordered) - 1, None, "")]
        while stack:
            low, high, parent, side = stack.pop()
            if low > high:
                continue
            middle = (low + high) // 2
            node = DateNode(ordered[middle])
            node.baskets = groups[ordered[middle]]
            if parent is None:
                self.root = node
            elif side == "left":
                parent.left = node
            else:
                parent.right = node
            stack.append((low, middle - 1, node, "left"))
            stack.append((middle + 1, high, node, "right"))

    # ----- searching -----------------------------------------------------------------------------

    def find(self, date: str) -> list[int]:
        """Returns the baskets on one date (an empty list if none): O(h)."""
        self.check_date(date)
        node = self.root
        while node is not None:
            if date == node.date:
                return list(node.baskets)
            node = node.left if date < node.date else node.right
        return []

    def range_search(self, start: str, end: str) -> dict:
        """Returns {"baskets": every basket from start to end inclusive, oldest date first, "visited": nodes looked
        at}. An in-order walk that skips a left subtree when the node is already on or before `start` (everything
        there is earlier) and a right subtree when it is on or after `end`. O(h + m) for m dates in the range."""
        self.check_date(start)
        self.check_date(end)
        if end < start:
            raise DateTreeError(f"The range ends ({end}) before it starts ({start}).")
        found: list[int] = []
        visited = 0
        stack: list[DateNode] = []
        node = self.root
        while stack or node is not None:
            if node is not None:
                visited += 1
                stack.append(node)
                node = node.left if node.date > start else None
            else:
                node = stack.pop()
                if start <= node.date <= end:
                    found.extend(node.baskets)
                node = node.right if node.date < end else None
        return {"baskets": found, "visited": visited}

    def in_order(self) -> list[tuple[str, int]]:
        """Returns (date, number of baskets) for every date, oldest first: left → node → right, as in the lab's
        in-order traversal, but with a stack. O(n)."""
        result = []
        stack: list[DateNode] = []
        node = self.root
        while stack or node is not None:
            if node is not None:
                stack.append(node)
                node = node.left
            else:
                node = stack.pop()
                result.append((node.date, len(node.baskets)))
                node = node.right
        return result

    def height(self) -> int:
        """Returns the number of levels (0 for an empty tree), counted level by level with a queue: O(n)."""
        if self.root is None:
            return 0
        levels = 0
        queue = deque([self.root])
        while queue:
            levels += 1
            for _ in range(len(queue)):
                node = queue.popleft()
                for child in (node.left, node.right):
                    if child is not None:
                        queue.append(child)
        return levels

    # ----- input checks --------------------------------------------------------------------------

    def check_date(self, date: str) -> None:
        """Raises DateTreeError unless date is a real YYYY-MM-DD date. The length is checked too, because strptime
        accepts '2015-1-5', which would sort wrongly as text."""
        try:
            datetime.strptime(date, "%Y-%m-%d")
            if len(date) != 10:
                raise ValueError
        except (TypeError, ValueError):
            raise DateTreeError(f"'{date}' is not a date in YYYY-MM-DD form.") from None
