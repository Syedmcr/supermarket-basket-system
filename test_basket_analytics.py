"""Unit tests for BasketAnalytics. Run from the project folder: python -m unittest test_basket_analytics -v

Expected values were computed independently in Python from the cleaned records (see BUILD_LOG, D-28).
"""

import unittest
from datetime import datetime

from basket_analytics import AnalyticsError, BasketAnalytics
from data_cleaner import DataCleaner
from data_loader import DataLoader
from database_manager import DatabaseManager

REAL_DATABASE = DatabaseManager(":memory:")
REAL_DATABASE.create_tables()
REAL_DATABASE.load_records(DataCleaner().clean(DataLoader("data/Supermarket_dataset_PAI.csv").load()))
REAL = BasketAnalytics(REAL_DATABASE)
REAL_DATABASE_RECORDS = REAL.repository.get_all_records()
MARCH_2015 = REAL.month_period(2015, 3)
YEAR_2014 = REAL.year_period(2014)
NO_DATA = ("2020-01-01", "2020-12-31")


class AnalyticsTestCase(unittest.TestCase):
    """Adds a helper for checking that an action raises AnalyticsError with the expected message."""

    def assert_analytics_error(self, action, expected_text: str):
        """Calls action() and asserts it raises AnalyticsError whose message contains expected_text."""
        message = ""
        try:
            action()
        except AnalyticsError as error:
            message = str(error)
        self.assertTrue(expected_text in message, f"Expected '{expected_text}' in the error message, got '{message}'")


class TestPeriods(AnalyticsTestCase):
    """Checks how months and years become date ranges."""

    def test_month_period(self):
        self.assertEqual(REAL.month_period(2015, 3), ("2015-03-01", "2015-03-31"))

    def test_every_month_ends_on_its_real_last_day(self):
        ends = [REAL.month_period(2015, month)[1][-2:] for month in range(1, 13)]
        self.assertEqual(ends, ["31", "28", "31", "30", "31", "30", "31", "31", "30", "31", "30", "31"])

    def test_february_in_leap_years(self):
        self.assertEqual(REAL.month_period(2016, 2), ("2016-02-01", "2016-02-29"))
        self.assertEqual(REAL.month_period(2000, 2)[1], "2000-02-29")  # divisible by 400: leap
        self.assertEqual(REAL.month_period(1900, 2)[1], "1900-02-28")  # century not divisible by 400: not leap
        self.assertEqual(REAL.month_period(2015, 2)[1], "2015-02-28")

    def test_month_end_is_a_real_date_and_includes_the_last_day(self):
        start, end = REAL.month_period(2015, 4)
        self.assertEqual(datetime.strptime(end, "%Y-%m-%d").day, 30)
        self.assertEqual(REAL.summary((start, end))["baskets"], REAL.summary(("2015-04-01", "2015-04-30"))["baskets"])
        self.assertTrue(REAL.summary(("2015-04-30", end))["baskets"] > 0)  # the last day itself is counted

    def test_year_period(self):
        self.assertEqual(REAL.year_period(2014), ("2014-01-01", "2014-12-31"))

    def test_month_boundaries(self):
        self.assertEqual(REAL.month_period(2015, 1)[0], "2015-01-01")
        self.assertEqual(REAL.month_period(2015, 12)[1], "2015-12-31")
        self.assert_analytics_error(lambda: REAL.month_period(2015, 0), "between 1 and 12")
        self.assert_analytics_error(lambda: REAL.month_period(2015, 13), "between 1 and 12")

    def test_invalid_year(self):
        self.assert_analytics_error(lambda: REAL.year_period(0), "between 1 and 9999")

    def test_period_starting_after_it_ends(self):
        self.assert_analytics_error(lambda: REAL.summary(("2015-03-31", "2015-03-01")), "starts")


class TestAllData(AnalyticsTestCase):
    """Checks every statistic over the whole dataset."""

    def test_summary(self):
        self.assertEqual(REAL.summary(), {"records": 38006, "purchases": 38765, "members": 3898, "items": 167,
                                          "baskets": 14963})

    def test_most_bought_items(self):
        self.assertEqual(REAL.item_frequency(3),
                         [("whole milk", 2502), ("other vegetables", 1898), ("rolls/buns", 1716)])

    def test_least_bought_items(self):
        self.assertEqual(REAL.item_frequency(3, most=False),
                         [("kitchen utensil", 1), ("preservation products", 1), ("baby cosmetics", 3)])

    def test_member_activity_with_ties(self):
        self.assertEqual(REAL.member_activity(5),
                         [(3737, 11, 33), (2271, 11, 31), (1379, 11, 28), (4338, 11, 28), (2193, 11, 27)])

    def test_daily_activity(self):
        days = REAL.daily_activity()
        self.assertEqual(len(days), 728)
        self.assertEqual(days[0], ("2014-01-01", 21))
        self.assertEqual(sum(count for _, count in days), 14963)

    def test_monthly_activity(self):
        months = REAL.monthly_activity()
        self.assertEqual(len(months), 24)
        self.assertEqual(months[0], ("2014-01", 665))
        self.assertEqual(months[-1], ("2015-12", 539))
        self.assertEqual(sum(count for _, count in months), 14963)

    def test_basket_sizes(self):
        self.assertEqual(REAL.basket_sizes(), {1: 205, 2: 10012, 3: 2727, 4: 1273, 5: 338, 6: 179, 7: 113, 8: 96,
                                               9: 19, 10: 1})

    def test_average_basket_size(self):
        self.assertEqual(REAL.average_basket_size(), 2.54)

    def test_graph_for_all_data_matches_step_5_graph(self):
        self.assertEqual(REAL.graph_for().summary(), {"items": 167, "links": 6260})


