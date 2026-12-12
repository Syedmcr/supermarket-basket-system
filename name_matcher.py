"""Suggests the item names a misspelt search probably meant, by edit distance (R-3.6, R-5; design D-72,
exception E-12).

The edit distance between two words is the fewest single-letter changes — insert, delete, replace, or swap two
letters next to each other — that turn one into the other: "cofee" → "coffee" is 1 and "mlik" → "milk" is 1 (a
swap, the most common typing slip). It is worked out with dynamic programming: a table where cell (i, j) holds the
distance between the first i letters of one word and the first j letters of the other, each cell built from the
cells before it (the "optimal string alignment" distance). Only the last two rows are kept, so it costs O(m·n)
time and O(n) memory for words of m and n letters.
"""

from basket_errors import BasketSystemError


class MatchError(BasketSystemError):
    """Raised for a bad number of suggestions."""


class NameMatcher:
    """Finds the closest item names to a piece of text."""

    def __init__(self, names: list[str]):
        """Keeps the names to search, in lower case."""
        self.names = sorted(set(name.lower() for name in names))

    def edit_distance(self, first: str, second: str) -> int:
        """The fewest inserts, deletes, replacements and swaps of neighbouring letters that turn `first` into
        `second` (dynamic programming)."""
        before: list[int] = []                    # the row two letters back, for swaps
        previous = list(range(len(second) + 1))  # distance from "" to each start of `second`
        for i in range(1, len(first) + 1):
            current = [i] + [0] * len(second)  # distance from the first i letters to ""
            for j in range(1, len(second) + 1):
                replace = previous[j - 1] + (0 if first[i - 1] == second[j - 1] else 1)
                current[j] = min(previous[j] + 1,      # delete a letter of `first`
                                 current[j - 1] + 1,   # insert a letter of `second`
                                 replace)              # keep or replace
                if i > 1 and j > 1 and first[i - 1] == second[j - 2] and first[i - 2] == second[j - 1]:
                    current[j] = min(current[j], before[j - 2] + 1)  # swap two neighbouring letters
            before, previous = previous, current
        return previous[len(second)]

    def allowed(self, text: str) -> int:
        """The largest distance still worth suggesting: about one mistake per three letters, at least one."""
        return max(1, len(text) // 3)

    def distance_to(self, text: str, name: str) -> int:
        """The distance from the text to the whole name or to its closest word, so "mlik" is close to "whole milk"
        and "yoghurt" to "yogurt". Words are split on spaces and slashes ("rolls/buns")."""
        words = name.replace("/", " ").replace("-", " ").split()
        return min([self.edit_distance(text, name)] + [self.edit_distance(text, word) for word in words])

    def contains(self, text: str) -> bool:
        """True if any name contains the text, so the search already finds something and needs no suggestion."""
        text = text.strip().lower()
        return any(text in name for name in self.names)

    def suggest(self, text: str, k: int = 3) -> list[tuple[str, int]]:
        """Up to k (name, distance) pairs within the allowed distance, closest first; ties go to the name whose
        whole text is closer, then alphabetical. Empty for blank text. O(N·m·n) for N names."""
        if not isinstance(k, int) or k < 1:
            raise MatchError(f"The number of suggestions must be a whole number of 1 or more (got {k}).")
        text = text.strip().lower()
        if text == "":
            return []
        limit = self.allowed(text)
        close = [(name, self.distance_to(text, name)) for name in self.names]
        close = [(name, distance) for name, distance in close if distance <= limit]
        close.sort(key=lambda pair: (pair[1], self.edit_distance(text, pair[0]), pair[0]))
        return close[:k]
