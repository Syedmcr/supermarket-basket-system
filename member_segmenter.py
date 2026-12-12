"""Sorts members into segments by how recently they shopped, how often, and how much they buy per trip
(R-4; design D-68).

The rules are checked in order and the first that fits decides the segment, so every member is in exactly one:
1. One-visit  — a single trip in the period (too little to judge anything else).
2. Lapsed     — no trip in the last `lapsed_days` days of the period (whatever they did before).
3. Regulars   — at least `regular_trips` trips.
4. Big-basket — at least `big_basket` different items per trip on average.
5. Occasional — everyone else.
The thresholds are plain numbers the user can change, so each member's segment can be explained in one sentence.
"""

from datetime import datetime

from basket_errors import BasketSystemError


class SegmentError(BasketSystemError):
    """Raised for a threshold that makes no sense or member figures that are missing a value."""


class MemberSegmenter:
    """Rule-based member segments from trips, recency and average basket size."""

    SEGMENTS = ("Regulars", "Big-basket", "Occasional", "Lapsed", "One-visit")
    DESCRIPTIONS = {"Regulars": "shop often and recently — keep them",
                    "Big-basket": "come less often but buy a lot each time — worth a bigger-basket offer",
                    "Occasional": "shop now and then with ordinary baskets — the middle of the customer base",
                    "Lapsed": "have not shopped for a long time — a win-back offer",
                    "One-visit": "came once — a second-visit offer"}

    def __init__(self, regular_trips: int = 6, lapsed_days: int = 365, big_basket: float = 3.5):
        """Keeps the three thresholds after checking them."""
        if not isinstance(regular_trips, int) or regular_trips < 2:
            raise SegmentError(f"Regulars need a whole number of 2 or more trips (got {regular_trips}).")
        if not isinstance(lapsed_days, int) or lapsed_days < 1:
            raise SegmentError(f"Lapsed needs a whole number of 1 or more days (got {lapsed_days}).")
        if not isinstance(big_basket, (int, float)) or big_basket <= 1:
            raise SegmentError(f"A big basket must average more than 1 item (got {big_basket}).")
        self.regular_trips = regular_trips
        self.lapsed_days = lapsed_days
        self.big_basket = big_basket

    def segment_of(self, trips: int, days_since: int, average_basket: float) -> str:
        """The segment for one member's figures: the first rule in the module's list that fits."""
        if trips == 1:
            return "One-visit"
        if days_since >= self.lapsed_days:
            return "Lapsed"
        if trips >= self.regular_trips:
            return "Regulars"
        if average_basket >= self.big_basket:
            return "Big-basket"
        return "Occasional"

    def segment(self, members: list[dict], end_date: str) -> list[dict]:
        """Adds "days_since" (days from the member's last trip to end_date, the period's last basket) and
        "segment" to a copy of each member's figures ("member", "trips", "last_date", "average_basket")."""
        try:
            end = datetime.strptime(end_date, "%Y-%m-%d")
            result = []
            for figures in members:
                row = dict(figures)
                row["days_since"] = (end - datetime.strptime(figures["last_date"], "%Y-%m-%d")).days
                row["segment"] = self.segment_of(figures["trips"], row["days_since"], figures["average_basket"])
                result.append(row)
        except (KeyError, TypeError, ValueError) as error:
            raise SegmentError(f"Member figures need trips, last_date and average_basket, with dates as "
                               f"YYYY-MM-DD ({error}).") from None
        return result

    def reason(self, row: dict) -> str:
        """One sentence explaining a segmented member's segment."""
        if row["segment"] == "One-visit":
            return "Shopped once in the period."
        if row["segment"] == "Lapsed":
            return f"Last trip {row['days_since']} days before the period's end (≥ {self.lapsed_days})."
        if row["segment"] == "Regulars":
            return f"{row['trips']} trips (≥ {self.regular_trips}) and shopped in the last {self.lapsed_days} days."
        if row["segment"] == "Big-basket":
            return (f"{row['average_basket']:.1f} items per trip (≥ {self.big_basket}) with {row['trips']} trips "
                    f"(< {self.regular_trips}).")
        return (f"{row['trips']} trips (< {self.regular_trips}), {row['average_basket']:.1f} items per trip "
                f"(< {self.big_basket}), shopped in the last {self.lapsed_days} days.")

    def profiles(self, segmented: list[dict]) -> list[dict]:
        """One row per segment, in SEGMENTS order: members, share of members (%), average trips, average items per
        trip, median days since the last trip, and the share of all trips (%) the segment made."""
        total_members = len(segmented)
        total_trips = sum(row["trips"] for row in segmented)
        rows = []
        for name in self.SEGMENTS:
            members = [row for row in segmented if row["segment"] == name]
            count = len(members)
            trips = sum(row["trips"] for row in members)
            rows.append({"segment": name, "members": count,
                         "share": round(100 * count / total_members, 1) if total_members > 0 else 0.0,
                         "average_trips": round(trips / count, 2) if count > 0 else 0.0,
                         "average_basket": round(sum(row["average_basket"] for row in members) / count, 2)
                         if count > 0 else 0.0,
                         "median_days_since": self.median([row["days_since"] for row in members]),
                         "trip_share": round(100 * trips / total_trips, 1) if total_trips > 0 else 0.0})
        return rows

    def median(self, values: list) -> float | None:
        """The middle value (the average of the two middle values for an even count); None if empty."""
        if len(values) == 0:
            return None
        ordered = sorted(values)
        middle = len(ordered) // 2
        return ordered[middle] if len(ordered) % 2 == 1 else (ordered[middle - 1] + ordered[middle]) / 2