class TestFilteredPeriods(AnalyticsTestCase):
    """Checks the same statistics for March 2015 and the year 2014."""

    def test_march_summary(self):
        self.assertEqual(REAL.summary(MARCH_2015), {"records": 1671, "purchases": 1722, "members": 531, "items": 138,
                                                    "baskets": 573})

    def test_march_top_items_and_member(self):
        self.assertEqual(REAL.item_frequency(3, period=MARCH_2015),
                         [("whole milk", 123), ("rolls/buns", 75), ("sausage", 69)])
        self.assertEqual(REAL.member_activity(1, MARCH_2015), [(3289, 3, 8)])

    def test_march_days_and_average(self):
        self.assertEqual(len(REAL.daily_activity(MARCH_2015)), 31)
        self.assertEqual(REAL.monthly_activity(MARCH_2015), [("2015-03", 573)])
        self.assertEqual(REAL.average_basket_size(MARCH_2015), 2.92)

    def test_march_graph(self):
        self.assertEqual(REAL.graph_for(MARCH_2015).summary()["items"], 138)

    def test_year_2014(self):
        self.assertEqual(REAL.summary(YEAR_2014), {"records": 18025, "purchases": 18277, "members": 3443,
                                                   "items": 167, "baskets": 7981})
        self.assertEqual(len(REAL.daily_activity(YEAR_2014)), 364)
        self.assertEqual(max(REAL.basket_sizes(YEAR_2014)), 6)
        self.assertEqual(REAL.average_basket_size(YEAR_2014), 2.26)


class TestSummariseRecords(AnalyticsTestCase):
    """Checks the Python summary of a search result against the SQL statistics."""

    def test_all_records_agree_with_sql_statistics(self):
        result = REAL.summarise_records(REAL.repository.get_all_records(), 5)
        self.assertEqual({key: result[key] for key in ("records", "purchases", "members", "items", "baskets")},
                         REAL.summary())
        self.assertEqual(result["top_items"], REAL.item_frequency(5))
        self.assertEqual(result["top_members"], REAL.member_activity(5))

    def test_period_records_agree_with_sql_statistics(self):
        records = REAL.repository.search(period=MARCH_2015)[0]
        result = REAL.summarise_records(records, 3)
        self.assertEqual(result["baskets"], 573)
        self.assertEqual(result["top_items"], REAL.item_frequency(3, period=MARCH_2015))

    def test_no_records(self):
        self.assertEqual(REAL.summarise_records([], 5), {"records": 0, "purchases": 0, "members": 0, "items": 0,
                                                         "baskets": 0, "top_items": [], "top_members": []})

    def test_k_zero_refused(self):
        self.assert_analytics_error(lambda: REAL.summarise_records([], 0), "1 or more")


class TestMemberProfile(AnalyticsTestCase):
    """Checks the member profile shown on the View records page against independent Python counts."""

    def test_profile_matches_python_counts(self):
        records = [r for r in REAL_DATABASE_RECORDS if r["member_number"] == 3737]
        profile = REAL.member_profile(3737)
        self.assertEqual(profile["trips"], len(set([r["basket_id"] for r in records])))
        self.assertEqual(profile["items_bought"], sum(r["quantity"] for r in records))
        self.assertEqual((profile["first_visit"], profile["last_visit"]),
                         (min([r["date"] for r in records]), max([r["date"] for r in records])))
        self.assertEqual(len(profile["top_items"]), 3)

    def test_member_1808(self):
        profile = REAL.member_profile(1808)
        self.assertEqual((profile["trips"], profile["first_visit"], profile["last_visit"]),
                         (4, "2014-11-29", "2015-07-21"))  # baskets on 4 dates

    def test_member_with_no_baskets(self):
        self.assertEqual(REAL.member_profile(999999), {"member_number": 999999, "trips": 0, "items_bought": 0,
                                                       "first_visit": None, "last_visit": None, "top_items": []})


def python_baskets_containing(item: str, start: str = "0000", end: str = "9999") -> int:
    """Counts baskets that contain an item in a period, straight from the records (independent of SQL)."""
    return len(set([r["basket_id"] for r in REAL_DATABASE_RECORDS if r["item"] == item and start <= r["date"] <= end]))


