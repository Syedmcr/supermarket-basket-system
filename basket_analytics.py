"""Produces basket statistics with SQL and Python, optionally for one period (requirements R-3.9, R-4.1 to R-4.8).

A period is None (all data) or a (start, end) pair of YYYY-MM-DD texts, both ends included.
"""

from datetime import datetime

from association_miner import AssociationMiner
from basket_errors import BasketSystemError
from basket_repository import BasketRepository
from co_occurrence_graph import CoOccurrenceGraph
from database_manager import DatabaseManager
from ranking_heap import RankingHeap


class AnalyticsError(BasketSystemError):
    """Raised when a statistic is asked for with an invalid number or period."""


class BasketAnalytics:
    """Answers the brief's analytics questions about the baskets stored in the database."""

    MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
    WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")

    JOINED = """FROM basket_items
        JOIN transactions ON basket_items.transaction_id = transactions.transaction_id
        JOIN items ON basket_items.item_id = items.item_id"""

    def __init__(self, database: DatabaseManager):
        """Keeps the database connection for SQL and a repository for fetching records to build graphs."""
        self.connection = database.connection
        self.repository = BasketRepository(database)

    # ----- periods -------------------------------------------------------------------------------

    DAYS_IN_MONTH = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)  # January to December, in a normal year

    def month_period(self, year: int, month: int) -> tuple[str, str]:
        """Returns the period covering one month, from its first to its real last day (e.g. 2015-02-28), so every
        date in a period is a real date (D-63)."""
        self.check_year(year)
        if month < 1 or month > 12:
            raise AnalyticsError(f"The month must be between 1 and 12 (got {month}).")
        return f"{year:04d}-{month:02d}-01", f"{year:04d}-{month:02d}-{self.days_in_month(year, month):02d}"

    def days_in_month(self, year: int, month: int) -> int:
        """Returns how many days a month has. February has 29 in a leap year: a year divisible by 4, except
        century years, which must be divisible by 400 (so 2000 is a leap year and 1900 is not)."""
        if month == 2 and self.is_leap_year(year):
            return 29
        return self.DAYS_IN_MONTH[month - 1]

    def is_leap_year(self, year: int) -> bool:
        """True if the year has a 29 February."""
        return (year % 4 == 0 and year % 100 != 0) or year % 400 == 0

    def year_period(self, year: int) -> tuple[str, str]:
        """Returns the period covering one year."""
        self.check_year(year)
        return f"{year:04d}-01-01", f"{year:04d}-12-31"

    def where_period(self, period: tuple[str, str] | None) -> tuple[str, tuple]:
        """Returns the fixed WHERE text and its parameters for a period (empty for all data)."""
        if period is None:
            return "", ()
        if period[0] > period[1]:
            raise AnalyticsError(f"The period starts ({period[0]}) after it ends ({period[1]}).")
        return "WHERE transactions.transaction_date BETWEEN ? AND ?", period

    # ----- statistics ----------------------------------------------------------------------------

    def summary(self, period: tuple[str, str] | None = None) -> dict[str, int]:
        """Returns stored records, purchases (summed quantities), members, items and baskets (R-4.1)."""
        where, parameters = self.where_period(period)
        records, purchases = self.connection.execute(
            f"SELECT COUNT(*), SUM(basket_items.quantity) {self.JOINED} {where};", parameters).fetchone()
        baskets = self.connection.execute(f"SELECT COUNT(*) FROM transactions {where};", parameters).fetchone()[0]
        members = self.connection.execute(
            f"SELECT DISTINCT transactions.member_number FROM transactions {where};", parameters).fetchall()
        items = self.connection.execute(
            f"SELECT DISTINCT basket_items.item_id {self.JOINED} {where};", parameters).fetchall()
        return {"records": records, "purchases": purchases if purchases is not None else 0,
                "members": len(members), "items": len(items), "baskets": baskets}

    def item_frequency(self, k: int, most: bool = True, period: tuple[str, str] | None = None) -> list[tuple[str, int]]:
        """Returns the k most (or least) bought items as (item, total quantity) (R-4.2)."""
        self.check_k(k)
        where, parameters = self.where_period(period)
        direction = "DESC" if most else "ASC"  # fixed text, never user input
        return self.connection.execute(
            f"""SELECT items.item_name, SUM(basket_items.quantity) AS total {self.JOINED} {where}
                GROUP BY items.item_name ORDER BY total {direction}, items.item_name LIMIT ?;""",
            parameters + (k,)).fetchall()

    def member_activity(self, k: int, period: tuple[str, str] | None = None) -> list[tuple[int, int, int]]:
        """Returns the k most active members as (member, baskets, items bought), ranked by baskets then items (R-4.3)."""
        self.check_k(k)
        where, parameters = self.where_period(period)
        baskets = {member: count for member, count in self.connection.execute(
            f"SELECT member_number, COUNT(*) FROM transactions {where} GROUP BY member_number;", parameters)}
        items = {member: total for member, total in self.connection.execute(
            f"""SELECT transactions.member_number, SUM(basket_items.quantity) {self.JOINED} {where}
                GROUP BY transactions.member_number;""", parameters)}
        activity = [(member, baskets[member], items[member]) for member in baskets]
        return RankingHeap(activity, self.activity_key).take_best(k)

    def daily_activity(self, period: tuple[str, str] | None = None) -> list[tuple[str, int]]:
        """Returns (date, number of baskets) for every date with baskets, in date order (R-4.4)."""
        where, parameters = self.where_period(period)
        return self.connection.execute(
            f"""SELECT transaction_date, COUNT(*) FROM transactions {where}
                GROUP BY transaction_date ORDER BY transaction_date;""", parameters).fetchall()

    # ----- percentiles and concentration (D-76) ------------------------------------------------------

    def percentile(self, values: list, p: float) -> float:
        """The p-th percentile (0–100) by linear interpolation between ranks: position (n − 1) × p ÷ 100 in the
        sorted values, so the 50th is the median. O(n log n) for the sort."""
        if len(values) == 0:
            raise AnalyticsError("There are no values to take a percentile of.")
        if not 0 <= p <= 100:
            raise AnalyticsError(f"A percentile must be from 0 to 100 (got {p}).")
        ordered = sorted(values)
        position = (len(ordered) - 1) * p / 100
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower)

    def spread(self, values: list) -> dict:
        """Smallest, 25th, 50th (median), 75th, 90th and 99th percentiles, largest and mean of a list of numbers."""
        summary = {"min": min(values) if values else 0}
        for name, p in (("p25", 25), ("median", 50), ("p75", 75), ("p90", 90), ("p99", 99)):
            summary[name] = round(self.percentile(values, p), 2)
        summary.update({"max": max(values), "mean": round(sum(values) / len(values), 2)})
        return summary

    def size_and_trip_values(self, period: tuple[str, str] | None = None) -> tuple[list[int], list[int]]:
        """Every basket's size and every member's trips in the period, as two lists of numbers."""
        sizes = [size for size, count in self.basket_sizes(period).items() for _ in range(count)]
        trips = list(self.member_trips(period).values())
        return sizes, trips

    def concentration(self, values: list) -> dict:
        """How unevenly a total is shared (e.g. trips among members): the share held by the top 10%, 20% and 50%
        (at least one member each), the Gini coefficient — 0 if everyone has the same, near 1 if one has nearly
        all: G = Σ (2i − n − 1)·xᵢ ÷ (n·Σx) with the values sorted smallest first, i from 1 — and the Lorenz curve
        points (share of members, share of the total) from the smallest up. O(n log n)."""
        if len(values) == 0 or sum(values) == 0:
            raise AnalyticsError("There is nothing to measure the concentration of.")
        ascending = sorted(values)
        n, total = len(ascending), sum(ascending)
        result = {}
        for name, share in (("top10", 10), ("top20", 20), ("top50", 50)):
            count = max(1, round(n * share / 100))
            result[name] = round(100 * sum(ascending[n - count:]) / total, 1)
        result["gini"] = round(sum((2 * i - n - 1) * value for i, value in enumerate(ascending, start=1))
                               / (n * total), 3)
        running, curve = 0, [(0.0, 0.0)]
        for i, value in enumerate(ascending, start=1):
            running += value
            curve.append((i / n, running / total))
        result["lorenz"] = curve
        return result

    def worked_examples(self, first: str = "whole milk", second: str = "yogurt") -> dict:
        """The real numbers behind each Glossary term, for all data (D-82): a pair's measures, the habit score of
        `first`, the most unusual day, basket-size percentiles and how concentrated trips are."""
        graph = self.graph_for(None)
        forward, backward = graph.association(first, second), graph.association(second, first)
        either = graph.item_baskets[first] + graph.item_baskets[second] - forward["together"]
        habit = [row for row in self.repeat_purchases() if row["item"] == first][0]
        days = self.unusual_days()
        sizes, trips = self.size_and_trip_values()
        return {"baskets": graph.basket_total, "first": first, "second": second,
                "first_baskets": graph.item_baskets[first], "second_baskets": graph.item_baskets[second],
                "together": forward["together"], "support": forward["support"],
                "confidence": forward["confidence"], "confidence_back": backward["confidence"],
                "lift": forward["lift"], "jaccard": forward["together"] / either,
                "habit": habit, "day": days["unusual"][0], "mean": days["mean"], "std": days["std"],
                "sizes": self.spread(sizes), "concentration": {key: value for key, value in
                                                                self.concentration(trips).items() if key != "lorenz"}}

    def calendar_days(self, start: str, end: str) -> list[str]:
        """Every date from start to end inclusive (YYYY-MM-DD), month by month with days_in_month (D-63)."""
        days = []
        year, month = int(start[:4]), int(start[5:7])
        while f"{year}-{month:02d}" <= end[:7]:
            for day in range(1, self.days_in_month(year, month) + 1):
                date = f"{year}-{month:02d}-{day:02d}"
                if start <= date <= end:
                    days.append(date)
            year, month = (year + 1, 1) if month == 12 else (year, month + 1)
        return days

    def unusual_days(self, period: tuple[str, str] | None = None, threshold: float = 2.0) -> dict:
        """Days with far more or fewer baskets than normal (D-75). Every calendar day of the period counts, so a
        day with no baskets is 0. The mean and the standard deviation (population: √(Σ(x − mean)² ÷ n)) are worked
        out in plain Python, then each day's z-score = (baskets − mean) ÷ standard deviation; a day is unusual if
        |z| > threshold. With threshold 2, about 5% of days would be flagged if counts followed a normal curve.
        Returns the mean, standard deviation, days counted and the unusual days, the most unusual first."""
        if threshold <= 0:
            raise AnalyticsError(f"The threshold must be above 0 standard deviations (got {threshold}).")
        counts = dict(self.daily_activity(period))
        if len(counts) == 0:
            return {"mean": 0.0, "std": 0.0, "days": 0, "unusual": []}
        start, end = period if period is not None else (min(counts), max(counts))
        days = self.calendar_days(start, end)
        values = [counts.get(day, 0) for day in days]
        mean = sum(values) / len(values)
        std = (sum((value - mean) ** 2 for value in values) / len(values)) ** 0.5
        unusual = []
        for day, value in zip(days, values):
            z = (value - mean) / std if std > 0 else 0.0
            if abs(z) > threshold:
                unusual.append({"date": day, "baskets": value, "z": round(z, 2),
                                "kind": "busy" if z > 0 else "quiet",
                                "weekday": datetime.strptime(day, "%Y-%m-%d").strftime("%a")})
        unusual.sort(key=lambda row: (-abs(row["z"]), row["date"]))
        return {"mean": round(mean, 2), "std": round(std, 2), "days": len(days), "unusual": unusual}

    def monthly_activity(self, period: tuple[str, str] | None = None) -> list[tuple[str, int]]:
        """Returns (YYYY-MM, number of baskets) in month order, added up from the daily counts (R-4.4)."""
        months: dict[str, int] = {}
        for date, baskets in self.daily_activity(period):
            months[date[:7]] = months.get(date[:7], 0) + baskets
        return list(months.items())

    def basket_sizes(self, period: tuple[str, str] | None = None) -> dict[int, int]:
        """Returns {basket size: number of baskets}, where size is the number of different items (R-4.5)."""
        where, parameters = self.where_period(period)
        sizes: dict[int, int] = {}
        for (size,) in self.connection.execute(
                f"SELECT COUNT(*) {self.JOINED} {where} GROUP BY basket_items.transaction_id;", parameters):
            sizes[size] = sizes.get(size, 0) + 1
        return {size: sizes[size] for size in sorted(sizes)}

    def average_basket_size(self, period: tuple[str, str] | None = None) -> float:
        """Returns the average number of different items per basket, to 2 decimals (0.0 if there are no baskets)."""
        sizes = self.basket_sizes(period)
        baskets = sum(sizes.values())
        if baskets == 0:
            return 0.0
        return round(sum(size * count for size, count in sizes.items()) / baskets, 2)

    def activity_key(self, row: tuple[int, int, int]) -> tuple[int, int, int]:
        """Ranking key for a (member, baskets, items) row: most baskets, then most items, then lowest member number."""
        return (-row[1], -row[2], row[0])

    def summarise_records(self, records: list[dict], k: int) -> dict:
        """Summarises any list of records, e.g. a filtered search result: counts, the k most bought items and
        the k most active members, using the same rules as the SQL statistics (R-4.8 applied to R-4.1–R-4.3)."""
        self.check_k(k)
        units: dict[str, int] = {}
        member_baskets: dict[int, set] = {}
        member_items: dict[int, int] = {}
        for record in records:
            units[record["item"]] = units.get(record["item"], 0) + record["quantity"]
            member_baskets.setdefault(record["member_number"], set()).add(record["basket_id"])
            member_items[record["member_number"]] = member_items.get(record["member_number"], 0) + record["quantity"]
        activity = [(member, len(baskets), member_items[member]) for member, baskets in member_baskets.items()]
        return {"records": len(records), "purchases": sum(units.values()), "members": len(member_baskets),
                "items": len(units), "baskets": len(set([record["basket_id"] for record in records])),
                "top_items": RankingHeap(list(units.items()), lambda pair: (-pair[1], pair[0])).take_best(k),
                "top_members": RankingHeap(activity, self.activity_key).take_best(k)}

    def member_profile(self, member_number: int) -> dict:
        """Returns a short profile of one member: trips, items bought, first and last visit (YYYY-MM-DD) and their
        three most-bought items, or zeros and None if the member has no baskets."""
        records = self.repository.search(member_text=str(member_number))[0]
        summary = self.summarise_records(records, 3)
        dates = sorted([record["date"] for record in records])
        return {"member_number": member_number, "trips": summary["baskets"], "items_bought": summary["purchases"],
                "first_visit": dates[0] if dates else None, "last_visit": dates[-1] if dates else None,
                "top_items": [item for item, _ in summary["top_items"]]}

    # ----- Statistics page: comparison, item lookup, patterns and insights ----------------------

    def previous_period(self, period: tuple[str, str] | None) -> tuple[tuple[str, str], str] | None:
        """Returns (the period before, its label) for a whole month or whole year, e.g. March 2015 gives
        February 2015 and January 2015 gives December 2014. Other periods return None, because working out
        "the same length of time before" a date range needs date arithmetic the course materials do not cover."""
        if period is None:
            return None
        start, end = period
        year, month = int(start[:4]), int(start[5:7])
        if start[5:] == "01-01" and end == f"{year:04d}-12-31":
            return self.year_period(year - 1), f"{year - 1}"
        if (start, end) == self.month_period(year, month):  # a whole month, ending on its real last day
            if month == 1:
                year, month = year - 1, 13
            return self.month_period(year, month - 1), f"{self.MONTH_NAMES[month - 2]} {year}"
        return None

    def key_figures(self, period: tuple[str, str] | None = None) -> dict:
        """Returns the headline figures: baskets, members, units bought, average basket size and trips per member."""
        summary = self.summary(period)
        trips = round(summary["baskets"] / summary["members"], 2) if summary["members"] > 0 else 0.0
        return {"baskets": summary["baskets"], "members": summary["members"], "units": summary["purchases"],
                "average_basket": self.average_basket_size(period), "trips_per_member": trips}

    def baskets_per_item(self, period: tuple[str, str] | None = None) -> dict[str, int]:
        """Returns {item: number of baskets containing it} (each item appears once per basket, so rows = baskets)."""
        where, parameters = self.where_period(period)
        return {item: count for item, count in self.connection.execute(
            f"SELECT items.item_name, COUNT(*) {self.JOINED} {where} GROUP BY items.item_name;", parameters)}

    def item_detail(self, item: str, period: tuple[str, str] | None = None) -> dict:
        """Returns one item's units bought, baskets containing it, share of all baskets (%), its rank by units
        among the items bought in the period, and its units per month."""
        ranking = self.item_frequency(100000, True, period)
        names = [name for name, _ in ranking]
        rank = names.index(item) + 1 if item in names else None
        baskets = self.baskets_per_item(period).get(item, 0)
        total_baskets = self.summary(period)["baskets"]
        where, parameters = self.where_period(period)
        where = (where + " AND" if where else "WHERE") + " items.item_name = ?"
        months: dict[str, int] = {}
        for date, units in self.connection.execute(
                f"""SELECT transactions.transaction_date, SUM(basket_items.quantity) {self.JOINED} {where}
                    GROUP BY transactions.transaction_date ORDER BY transactions.transaction_date;""",
                parameters + (item,)):
            months[date[:7]] = months.get(date[:7], 0) + units
        return {"item": item, "units": ranking[rank - 1][1] if rank else 0, "baskets": baskets,
                "share": round(100 * baskets / total_baskets, 1) if total_baskets > 0 else 0.0,
                "rank": rank, "items_in_period": len(names), "monthly": list(months.items())}

    def trips_distribution(self, period: tuple[str, str] | None = None) -> dict[int, int]:
        """Returns {number of trips: number of members who made that many trips} in the period."""
        where, parameters = self.where_period(period)
        counts: dict[int, int] = {}
        for _, trips in self.connection.execute(
                f"SELECT member_number, COUNT(*) FROM transactions {where} GROUP BY member_number;", parameters):
            counts[trips] = counts.get(trips, 0) + 1
        return {trips: counts[trips] for trips in sorted(counts)}

    def weekday_activity(self, period: tuple[str, str] | None = None) -> list[tuple[str, int]]:
        """Returns (day of the week, number of baskets) from Monday to Sunday."""
        totals = {day: 0 for day in self.WEEKDAYS}
        for date, baskets in self.daily_activity(period):
            totals[datetime.strptime(date, "%Y-%m-%d").strftime("%a")] += baskets
        return list(totals.items())

    def busiest_and_quietest(self, period: tuple[str, str] | None = None) -> dict:
        """Returns the busiest and quietest day (date, baskets), and month when the period covers two or more
        months. Ties go to the earliest date. Empty periods return None for each."""
        days, months = self.daily_activity(period), self.monthly_activity(period)
        if len(days) == 0:
            return {"busiest_day": None, "quietest_day": None, "busiest_month": None, "quietest_month": None}
        several_months = len(months) >= 2
        return {"busiest_day": sorted(days, key=lambda row: (-row[1], row[0]))[0],
                "quietest_day": sorted(days, key=lambda row: (row[1], row[0]))[0],
                "busiest_month": sorted(months, key=lambda row: (-row[1], row[0]))[0] if several_months else None,
                "quietest_month": sorted(months, key=lambda row: (row[1], row[0]))[0] if several_months else None}

    def insights(self, period: tuple[str, str] | None = None) -> list[str]:
        """Returns three plain-English sentences that sum up the period (empty if it has no baskets)."""
        total_baskets = self.summary(period)["baskets"]
        if total_baskets == 0:
            return []
        per_item = self.baskets_per_item(period)
        top_item = sorted(per_item.items(), key=lambda pair: (-pair[1], pair[0]))[0]
        busiest = self.busiest_and_quietest(period)["busiest_day"]
        sizes = self.basket_sizes(period)
        common_size = sorted(sizes.items(), key=lambda pair: (-pair[1], pair[0]))[0]
        busiest_date = datetime.strptime(busiest[0], "%Y-%m-%d").strftime("%a %d %b %Y")
        return [f"{top_item[0].capitalize()} was in {100 * top_item[1] / total_baskets:.1f}% of baskets "
                f"— the most of any item.",
                f"The busiest day was {busiest_date} with {busiest[1]} baskets.",
                f"Most baskets ({100 * common_size[1] / total_baskets:.0f}%) had exactly {common_size[0]} different "
                f"item{'s' if common_size[0] != 1 else ''}."]

    # ----- Charts page: year-on-year comparison and item trends ---------------------------------

    def compare_years(self, first: int, second: int) -> list[tuple[str, int, int]]:
        """Returns (month name, baskets in the first year, baskets in the second year) for January to December,
        so two years can be drawn on the same axis. Months without baskets count as 0."""
        counts = []
        for year in (first, second):
            months = {month: baskets for month, baskets in self.monthly_activity(self.year_period(year))}
            counts.append([months.get(f"{year:04d}-{number:02d}", 0) for number in range(1, 13)])
        return [(self.MONTH_NAMES[i], counts[0][i], counts[1][i]) for i in range(12)]

    def item_trends(self, items: list[str], period: tuple[str, str] | None = None) -> list[dict]:
        """Returns one row per month in the period, {"Month": "YYYY-MM", item: units bought, ...}, for one to
        five items, with 0 where an item was not bought that month."""
        if len(items) < 1 or len(items) > 5:
            raise AnalyticsError(f"Choose between 1 and 5 items to compare (got {len(items)}).")
        rows = [{"Month": month} for month, _ in self.monthly_activity(period)]
        for item in items:
            units = {month: total for month, total in self.item_detail(item, period)["monthly"]}
            for row in rows:
                row[item] = units.get(row["Month"], 0)
        return rows

    def graph_for(self, period: tuple[str, str] | None = None) -> CoOccurrenceGraph:
        """Builds the co-occurrence graph from the records in the period, for filtered pairs and
        'also bought' insights (R-4.6, R-4.7)."""
        where, parameters = self.where_period(period)
        graph = CoOccurrenceGraph()
        graph.add_records(self.repository.run_record_query(where, parameters))
        return graph

    def miner_for(self, period: tuple[str, str] | None = None, min_baskets: int = 10) -> AssociationMiner:
        """Runs Apriori on the records in the period and returns the miner with its levels and counts (D-67)."""
        where, parameters = self.where_period(period)
        miner = AssociationMiner(self.repository.run_record_query(where, parameters), min_baskets)
        miner.mine()
        return miner

    # ----- member segments (D-68) -----------------------------------------------------------------

    def member_figures(self, period: tuple[str, str] | None = None) -> tuple[list[dict], str | None]:
        """Returns each member's trips, last trip date, units bought and average different items per trip in the
        period, and the period's last basket date (None if there are no baskets), which recency is measured from."""
        where, parameters = self.where_period(period)
        members = [{"member": member, "trips": trips, "last_date": last, "units": units,
                    "average_basket": round(rows / trips, 2)}
                   for member, trips, last, units, rows in self.connection.execute(
                       f"""SELECT transactions.member_number, COUNT(DISTINCT transactions.transaction_id),
                                  MAX(transactions.transaction_date), SUM(basket_items.quantity), COUNT(*)
                           {self.JOINED} {where} GROUP BY transactions.member_number
                           ORDER BY transactions.member_number;""", parameters)]
        end = max((row["last_date"] for row in members), default=None)
        return members, end

    LEADERBOARDS = {"Trips": ("trips", "shopping trips in the period"),
                    "Lifetime (days)": ("lifetime_days", "days from the first trip to the last"),
                    "Variety (%)": ("variety", "different items as a share of units bought: 100% = never the same "
                                               "item twice"),
                    "Loyalty (%)": ("loyalty", "share of trips that include the member's favourite item")}

    def member_habits(self, period: tuple[str, str] | None = None) -> list[dict]:
        """Each member's trips, first and last trip, lifetime in days, units, different items, variety (different
        items ÷ units, %), favourite item (most trips; ties alphabetical) and loyalty (share of trips with the
        favourite, %). One SQL query; O(R) for R records (D-74)."""
        where, parameters = self.where_period(period)
        members: dict[int, dict] = {}
        for member, basket, date, item, quantity in self.connection.execute(
                f"""SELECT transactions.member_number, transactions.transaction_id, transactions.transaction_date,
                           items.item_name, basket_items.quantity {self.JOINED} {where};""", parameters):
            row = members.setdefault(member, {"baskets": set(), "dates": [], "units": 0, "items": {}})
            if basket not in row["baskets"]:
                row["baskets"].add(basket)
                row["dates"].append(date)
            row["units"] += quantity
            row["items"][item] = row["items"].get(item, 0) + 1  # an item appears once per basket: trips with it
        habits = []
        for member in sorted(members):
            row = members[member]
            first, last = min(row["dates"]), max(row["dates"])
            favourite = min(row["items"], key=lambda item: (-row["items"][item], item))
            trips = len(row["baskets"])
            habits.append({"member": member, "trips": trips, "first_date": first, "last_date": last,
                           "lifetime_days": self.days_between(first, last), "units": row["units"],
                           "different_items": len(row["items"]),
                           "variety": round(100 * len(row["items"]) / row["units"], 1),
                           "favourite": favourite, "favourite_trips": row["items"][favourite],
                           "loyalty": round(100 * row["items"][favourite] / trips, 1)})
        return habits

    def leaderboard(self, habits: list[dict], measure: str, k: int = 10, min_trips: int = 1) -> list[dict]:
        """The top k members on one LEADERBOARDS measure among those with at least min_trips trips, picked with
        the RankingHeap: heapify O(M), then k pops O(k log M), instead of sorting all M members (O(M log M)). Ties
        go to more trips, then the lower member number."""
        self.check_k(k)
        if measure not in self.LEADERBOARDS:
            raise AnalyticsError(f"There is no leaderboard called '{measure}'.")
        key_name = self.LEADERBOARDS[measure][0]
        eligible = [row for row in habits if row["trips"] >= min_trips]
        heap = RankingHeap(eligible, lambda row: (-row[key_name], -row["trips"], row["member"]))
        return heap.take_best(k)

    def group_items(self, members: set, period: tuple[str, str] | None = None, k: int = 5, by_ratio: bool = False,
                    min_baskets: int = 10) -> list[dict]:
        """The k items in the largest share of a group of members' baskets, with the share among everyone's
        baskets and their ratio (above 1: the group buys it more than members in general). With by_ratio, ranks by
        the ratio instead — the items most typical of the group — counting only items in at least min_baskets of
        the group's baskets, so one or two purchases cannot top the list. Ties by name."""
        self.check_k(k)
        where, parameters = self.where_period(period)
        group_baskets, all_baskets = set(), set()
        group_counts: dict[str, int] = {}
        all_counts: dict[str, int] = {}
        for member, basket, item in self.connection.execute(
                f"SELECT transactions.member_number, transactions.transaction_id, items.item_name {self.JOINED} "
                f"{where};", parameters):
            all_baskets.add(basket)
            all_counts[item] = all_counts.get(item, 0) + 1
            if member in members:
                group_baskets.add(basket)
                group_counts[item] = group_counts.get(item, 0) + 1
        if len(group_baskets) == 0:
            return []
        rows = []
        for item, count in group_counts.items():
            share = 100 * count / len(group_baskets)
            overall = 100 * all_counts[item] / len(all_baskets)
            if by_ratio and count < min_baskets:
                continue
            rows.append({"item": item, "baskets": count, "share": round(share, 1), "overall": round(overall, 1),
                         "ratio": round(share / overall, 2)})
        rows.sort(key=lambda row: (-row["ratio" if by_ratio else "share"], row["item"]))
        return rows[:k]

    # ----- repeat purchases (D-65) ----------------------------------------------------------------

    def purchase_dates(self, period: tuple[str, str] | None = None) -> dict[tuple[int, str], list[str]]:
        """Returns {(member, item): the dates they bought it, oldest first}. A member has one basket per date (D-63)
        and an item appears once per basket, so each date is listed once."""
        where, parameters = self.where_period(period)
        dates: dict[tuple[int, str], list[str]] = {}
        for member, item, date in self.connection.execute(
                f"""SELECT transactions.member_number, items.item_name, transactions.transaction_date {self.JOINED}
                    {where} ORDER BY transactions.member_number, items.item_name, transactions.transaction_date;""",
                parameters):
            dates.setdefault((member, item), []).append(date)
        return dates

    def member_trips(self, period: tuple[str, str] | None = None) -> dict[int, int]:
        """Returns {member: number of trips (baskets)} in the period."""
        where, parameters = self.where_period(period)
        return {member: trips for member, trips in self.connection.execute(
            f"SELECT member_number, COUNT(*) FROM transactions {where} GROUP BY member_number;", parameters)}

    def repeat_purchases(self, period: tuple[str, str] | None = None, min_buyers: int = 1) -> list[dict]:
        """For each item bought by at least `min_buyers` members: how many members bought it, how many of those
        bought it again on a later trip, the repeat rate, the rate expected by chance, the habit score (actual ÷
        expected) and the median days between one purchase of it and the next. Highest habit score first.

        Only buyers with two or more trips could buy again, so the rates count only them. The rate expected by
        chance assumes each trip includes the item with probability p (its share of all baskets in the period):
        a buyer with n trips who bought it at least once bought it at least twice with probability
        (1 - (1-p)^n - n·p·(1-p)^(n-1)) / (1 - (1-p)^n). A habit score above 1 means members come back for the item
        more often than its popularity alone explains. O(R) for R records, plus O(B) per item for its B buyers."""
        if min_buyers < 1:
            raise AnalyticsError(f"The fewest buyers must be 1 or more (got {min_buyers}).")
        trips = self.member_trips(period)
        total_baskets = sum(trips.values())
        baskets_with = self.baskets_per_item(period)
        per_item: dict[str, dict] = {}
        for (member, item), dates in self.purchase_dates(period).items():
            row = per_item.setdefault(item, {"buyers": 0, "could_repeat": 0, "bought_again": 0, "expected": 0.0,
                                             "gaps": []})
            row["buyers"] += 1
            if trips[member] < 2:
                continue
            row["could_repeat"] += 1
            row["expected"] += self.chance_of_repeat(baskets_with[item] / total_baskets, trips[member])
            if len(dates) >= 2:
                row["bought_again"] += 1
                for earlier, later in zip(dates, dates[1:]):
                    row["gaps"].append(self.days_between(earlier, later))
        results = []
        for item, row in per_item.items():
            if row["buyers"] < min_buyers:
                continue
            rate = 100 * row["bought_again"] / row["could_repeat"] if row["could_repeat"] > 0 else 0.0
            expected = 100 * row["expected"] / row["could_repeat"] if row["could_repeat"] > 0 else 0.0
            results.append({"item": item, "buyers": row["buyers"], "could_repeat": row["could_repeat"],
                            "bought_again": row["bought_again"], "repeat_rate": round(rate, 1),
                            "expected_rate": round(expected, 1),
                            "habit": round(rate / expected, 2) if expected > 0 else 0.0,
                            "median_days": self.median(row["gaps"])})
        results.sort(key=lambda row: (-row["habit"], -row["bought_again"], row["item"]))
        return results

    def repeat_summary(self, period: tuple[str, str] | None = None) -> dict:
        """Headline repeat figures: (member, item) pairs, how many were bought on more than one trip and their
        share, members who bought any item again, and the median days between buying the same item twice."""
        pairs, repeated, members, gaps = 0, 0, set(), []
        for (member, _), dates in self.purchase_dates(period).items():
            pairs += 1
            if len(dates) >= 2:
                repeated += 1
                members.add(member)
                for earlier, later in zip(dates, dates[1:]):
                    gaps.append(self.days_between(earlier, later))
        return {"pairs": pairs, "repeated_pairs": repeated,
                "repeated_share": round(100 * repeated / pairs, 1) if pairs > 0 else 0.0,
                "members_repeating": len(members), "members": len(self.member_trips(period)),
                "median_days": self.median(gaps)}

    def repeat_findings(self, rows: list[dict]) -> list[str]:
        """Plain-English findings from repeat_purchases() rows: the strongest habit, the item bought again most
        often, and whether the most-bought item is re-bought more than chance."""
        if len(rows) == 0:
            return ["No item has enough buyers to compare. Lower the fewest buyers."]
        habit = max(rows, key=lambda row: (row["habit"], row["bought_again"]))
        most_again = max(rows, key=lambda row: (row["bought_again"], row["habit"]))
        most_bought = max(rows, key=lambda row: (row["buyers"], row["bought_again"]))
        findings = [f"Strongest habit: {habit['item']} — {habit['repeat_rate']}% of its buyers bought it again, "
                    f"{habit['habit']:.2f}× the {habit['expected_rate']}% expected by chance "
                    f"({habit['bought_again']} of {habit['could_repeat']} members, so treat small numbers with care).",
                    f"Bought again by the most members: {most_again['item']} ({most_again['bought_again']:,} members)."]
        if most_bought["habit"] > 1:
            verdict = "more often than its popularity alone explains"
        else:
            verdict = "no more often than its popularity alone explains: its repeats are mostly chance"
        findings.append(f"{most_bought['item'].capitalize()}, bought by the most members, is re-bought "
                        f"{most_bought['repeat_rate']}% vs {most_bought['expected_rate']}% by chance — {verdict}.")
        return findings

    def chance_of_repeat(self, p: float, n: int) -> float:
        """The chance that a member with n trips bought an item on two or more of them, given they bought it at
        least once, when each trip includes it with probability p (see repeat_purchases)."""
        at_least_once = 1 - (1 - p) ** n
        if at_least_once == 0:
            return 0.0
        exactly_once = n * p * (1 - p) ** (n - 1)
        return (at_least_once - exactly_once) / at_least_once

    def days_between(self, earlier: str, later: str) -> int:
        """Days from one YYYY-MM-DD date to a later one (subtracting two datetimes, as on the Load data page)."""
        return (datetime.strptime(later, "%Y-%m-%d") - datetime.strptime(earlier, "%Y-%m-%d")).days

    def median(self, values: list) -> float | None:
        """The middle value of a list (the average of the two middle values for an even count); None if empty."""
        if len(values) == 0:
            return None
        ordered = sorted(values)
        middle = len(ordered) // 2
        if len(ordered) % 2 == 1:
            return ordered[middle]
        return (ordered[middle - 1] + ordered[middle]) / 2

    # ----- AI-ready export ------------------------------------------------------------------------

    def basket_item_matrix(self, period: tuple[str, str] | None = None) -> tuple[list[str], list[list]]:
        """Returns the baskets as a table for machine learning (D-58): one row per basket (oldest first), one column
        per item bought in the period (A–Z), and 1 if the basket holds the item or 0 if not ("one-hot" encoding).
        This is the usual input for association-rule mining (e.g. Apriori) and recommender models. O(B × I) for
        B baskets and I items."""
        where, parameters = self.where_period(period)
        baskets = {}
        for record in self.repository.run_record_query(where, parameters):
            baskets.setdefault(record["basket_id"], set()).add(record["item"])
        items = sorted({item for bought in baskets.values() for item in bought})
        rows = [[basket_id] + [1 if item in bought else 0 for item in items] for basket_id, bought in baskets.items()]
        return ["basket_id"] + items, rows

    # ----- input checks --------------------------------------------------------------------------

    def check_k(self, k: int) -> None:
        """Raises AnalyticsError if a 'how many to show' number is below 1."""
        if k < 1:
            raise AnalyticsError(f"The number of rows to show must be 1 or more (got {k}).")

    def check_year(self, year: int) -> None:
        """Raises AnalyticsError if a year is not a positive four-digit-or-fewer number."""
        if year < 1 or year > 9999:
            raise AnalyticsError(f"The year must be between 1 and 9999 (got {year}).")