class TestStatisticsPageMethods(AnalyticsTestCase):
    """Checks the comparison, item lookup, patterns and insights used by the Statistics page."""

    def test_previous_month_and_year(self):
        self.assertEqual(REAL.previous_period(MARCH_2015), (("2015-02-01", "2015-02-28"), "Feb 2015"))
        self.assertEqual(REAL.previous_period(REAL.month_period(2015, 4)), (MARCH_2015, "Mar 2015"))  # 30-day month
        self.assertEqual(REAL.previous_period(REAL.month_period(2015, 2)),
                         (("2015-01-01", "2015-01-31"), "Jan 2015"))  # February, ending on the 28th
        self.assertEqual(REAL.previous_period(("2015-04-01", "2015-04-29")), None)  # not a whole month
        self.assertEqual(REAL.previous_period(YEAR_2014), (("2013-01-01", "2013-12-31"), "2013"))

    def test_january_goes_back_to_december_of_the_year_before(self):
        self.assertEqual(REAL.previous_period(REAL.month_period(2015, 1)), (("2014-12-01", "2014-12-31"), "Dec 2014"))

    def test_no_previous_period_for_all_data_or_date_ranges(self):
        self.assertEqual(REAL.previous_period(None), None)
        self.assertEqual(REAL.previous_period(("2015-03-05", "2015-03-10")), None)
        self.assertEqual(REAL.previous_period(("2015-03-01", "2015-04-30")), None)

    def test_first_period_in_the_data_has_an_empty_previous_period(self):
        before = REAL.previous_period(REAL.month_period(2014, 1))[0]
        self.assertEqual(REAL.key_figures(before)["baskets"], 0)

    def test_key_figures(self):
        self.assertEqual(REAL.key_figures(MARCH_2015), {"baskets": 573, "members": 531, "units": 1722,
                                                        "average_basket": 2.92, "trips_per_member": 1.08})
        self.assertEqual(REAL.key_figures(NO_DATA), {"baskets": 0, "members": 0, "units": 0, "average_basket": 0.0,
                                                     "trips_per_member": 0.0})

    def test_item_detail_matches_python_counts(self):
        detail = REAL.item_detail("yogurt", MARCH_2015)
        units = sum(r["quantity"] for r in REAL_DATABASE_RECORDS
                    if r["item"] == "yogurt" and "2015-03-01" <= r["date"] <= "2015-03-31")
        baskets = python_baskets_containing("yogurt", "2015-03-01", "2015-03-31")
        self.assertEqual((detail["units"], detail["baskets"]), (units, baskets))
        self.assertEqual(detail["share"], round(100 * baskets / 573, 1))
        self.assertEqual(detail["monthly"], [("2015-03", units)])
        self.assertEqual(detail["items_in_period"], 138)

    def test_top_item_has_rank_one_and_monthly_units_add_up(self):
        detail = REAL.item_detail("whole milk")
        self.assertEqual((detail["rank"], detail["units"]), (1, 2502))
        self.assertEqual(len(detail["monthly"]), 24)
        self.assertEqual(sum(units for _, units in detail["monthly"]), 2502)

    def test_item_not_bought_in_period(self):
        detail = REAL.item_detail("preservation products", MARCH_2015)
        self.assertEqual((detail["units"], detail["baskets"], detail["share"], detail["rank"], detail["monthly"]),
                         (0, 0, 0.0, None, []))

    def test_trips_distribution(self):
        distribution = REAL.trips_distribution(MARCH_2015)
        self.assertEqual(sum(distribution.values()), 531)
        self.assertEqual(sum(trips * members for trips, members in distribution.items()), 573)
        self.assertEqual(REAL.trips_distribution(NO_DATA), {})

    def test_weekday_activity(self):
        days = REAL.weekday_activity()
        self.assertEqual([day for day, _ in days], ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
        self.assertEqual(sum(count for _, count in days), 14963)
        one_day = ("2015-07-21", "2015-07-21")  # a Tuesday
        baskets_that_day = REAL.daily_activity(one_day)[0][1]
        self.assertEqual(REAL.weekday_activity(one_day),
                         [("Mon", 0), ("Tue", baskets_that_day), ("Wed", 0), ("Thu", 0), ("Fri", 0), ("Sat", 0), ("Sun", 0)])

    def test_busiest_and_quietest(self):
        result = REAL.busiest_and_quietest()
        days = REAL.daily_activity()
        self.assertEqual(result["busiest_day"][1], max([count for _, count in days]))
        self.assertEqual(result["quietest_day"][1], min([count for _, count in days]))
        self.assertEqual((result["busiest_month"], result["quietest_month"]), (("2014-05", 711), ("2015-12", 539)))

    def test_single_month_has_no_busiest_month(self):
        result = REAL.busiest_and_quietest(MARCH_2015)
        self.assertEqual((result["busiest_month"], result["quietest_month"]), (None, None))
        self.assertEqual(result["busiest_day"], ("2015-03-01", 28))

    def test_empty_period(self):
        self.assertEqual(REAL.busiest_and_quietest(NO_DATA), {"busiest_day": None, "quietest_day": None,
                                                              "busiest_month": None, "quietest_month": None})
        self.assertEqual(REAL.insights(NO_DATA), [])

    def test_insights(self):
        share = 100 * python_baskets_containing("whole milk", "2015-03-01", "2015-03-31") / 573
        self.assertEqual(REAL.insights(MARCH_2015), [
            f"Whole milk was in {share:.1f}% of baskets — the most of any item.",
            "The busiest day was Sun 01 Mar 2015 with 28 baskets.",
            "Most baskets (52%) had exactly 2 different items."])


class TestChartsPageMethods(AnalyticsTestCase):
    """Checks the year-on-year comparison and multi-item trends used by the Charts page."""

    def test_compare_years(self):
        rows = REAL.compare_years(2014, 2015)
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[0], ("Jan", 665, REAL.monthly_activity(REAL.month_period(2015, 1))[0][1]))
        self.assertEqual(rows[2][2], 573)  # March 2015
        self.assertEqual((sum(r[1] for r in rows), sum(r[2] for r in rows)), (7981, 6982))

    def test_compare_with_a_year_that_has_no_data(self):
        rows = REAL.compare_years(2013, 2014)
        self.assertEqual(sum(r[1] for r in rows), 0)
        self.assertEqual(sum(r[2] for r in rows), 7981)

    def test_item_trends_match_python_counts(self):
        rows = REAL.item_trends(["whole milk", "yogurt"])
        self.assertEqual(len(rows), 24)
        self.assertEqual(sum(row["whole milk"] for row in rows), 2502)
        march = [row for row in rows if row["Month"] == "2015-03"][0]
        self.assertEqual(march["yogurt"], sum(r["quantity"] for r in REAL_DATABASE_RECORDS
                                              if r["item"] == "yogurt" and r["date"].startswith("2015-03")))

    def test_item_trend_with_months_of_no_sales_shows_zero(self):
        rows = REAL.item_trends(["preservation products"])
        self.assertEqual(len(rows), 24)
        self.assertEqual(sum(row["preservation products"] for row in rows), 1)
        self.assertEqual(len([row for row in rows if row["preservation products"] == 0]), 23)

    def test_item_trends_within_one_month(self):
        self.assertEqual(REAL.item_trends(["whole milk"], MARCH_2015), [{"Month": "2015-03", "whole milk": 123}])

    def test_item_trends_need_one_to_five_items(self):
        self.assert_analytics_error(lambda: REAL.item_trends([]), "between 1 and 5")
        self.assert_analytics_error(lambda: REAL.item_trends(["a", "b", "c", "d", "e", "f"]), "between 1 and 5")
        self.assertEqual(len(REAL.item_trends(["whole milk", "yogurt", "soda", "sausage", "pastry"])[0]), 6)

    def test_item_trends_for_an_empty_period(self):
        self.assertEqual(REAL.item_trends(["whole milk"], NO_DATA), [])


class TestBoundaries(AnalyticsTestCase):
    """Checks limits, empty periods and invalid input."""

    def test_k_one(self):
        self.assertEqual(REAL.item_frequency(1), [("whole milk", 2502)])
        self.assertEqual(len(REAL.member_activity(1)), 1)

    def test_k_larger_than_rows_returns_all(self):
        self.assertEqual(len(REAL.item_frequency(1000)), 167)
        self.assertEqual(len(REAL.member_activity(10000)), 3898)

    def test_k_zero_refused(self):
        self.assert_analytics_error(lambda: REAL.item_frequency(0), "1 or more")
        self.assert_analytics_error(lambda: REAL.member_activity(0), "1 or more")

    def test_period_with_no_data(self):
        self.assertEqual(REAL.summary(NO_DATA), {"records": 0, "purchases": 0, "members": 0, "items": 0, "baskets": 0})
        self.assertEqual(REAL.item_frequency(5, period=NO_DATA), [])
        self.assertEqual(REAL.member_activity(5, NO_DATA), [])
        self.assertEqual(REAL.daily_activity(NO_DATA), [])
        self.assertEqual(REAL.monthly_activity(NO_DATA), [])
        self.assertEqual(REAL.basket_sizes(NO_DATA), {})
        self.assertEqual(REAL.graph_for(NO_DATA).summary(), {"items": 0, "links": 0})

    def test_average_with_no_baskets_is_zero_not_a_division_error(self):
        self.assertEqual(REAL.average_basket_size(NO_DATA), 0.0)

    def test_single_day_period(self):
        self.assertEqual(REAL.daily_activity(("2014-01-01", "2014-01-01")), [("2014-01-01", 21)])


class TestBasketItemMatrix(AnalyticsTestCase):
    """Checks the AI-ready basket × item table (D-58) against the records, for all data, one day and no data."""

    HEADINGS, ROWS = REAL.basket_item_matrix()

    def test_one_row_per_basket_and_one_column_per_item(self):
        self.assertEqual(len(self.ROWS), 14963)
        self.assertEqual(self.HEADINGS[0], "basket_id")
        self.assertEqual(self.HEADINGS[1:], sorted({record["item"] for record in REAL_DATABASE_RECORDS}))

    def test_only_ones_and_zeros_and_one_per_basket_item(self):
        self.assertTrue(all(value in (0, 1) for row in self.ROWS for value in row[1:]))
        self.assertEqual(sum(sum(row[1:]) for row in self.ROWS),
                         len({(record["basket_id"], record["item"]) for record in REAL_DATABASE_RECORDS}))

    def test_a_basket_row_marks_exactly_its_items(self):
        row = self.ROWS[0]
        items = {record["item"] for record in REAL_DATABASE_RECORDS if record["basket_id"] == row[0]}
        self.assertEqual({self.HEADINGS[column] for column in range(1, len(row)) if row[column] == 1}, items)

    def test_one_day_has_only_that_days_baskets_and_items(self):
        headings, rows = REAL.basket_item_matrix(("2014-01-01", "2014-01-01"))
        day = [record for record in REAL_DATABASE_RECORDS if record["date"] == "2014-01-01"]
        self.assertEqual(len(rows), len({record["basket_id"] for record in day}))
        self.assertEqual(headings[1:], sorted({record["item"] for record in day}))
        self.assertTrue(all(row[0].endswith("2014-01-01") for row in rows))

    def test_no_baskets_gives_only_the_heading(self):
        self.assertEqual(REAL.basket_item_matrix(NO_DATA), (["basket_id"], []))



def repeat_example() -> BasketAnalytics:
    """Six baskets worked by hand (D-65):
    member 1: 01 Jan milk+bread, 11 Jan milk, 31 Jan milk+eggs (3 trips; milk gaps 10 and 20 days)
    member 2: 05 Jan milk, 04 Feb bread (2 trips)
    member 3: 07 Jan bread (1 trip, so cannot buy anything again)"""
    baskets = [(1, "2015-01-01", ["milk", "bread"]), (1, "2015-01-11", ["milk"]), (1, "2015-01-31", ["milk", "eggs"]),
               (2, "2015-01-05", ["milk"]), (2, "2015-02-04", ["bread"]), (3, "2015-01-07", ["bread"])]
    database = DatabaseManager(":memory:")
    database.create_tables()
    database.load_records([{"basket_id": f"{member}_{date}", "member_number": member, "date": date, "item": item,
                            "quantity": 1} for member, date, items in baskets for item in items])
    return BasketAnalytics(database)


class TestRepeatPurchases(AnalyticsTestCase):
    """Checks repeat purchases against figures worked out by hand (D-65)."""

    def setUp(self):
        self.analytics = repeat_example()
        self.rows = {row["item"]: row for row in self.analytics.repeat_purchases()}

    def test_buyers_and_who_could_buy_again(self):
        self.assertEqual([(self.rows[item]["buyers"], self.rows[item]["could_repeat"], self.rows[item]["bought_again"])
                          for item in ("milk", "bread", "eggs")], [(2, 2, 1), (3, 2, 0), (1, 1, 0)])

    def test_repeat_rate_counts_only_buyers_with_two_trips(self):
        self.assertEqual(self.rows["milk"]["repeat_rate"], 50.0)   # 1 of members 1 and 2
        self.assertEqual(self.rows["bread"]["repeat_rate"], 0.0)   # member 3 (one trip) is not counted

    def test_rate_expected_by_chance_worked_by_hand(self):
        # milk is in 4 of 6 baskets (p = 2/3): member 1 (3 trips) 20/26, member 2 (2 trips) 4/8; average 63.46%
        self.assertEqual(self.rows["milk"]["expected_rate"], 63.5)
        self.assertEqual(self.rows["milk"]["habit"], 0.79)          # 50 / 63.46
        # bread p = 1/2: 3 trips 4/7, 2 trips 1/3; average 45.24%. eggs p = 1/6, 3 trips: 16/91 = 17.58%
        self.assertEqual(self.rows["bread"]["expected_rate"], 45.2)
        self.assertEqual(self.rows["eggs"]["expected_rate"], 17.6)

    def test_median_days_between_purchases(self):
        self.assertEqual(self.rows["milk"]["median_days"], 15.0)    # gaps of 10 and 20 days
        self.assertEqual(self.rows["bread"]["median_days"], None)

    def test_order_is_habit_then_bought_again_then_name(self):
        self.assertEqual([row["item"] for row in self.analytics.repeat_purchases()], ["milk", "bread", "eggs"])

    def test_fewest_buyers_filter_and_its_boundary(self):
        self.assertEqual([row["item"] for row in self.analytics.repeat_purchases(min_buyers=2)], ["milk", "bread"])
        self.assertEqual([row["item"] for row in self.analytics.repeat_purchases(min_buyers=3)], ["bread"])
        self.assertEqual(self.analytics.repeat_purchases(min_buyers=4), [])
        self.assert_analytics_error(lambda: self.analytics.repeat_purchases(min_buyers=0), "1 or more")

    def test_period_limits_trips_and_purchases(self):
        rows = {row["item"]: row for row in self.analytics.repeat_purchases(("2015-01-01", "2015-01-31"))}
        self.assertEqual(rows["milk"]["could_repeat"], 1)  # member 2 has one January trip, so cannot repeat
        self.assertEqual(rows["bread"]["buyers"], 2)        # member 2's bread is in February

    def test_summary(self):
        self.assertEqual(self.analytics.repeat_summary(),
                         {"pairs": 6, "repeated_pairs": 1, "repeated_share": 16.7, "members_repeating": 1,
                          "members": 3, "median_days": 15.0})

    def test_summary_and_rows_for_a_period_with_no_data(self):
        self.assertEqual(self.analytics.repeat_summary(NO_DATA)["repeated_share"], 0.0)
        self.assertEqual(self.analytics.repeat_purchases(NO_DATA), [])

    def test_chance_of_repeat_edges(self):
        self.assertEqual(self.analytics.chance_of_repeat(0.0, 5), 0.0)   # never bought
        self.assertEqual(self.analytics.chance_of_repeat(1.0, 2), 1.0)   # in every basket: always again
        self.assertEqual(self.analytics.chance_of_repeat(0.5, 1), 0.0)   # one trip: cannot buy again

    def test_days_between_across_month_year_and_leap_day(self):
        self.assertEqual(self.analytics.days_between("2016-02-28", "2016-03-01"), 2)
        self.assertEqual(self.analytics.days_between("2014-12-31", "2015-01-01"), 1)

    def test_median(self):
        self.assertEqual(self.analytics.median([5, 1, 3]), 3)
        self.assertEqual(self.analytics.median([4, 1, 3, 2]), 2.5)
        self.assertEqual(self.analytics.median([]), None)

    def test_findings(self):
        findings = self.analytics.repeat_findings(self.analytics.repeat_purchases())
        self.assertTrue(findings[0].startswith("Strongest habit: milk — 50.0%"))
        self.assertTrue("Bought again by the most members: milk (1 members)" in findings[1])
        self.assertTrue("Bread, bought by the most members" in findings[2])
        self.assertTrue("mostly chance" in findings[2])
        self.assertEqual(self.analytics.repeat_findings([]), ["No item has enough buyers to compare. Lower the fewest buyers."])


class TestRepeatPurchasesRealData(AnalyticsTestCase):
    """Checks the real-data repeat figures quoted in the report (D-65)."""

    def test_real_summary(self):
        summary = REAL.repeat_summary()
        self.assertEqual((summary["pairs"], summary["repeated_pairs"], summary["repeated_share"]), (34766, 2919, 8.4))
        self.assertEqual((summary["members_repeating"], summary["median_days"]), (1789, 192.0))

    def test_whole_milk_is_rebought_at_about_chance_level(self):
        milk = [row for row in REAL.repeat_purchases(min_buyers=1000) if row["item"] == "whole milk"][0]
        self.assertEqual((milk["item"], milk["repeat_rate"], milk["expected_rate"], milk["habit"]),
                         ("whole milk", 26.4, 27.8, 0.95))

    def test_every_rate_is_a_share_of_buyers_who_could_repeat(self):
        for row in REAL.repeat_purchases(min_buyers=50):
            self.assertTrue(0 <= row["bought_again"] <= row["could_repeat"] <= row["buyers"], row["item"])
            self.assertTrue(0 <= row["repeat_rate"] <= 100 and 0 < row["expected_rate"] <= 100, row["item"])


class TestMemberFigures(AnalyticsTestCase):
    """Checks the member figures and group items behind the Members page (D-68), on the repeat example."""

    def setUp(self):
        self.analytics = repeat_example()

    def test_member_figures_worked_by_hand(self):
        members, end = self.analytics.member_figures()
        self.assertEqual(end, "2015-02-04")
        self.assertEqual(members[0], {"member": 1, "trips": 3, "last_date": "2015-01-31", "units": 5,
                                      "average_basket": 1.67})
        self.assertEqual([(row["member"], row["trips"]) for row in members], [(1, 3), (2, 2), (3, 1)])

    def test_member_figures_for_a_period_and_no_data(self):
        members, end = self.analytics.member_figures(("2015-01-01", "2015-01-31"))
        self.assertEqual((end, [row["trips"] for row in members]), ("2015-01-31", [3, 1, 1]))
        self.assertEqual(self.analytics.member_figures(NO_DATA), ([], None))

    def test_group_items_by_share(self):
        rows = self.analytics.group_items({1})  # member 1: milk in 3 of 3 baskets, bread 1, eggs 1
        self.assertEqual([(row["item"], row["share"]) for row in rows], [("milk", 100.0), ("bread", 33.3),
                                                                        ("eggs", 33.3)])
        self.assertEqual(rows[0]["overall"], 66.7)  # milk in 4 of 6 baskets
        self.assertEqual(rows[0]["ratio"], 1.5)

    def test_group_items_by_ratio_and_its_minimum(self):
        rows = self.analytics.group_items({1}, by_ratio=True, min_baskets=1)
        self.assertEqual([row["item"] for row in rows], ["eggs", "milk", "bread"])  # eggs 33.3 / 16.7 = 2.0 first
        self.assertEqual([row["item"] for row in self.analytics.group_items({1}, by_ratio=True, min_baskets=2)], ["milk"])

    def test_group_items_for_nobody_and_bad_k(self):
        self.assertEqual(self.analytics.group_items({99}), [])
        self.assert_analytics_error(lambda: self.analytics.group_items({1}, k=0), "1 or more")

    def test_real_member_figures(self):
        members, end = REAL.member_figures()
        self.assertEqual((len(members), end, sum(row["trips"] for row in members)), (3898, "2015-12-30", 14963))


class TestMemberHabits(AnalyticsTestCase):
    """Checks lifetime, variety, loyalty and the heap leaderboards on the repeat example (D-74)."""

    def setUp(self):
        self.analytics = repeat_example()
        self.habits = {row["member"]: row for row in self.analytics.member_habits()}

    def test_habits_worked_by_hand(self):
        one = self.habits[1]  # 3 trips 1–31 Jan: milk in all 3, bread 1, eggs 1; 5 units, 3 different items
        self.assertEqual((one["trips"], one["lifetime_days"], one["units"], one["different_items"]), (3, 30, 5, 3))
        self.assertEqual((one["variety"], one["favourite"], one["favourite_trips"], one["loyalty"]),
                         (60.0, "milk", 3, 100.0))
        two = self.habits[2]  # milk 5 Jan, bread 4 Feb: tie, so the alphabetically first is the favourite
        self.assertEqual((two["lifetime_days"], two["favourite"], two["loyalty"], two["variety"]),
                         (30, "bread", 50.0, 100.0))
        self.assertEqual(self.habits[3]["lifetime_days"], 0)

    def test_leaderboards_and_ties(self):
        habits = list(self.habits.values())
        self.assertEqual([row["member"] for row in self.analytics.leaderboard(habits, "Trips")], [1, 2, 3])
        # lifetime: members 1 and 2 both 30 days; member 1 has more trips
        self.assertEqual([row["member"] for row in self.analytics.leaderboard(habits, "Lifetime (days)", 2)], [1, 2])
        self.assertEqual([row["member"] for row in self.analytics.leaderboard(habits, "Variety (%)")], [2, 3, 1])

    def test_minimum_trips_and_bad_input(self):
        habits = list(self.habits.values())
        self.assertEqual([row["member"] for row in self.analytics.leaderboard(habits, "Loyalty (%)", 5, 2)], [1, 2])
        self.assertEqual(self.analytics.leaderboard(habits, "Trips", 5, 4), [])
        self.assert_analytics_error(lambda: self.analytics.leaderboard(habits, "Height"), "no leaderboard")
        self.assert_analytics_error(lambda: self.analytics.leaderboard(habits, "Trips", 0), "1 or more")

    def test_heap_matches_a_full_sort_on_real_data(self):
        habits = REAL.member_habits()
        for measure, (key, _) in REAL.LEADERBOARDS.items():
            expected = sorted([row for row in habits if row["trips"] >= 4],
                              key=lambda row: (-row[key], -row["trips"], row["member"]))[:10]
            self.assertEqual(REAL.leaderboard(habits, measure, 10, 4), expected, measure)
        self.assertEqual(len(habits), 3898)


class TestUnusualDays(AnalyticsTestCase):
    """Checks the z-score unusual days (D-75)."""

    def test_calendar_days_cross_months_and_leap_years(self):
        self.assertEqual(REAL.calendar_days("2016-02-28", "2016-03-01"), ["2016-02-28", "2016-02-29", "2016-03-01"])
        self.assertEqual(len(REAL.calendar_days("2014-01-01", "2015-12-31")), 730)
        self.assertEqual(REAL.calendar_days("2015-12-31", "2016-01-01"), ["2015-12-31", "2016-01-01"])

    def test_worked_example_with_a_missing_day(self):
        # repeat example in January 2015: baskets on 1, 5, 7, 11 and 31 Jan (one each), 26 empty days
        result = repeat_example().unusual_days(("2015-01-01", "2015-01-31"), threshold=1.5)
        mean = 5 / 31
        std = (5 * (1 - mean) ** 2 / 31 + 26 * mean ** 2 / 31) ** 0.5
        self.assertEqual((result["days"], result["mean"], result["std"]), (31, round(mean, 2), round(std, 2)))
        self.assertEqual([row["date"] for row in result["unusual"]],
                         ["2015-01-01", "2015-01-05", "2015-01-07", "2015-01-11", "2015-01-31"])
        self.assertEqual(result["unusual"][0]["z"], round((1 - mean) / std, 2))
        self.assertEqual(result["unusual"][0]["kind"], "busy")

    def test_real_data(self):
        result = REAL.unusual_days()
        self.assertEqual((result["days"], len(result["unusual"])), (729, 20))
        self.assertEqual(result["unusual"][0], {"date": "2014-12-31", "baskets": 0, "z": -4.28, "kind": "quiet",
                                                "weekday": "Wed"})
        self.assertTrue(all(abs(row["z"]) > 2 for row in result["unusual"]))

    def test_no_data_flat_data_and_bad_threshold(self):
        self.assertEqual(REAL.unusual_days(NO_DATA), {"mean": 0.0, "std": 0.0, "days": 0, "unusual": []})
        self.assertEqual(repeat_example().unusual_days(("2015-01-01", "2015-01-01"))["unusual"], [])  # one day: std 0
        self.assert_analytics_error(lambda: REAL.unusual_days(threshold=0), "above 0")


class TestPercentilesAndConcentration(AnalyticsTestCase):
    """Checks percentiles, spread and concentration against values worked by hand (D-76)."""

    def test_percentile_interpolates_between_ranks(self):
        values = [10, 20, 30, 40]
        self.assertEqual(REAL.percentile(values, 50), 25.0)    # position 1.5: halfway between 20 and 30
        self.assertEqual(REAL.percentile(values, 0), 10)
        self.assertEqual(REAL.percentile(values, 100), 40)
        self.assertAlmostEqual(REAL.percentile([3, 1, 2], 90), 2.8)  # sorted 1 2 3, position 1.8
        self.assertEqual(REAL.percentile([7], 90), 7)

    def test_bad_percentiles(self):
        self.assert_analytics_error(lambda: REAL.percentile([], 50), "no values")
        self.assert_analytics_error(lambda: REAL.percentile([1], 101), "from 0 to 100")

    def test_spread_of_real_basket_sizes_and_trips(self):
        sizes, trips = REAL.size_and_trip_values()
        self.assertEqual((len(sizes), len(trips)), (14963, 3898))
        self.assertEqual(REAL.spread(sizes), {"min": 1, "p25": 2.0, "median": 2.0, "p75": 3.0, "p90": 4.0,
                                              "p99": 7.0, "max": 10, "mean": 2.54})
        self.assertEqual((REAL.spread(trips)["median"], REAL.spread(trips)["p90"]), (4.0, 6.0))

    def test_concentration_worked_by_hand(self):
        result = REAL.concentration([1, 1, 1, 7])  # n 4, total 10
        self.assertEqual((result["top10"], result["top20"], result["top50"]), (70.0, 70.0, 80.0))
        self.assertEqual(result["gini"], 0.45)  # (−3·1 −1·1 +1·1 +3·7) ÷ (4·10) = 18 ÷ 40
        self.assertEqual(result["lorenz"], [(0.0, 0.0), (0.25, 0.1), (0.5, 0.2), (0.75, 0.3), (1.0, 1.0)])

    def test_equal_shares_give_gini_zero(self):
        self.assertEqual(REAL.concentration([5, 5, 5, 5])["gini"], 0.0)
        self.assert_analytics_error(lambda: REAL.concentration([]), "nothing")

    def test_real_concentration(self):
        result = REAL.concentration(list(REAL.member_trips().values()))
        self.assertEqual((result["top10"], result["top20"], result["gini"]), (19.6, 34.9, 0.271))


class TestWorkedExamples(AnalyticsTestCase):
    """Checks the Glossary's worked examples against figures checked elsewhere (D-82)."""

    def test_pair_measures(self):
        w = REAL.worked_examples()
        self.assertEqual((w["baskets"], w["first_baskets"], w["second_baskets"], w["together"]),
                         (14963, 2363, 1285, 167))
        self.assertAlmostEqual(w["support"], 167 / 14963)
        self.assertAlmostEqual(w["confidence"], 167 / 2363)
        self.assertAlmostEqual(w["lift"], (167 / 2363) / (1285 / 14963))
        self.assertAlmostEqual(w["jaccard"], 167 / (2363 + 1285 - 167))

    def test_other_terms_match_their_own_methods(self):
        w = REAL.worked_examples()
        self.assertEqual((w["habit"]["item"], w["habit"]["habit"]), ("whole milk", 0.95))
        self.assertEqual((w["day"]["date"], w["mean"], w["std"]), ("2014-12-31", 20.53, 4.8))
        self.assertEqual((w["sizes"]["median"], w["concentration"]["gini"]), (2.0, 0.271))
        self.assertFalse("lorenz" in w["concentration"])

if __name__ == "__main__":
    unittest.main()
